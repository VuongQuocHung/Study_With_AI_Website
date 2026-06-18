from __future__ import annotations

import logging
import sys
from functools import lru_cache
from core.config import get_settings


def _build_handler() -> logging.StreamHandler:
    handler = logging.StreamHandler(sys.stdout)
    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(fmt)
    return handler


@lru_cache(maxsize=None)
def get_logger(name: str) -> logging.Logger:
    """Trả về logger đã được cấu hình sẵn, cache theo tên.

    Args:
        name: Tên logger, thường truyền vào __name__ của module đang dùng.

    Returns:
        Logger đã gắn handler và level từ settings.
    """
    settings = get_settings()
    logger = logging.getLogger(name)

    if not logger.handlers:
        logger.addHandler(_build_handler())

    logger.setLevel(settings.log_level.upper())
    logger.propagate = False
    return logger
