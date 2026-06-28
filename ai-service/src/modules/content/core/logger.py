from __future__ import annotations

import logging
import sys
from functools import lru_cache
from src.modules.content.core.config import get_settings

_GREEN = "\033[32m"
_RED = "\033[31m"
_RESET = "\033[0m"

_LEVEL_COLORS = {
    logging.INFO: _GREEN,
    logging.WARNING: _RED,
    logging.ERROR: _RED,
    logging.CRITICAL: _RED,
}


class _ColorLevelFormatter(logging.Formatter):
    """Formatter giống logging.Formatter, chỉ tô màu riêng %(levelname)s.

    INFO → xanh lá, WARNING/ERROR/CRITICAL → đỏ. Phần còn lại của log
    (timestamp, logger name, message) giữ nguyên không màu.
    """

    def format(self, record: logging.LogRecord) -> str:
        original_levelname = record.levelname
        color = _LEVEL_COLORS.get(record.levelno)
        padded = original_levelname.ljust(8)
        record.levelname = f"{color}{padded}{_RESET}" if color else padded
        try:
            return super().format(record)
        finally:
            record.levelname = original_levelname


def _build_handler() -> logging.StreamHandler:
    handler = logging.StreamHandler(sys.stdout)
    fmt = _ColorLevelFormatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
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
