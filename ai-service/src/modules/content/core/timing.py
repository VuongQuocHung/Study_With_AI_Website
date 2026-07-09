"""Tiện ích đo latency cho các thành phần của hệ thống RAG.

Cung cấp hai cách dùng:

    1. Context manager ``log_latency`` — đo và tự log thời gian một khối lệnh,
       kể cả code async (vì chỉ bao quanh block, không bọc coroutine):

           with log_latency(logger, "semantic_search", top_k=10):
               results = await qdrant.query_async(...)

       → log:  semantic_search | latency=123.4ms | top_k=10

    2. Decorator ``measure_latency`` — đo trọn thời gian một hàm (sync/async),
       hữu ích cho các entrypoint:

           @measure_latency()
           async def retrieve_async(...): ...

Mọi latency đều tính bằng ``time.perf_counter()`` (đồng hồ đơn điệu, không bị
ảnh hưởng bởi chỉnh giờ hệ thống) và in ra đơn vị mili-giây.
"""

from __future__ import annotations

import asyncio
import functools
import logging
import time
from collections.abc import Callable
from contextlib import contextmanager
from typing import Any, TypeVar

from src.modules.content.core.logger import get_logger

_F = TypeVar("_F", bound=Callable[..., Any])


def _format_fields(fields: dict[str, Any]) -> str:
    """Ghép các field phụ thành hậu tố ' | key=value' cho log."""
    return "".join(f" | {key}={value}" for key, value in fields.items())


@contextmanager
def log_latency(
    logger: logging.Logger,
    label: str,
    level: int = logging.INFO,
    **fields: Any,
):
    """Đo thời gian chạy của khối ``with`` và log lại (kể cả khi có exception).

    Args:
        logger: Logger dùng để in kết quả.
        label: Tên bước cần đo (VD: "rerank", "semantic_search").
        level: Log level, mặc định INFO.
        **fields: Các field phụ in kèm sau latency (VD: top_k=10).
    """
    start = time.perf_counter()
    try:
        yield
    finally:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        logger.log(
            level,
            "%s | latency=%.1fms%s",
            label, elapsed_ms, _format_fields(fields),
        )


def measure_latency(
    label: str | None = None,
    level: int = logging.INFO,
) -> Callable[[_F], _F]:
    """Decorator đo trọn thời gian một hàm (tự nhận diện sync/async).

    Args:
        label: Tên hiển thị trong log. Mặc định lấy tên hàm.
        level: Log level, mặc định INFO.
    """

    def decorator(func: _F) -> _F:
        name = label or func.__name__
        logger = get_logger(func.__module__)

        if asyncio.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                start = time.perf_counter()
                try:
                    return await func(*args, **kwargs)
                finally:
                    elapsed_ms = (time.perf_counter() - start) * 1000.0
                    logger.log(level, "%s | latency=%.1fms", name, elapsed_ms)

            return async_wrapper  # type: ignore[return-value]

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                logger.log(level, "%s | latency=%.1fms", name, elapsed_ms)

        return sync_wrapper  # type: ignore[return-value]

    return decorator
