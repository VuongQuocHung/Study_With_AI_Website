"""Structured JSON logger singleton for the RAG system.

Wraps Python's built-in :mod:`logging` module and adds structured JSON
formatting, configurable log levels pulled from :class:`Config`, and
per-module logger instances via :meth:`get_logger`.
"""

from __future__ import annotations

import json
import logging
import sys
import threading
import traceback
from datetime import datetime, timezone
from typing import Optional

from content.core.config import Config


class _JSONFormatter(logging.Formatter):
    """Custom formatter that outputs log records as single-line JSON objects.

    Each log line includes: ``timestamp``, ``level``, ``logger``, ``message``,
    and optional ``extra`` fields.
    """

    # Keys injected by the logging framework that we don't want in ``extra``.
    _BUILTIN_ATTRS = frozenset({
        "args", "created", "exc_info", "exc_text", "filename", "funcName",
        "levelname", "levelno", "lineno", "message", "module", "msecs",
        "msg", "name", "pathname", "process", "processName", "relativeCreated",
        "stack_info", "thread", "threadName", "taskName",
    })

    def format(self, record: logging.LogRecord) -> str:
        """Format a log record as a JSON string.

        Args:
            record: The log record to format.

        Returns:
            A single-line JSON string representing the log record.
        """
        log_dict: dict = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Attach caller location in DEBUG mode
        if record.levelno <= logging.DEBUG:
            log_dict["location"] = (
                f"{record.pathname}:{record.lineno} in {record.funcName}"
            )

        # Merge any user-supplied extra fields
        extras = {
            k: v
            for k, v in record.__dict__.items()
            if k not in self._BUILTIN_ATTRS and not k.startswith("_")
        }
        if extras:
            log_dict["extra"] = extras

        # Attach exception info if present
        if record.exc_info and record.exc_info[0] is not None:
            log_dict["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": traceback.format_exception(*record.exc_info),
            }

        return json.dumps(log_dict, ensure_ascii=False, default=str)


class _PlainFormatter(logging.Formatter):
    """Simple human-readable formatter for local development.

    Format: ``[TIMESTAMP] LEVEL    logger — message``
    """

    FORMAT = "[%(asctime)s] %(levelname)-8s %(name)s — %(message)s"
    DATE_FMT = "%Y-%m-%d %H:%M:%S"

    def __init__(self) -> None:
        super().__init__(fmt=self.FORMAT, datefmt=self.DATE_FMT)


class Logger:
    """Singleton logger factory.

    Creates and caches :class:`logging.Logger` instances with a shared
    structured-JSON handler.  Log level and format are controlled by
    :class:`Config` keys ``app.log_level`` and ``app.log_format``.

    Usage::

        logger = Logger().get_logger(__name__)
        logger.info("Document ingested", extra={"doc_id": "abc123"})
    """

    _instance: Optional[Logger] = None
    _lock: threading.Lock = threading.Lock()
    _initialized: bool = False

    def __new__(cls) -> Logger:
        """Return the singleton instance, creating it on first call.

        Returns:
            Logger: The singleton logger instance.
        """
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        """Initialise the logger on first instantiation only."""
        if not self._initialized:
            self._loggers: dict[str, logging.Logger] = {}
            self._handler: Optional[logging.Handler] = None
            self._level: int = logging.INFO
            self._log_format: str = "json"

            # Auto-setup from Config if it has been loaded
            try:
                config = Config()
                if config.as_dict():  # Config has been loaded
                    self._setup(config)
            except Exception:
                # Config not yet loaded — use defaults
                self._setup_defaults()

            self._initialized = True

    def _setup(self, config: Config) -> None:
        """Configure the root handler, formatter, and log level.

        Args:
            config: The application configuration singleton.
        """
        # Resolve log level
        level_str = config.get("app.log_level", "INFO").upper()
        self._level = getattr(logging, level_str, logging.INFO)

        # Resolve log format
        self._log_format = config.get("app.log_format", "json").lower()

        # Create handler
        self._handler = logging.StreamHandler(sys.stdout)
        self._handler.setLevel(self._level)

        # Select formatter
        if self._log_format == "json":
            self._handler.setFormatter(_JSONFormatter())
        else:
            self._handler.setFormatter(_PlainFormatter())

    def _setup_defaults(self) -> None:
        """Set up the logger with sensible defaults when Config is unavailable."""
        self._level = logging.INFO
        self._log_format = "json"
        self._handler = logging.StreamHandler(sys.stdout)
        self._handler.setLevel(self._level)
        self._handler.setFormatter(_JSONFormatter())

    def get_logger(self, name: str) -> logging.Logger:
        """Return a named logger attached to the shared handler.

        If a logger with the given *name* already exists, the cached
        instance is returned.

        Args:
            name: The hierarchical logger name, typically ``__name__``.

        Returns:
            A configured :class:`logging.Logger` instance.
        """
        if name in self._loggers:
            return self._loggers[name]

        logger = logging.getLogger(name)
        logger.setLevel(self._level)

        # Prevent duplicate handlers if the logger already exists
        if not logger.handlers:
            if self._handler is not None:
                logger.addHandler(self._handler)

        # Don't propagate to root to avoid duplicate output
        logger.propagate = False

        self._loggers[name] = logger
        return logger

    def reconfigure(self, config: Config) -> None:
        """Re-configure all managed loggers with updated settings.

        Call this after :meth:`Config.reload` to pick up new log levels
        or format changes at runtime.

        Args:
            config: The application configuration singleton.
        """
        self._setup(config)

        # Update all cached loggers
        for logger in self._loggers.values():
            logger.setLevel(self._level)
            logger.handlers.clear()
            if self._handler is not None:
                logger.addHandler(self._handler)
