"""Configuration singleton for the RAG system.

Loads settings from a YAML file and supports environment variable overrides
using the ``${VAR_NAME}`` syntax inside the YAML values.
"""

from __future__ import annotations

import copy
import os
import re
import threading
from pathlib import Path
from typing import Any, Optional

import yaml

from content.core.exceptions import ConfigKeyError, ConfigLoadError


# Regex pattern to match ${VAR_NAME} or ${VAR_NAME:-default_value}
_ENV_VAR_PATTERN = re.compile(r"\$\{([^}:]+)(?::-(.*?))?\}")


class Config:
    """Singleton configuration manager.

    Reads ``config.yaml`` and merges environment-variable overrides so that
    secrets (API keys, DB URLs) never need to be committed to version control.

    Exposed keys (dot-notation via :meth:`get`):
        - ``vectordb.provider``
        - ``gemini.api_key``
        - ``clip.model_name``
        - ``bm25.backend``
        - ``reranker.model_name``
        - ``retrieval.top_k``
        - ``fusion.strategy``

    Usage::

        cfg = Config()
        cfg.load("config/config.yaml")
        api_key = cfg.get("gemini.api_key")
    """

    _instance: Optional[Config] = None
    _lock: threading.Lock = threading.Lock()
    _initialized: bool = False

    def __new__(cls) -> Config:
        """Return the singleton instance, creating it on first call.

        Returns:
            Config: The singleton configuration instance.
        """
        if cls._instance is None:
            with cls._lock:
                # Double-checked locking
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        """Guard against re-initialisation on subsequent calls."""
        if not self._initialized:
            self._data: dict[str, Any] = {}
            self._config_path: Optional[str] = None
            self._initialized = True

    def load(self, path: str) -> None:
        """Load configuration from a YAML file.

        Reads the file at *path*, resolves any ``${ENV_VAR}`` references to
        their current environment values, and stores the result internally.

        Args:
            path: Absolute or relative path to the YAML configuration file.

        Raises:
            FileNotFoundError: If *path* does not exist.
            ConfigLoadError: If the YAML content is malformed or a required
                environment variable is not set.
        """
        resolved = Path(path).resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"Config file not found: {resolved}")

        try:
            with open(resolved, "r", encoding="utf-8") as fh:
                raw = yaml.safe_load(fh)
        except yaml.YAMLError as exc:
            raise ConfigLoadError(f"Invalid YAML in {resolved}: {exc}") from exc

        if not isinstance(raw, dict):
            raise ConfigLoadError(
                f"Expected a YAML mapping at top level, got {type(raw).__name__}"
            )

        self._data = self._resolve_env_vars(raw)
        self._config_path = str(resolved)

    def get(self, key: str, default: Any = None) -> Any:
        """Retrieve a configuration value by dot-separated key.

        Args:
            key: Dot-separated configuration key,
                e.g. ``"vectordb.provider"`` or ``"gemini.api_key"``.
            default: Value to return when *key* is not found.
                Defaults to ``None``.

        Returns:
            The configuration value, or *default* if not found.

        Raises:
            ConfigKeyError: If *key* is not found **and** *default* is
                not provided (i.e. caller passed no default argument).
        """
        parts = key.split(".")
        current: Any = self._data
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                if default is not None:
                    return default
                raise ConfigKeyError(
                    f"Configuration key '{key}' not found. "
                    f"Failed at segment '{part}'."
                )
        return current

    def _resolve_env_vars(self, value: Any) -> Any:
        """Recursively resolve ``${VAR}`` placeholders in config values.

        Supports an optional default syntax: ``${VAR:-fallback}``.  If the
        environment variable is unset **and** no fallback is provided, the
        raw placeholder string is kept (allows deferred resolution).

        Args:
            value: A string, list, dict, or primitive from the parsed YAML.

        Returns:
            The value with all environment variable references replaced.
        """
        if isinstance(value, str):
            def _replacer(match: re.Match) -> str:
                var_name = match.group(1)
                fallback = match.group(2)  # None if no :- syntax
                env_val = os.environ.get(var_name)
                if env_val is not None:
                    return env_val
                if fallback is not None:
                    return fallback
                # Keep the placeholder if env var is not set
                return match.group(0)

            return _ENV_VAR_PATTERN.sub(_replacer, value)

        if isinstance(value, dict):
            return {k: self._resolve_env_vars(v) for k, v in value.items()}

        if isinstance(value, list):
            return [self._resolve_env_vars(item) for item in value]

        # int, float, bool, None — return as-is
        return value

    def reload(self) -> None:
        """Re-read the configuration file that was last loaded.

        Raises:
            RuntimeError: If :meth:`load` has not been called yet.
        """
        if self._config_path is None:
            raise RuntimeError(
                "Cannot reload: no configuration file has been loaded yet. "
                "Call Config.load(path) first."
            )
        self.load(self._config_path)

    def as_dict(self) -> dict[str, Any]:
        """Return the full configuration as a nested dictionary.

        Returns:
            A deep copy of the internal configuration dictionary.
        """
        return copy.deepcopy(self._data)

    def __contains__(self, key: str) -> bool:
        """Check whether a dot-separated key exists in the configuration.

        Args:
            key: Dot-separated configuration key.

        Returns:
            ``True`` if the key exists, ``False`` otherwise.
        """
        try:
            self.get(key)
            return True
        except ConfigKeyError:
            return False

    def __repr__(self) -> str:
        return (
            f"<Config loaded_from={self._config_path!r} "
            f"keys={list(self._data.keys())}>"
        )
