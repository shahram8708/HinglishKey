"""Configuration manager for INI based application settings."""

from __future__ import annotations

import configparser
import logging
import shutil
from pathlib import Path

from utils.constants import APP_DATA_DIR, CONFIG_PATH

logger = logging.getLogger(__name__)


class ConfigManager:
    """Manage loading and persistence of settings.ini."""

    def __init__(self) -> None:
        """Initialize configuration manager and ensure config availability."""
        self._config: configparser.ConfigParser = configparser.ConfigParser()
        self._config_path: Path = CONFIG_PATH
        self._default_path: Path = (
            Path(__file__).resolve().parents[1] / "config" / "default_settings.ini"
        )
        self._ensure_config_exists()
        self._load()

    def _ensure_config_exists(self) -> None:
        """Create runtime config file from defaults when missing."""
        try:
            APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
            if not self._default_path.exists():
                raise FileNotFoundError(f"Default config not found at {self._default_path}")
            if not self._config_path.exists():
                shutil.copy2(self._default_path, self._config_path)
                logger.info("Copied default settings to %s", self._config_path)
        except (OSError, shutil.Error, FileNotFoundError) as exc:
            logger.exception("Failed ensuring config file exists.")
            raise RuntimeError("Unable to initialize configuration file.") from exc

    def _load(self) -> None:
        """Load INI settings from disk."""
        try:
            self._config.read(self._config_path, encoding="utf-8")
            if "General" not in self._config:
                self._config["General"] = {}
                self._save()
        except (configparser.Error, OSError) as exc:
            logger.exception("Failed to load config file from %s", self._config_path)
            raise RuntimeError("Unable to read configuration file.") from exc

    def _save(self) -> None:
        """Persist current INI settings to disk."""
        try:
            with self._config_path.open("w", encoding="utf-8") as file_handle:
                self._config.write(file_handle)
        except OSError as exc:
            logger.exception("Failed to save config file at %s", self._config_path)
            raise RuntimeError("Unable to save configuration file.") from exc

    def get(self, key: str, fallback: str = "") -> str:
        """Get a string setting from the General section.

        Args:
            key: Setting key.
            fallback: Fallback when missing or unreadable.

        Returns:
            str: Setting value.
        """
        try:
            return self._config.get("General", key, fallback=fallback)
        except (configparser.Error, KeyError, ValueError) as exc:
            logger.exception("Failed to read config key %s", key)
            return fallback

    def set(self, key: str, value: str) -> None:
        """Set a string setting and save immediately.

        Args:
            key: Setting key.
            value: Setting value.
        """
        try:
            if "General" not in self._config:
                self._config["General"] = {}
            self._config["General"][key] = value
            self._save()
            logger.debug("Updated config key %s", key)
        except (configparser.Error, OSError, RuntimeError) as exc:
            logger.exception("Failed to write config key %s", key)
            raise RuntimeError(f"Unable to update configuration key: {key}") from exc

    def get_int(self, key: str, fallback: int = 0) -> int:
        """Get an integer setting from the General section.

        Args:
            key: Setting key.
            fallback: Fallback integer value.

        Returns:
            int: Parsed integer value.
        """
        raw_value: str = self.get(key, fallback=str(fallback)).strip()
        try:
            return int(raw_value)
        except ValueError:
            logger.warning("Invalid integer value for key %s=%s", key, raw_value)
            return fallback

    def get_bool(self, key: str, fallback: bool = False) -> bool:
        """Get a boolean setting from the General section.

        Args:
            key: Setting key.
            fallback: Fallback boolean value.

        Returns:
            bool: Parsed boolean value.
        """
        raw_value: str = self.get(key, fallback="1" if fallback else "0").strip().lower()
        return raw_value in {"1", "true", "yes"}

    def get_all(self) -> dict[str, str]:
        """Return all values from the General section.

        Returns:
            dict[str, str]: Flat key value mapping.
        """
        try:
            if "General" not in self._config:
                return {}
            return dict(self._config["General"])
        except (configparser.Error, KeyError, ValueError) as exc:
            logger.exception("Failed to read all config values.")
            return {}

    def reset_to_defaults(self) -> None:
        """Replace current settings with packaged defaults."""
        try:
            if self._config_path.exists():
                self._config_path.unlink()
            shutil.copy2(self._default_path, self._config_path)
            self._config = configparser.ConfigParser()
            self._load()
            logger.info("Configuration reset to defaults.")
        except (OSError, shutil.Error, RuntimeError) as exc:
            logger.exception("Failed resetting config to defaults.")
            raise RuntimeError("Unable to reset configuration to defaults.") from exc
