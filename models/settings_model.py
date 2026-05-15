"""Singleton settings model for in memory app configuration."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import ClassVar

logger = logging.getLogger(__name__)


@dataclass
class SettingsModel:
    """Holds all runtime settings as typed fields."""

    primary_shortcut: str = "ctrl+space"
    secondary_shortcut: str = ""
    show_window_shortcut: str = "ctrl+shift+h"
    translation_mode: str = "manual"
    translation_engine: str = "google"
    bing_api_key: str = ""
    start_with_windows: bool = True
    show_window_on_startup: bool = False
    theme: str = "dark"
    capture_mode: str = "sentence"
    word_count_limit: int = 30
    paste_delay_ms: int = 100
    ignore_password_fields: bool = True
    grammar_correction: bool = False
    auto_mode_triggers: list[str] = field(default_factory=lambda: [".", "!", "?", "enter"])
    store_history: bool = True
    history_retention_days: int = 30
    debug_logging: bool = False
    onboarding_complete: bool = False
    log_level: str = "INFO"

    _instance: ClassVar["SettingsModel | None"] = None

    @classmethod
    def get_instance(cls) -> "SettingsModel":
        """Return singleton instance of settings model.

        Returns:
            SettingsModel: Singleton settings instance.
        """
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @staticmethod
    def _to_bool(value: object) -> bool:
        """Cast arbitrary value to boolean.

        Args:
            value: Raw value.

        Returns:
            bool: Parsed boolean value.
        """
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes"}

    @staticmethod
    def _to_int(value: object, fallback: int) -> int:
        """Cast arbitrary value to integer with fallback.

        Args:
            value: Raw value.
            fallback: Fallback integer.

        Returns:
            int: Parsed integer or fallback.
        """
        try:
            return int(str(value).strip())
        except ValueError:
            logger.warning("Failed integer cast for value %s", value)
            return fallback

    def load_from_dict(self, data: dict[str, str]) -> None:
        """Load model fields from a flat string dictionary.

        Args:
            data: Flat string dictionary.
        """
        self.primary_shortcut = data.get("primary_shortcut", self.primary_shortcut)
        self.secondary_shortcut = data.get("secondary_shortcut", self.secondary_shortcut)
        self.show_window_shortcut = data.get("show_window_shortcut", self.show_window_shortcut)
        self.translation_mode = data.get("translation_mode", self.translation_mode)
        self.translation_engine = data.get("translation_engine", self.translation_engine)
        self.bing_api_key = data.get("bing_api_key", self.bing_api_key)
        self.start_with_windows = self._to_bool(
            data.get("start_with_windows", str(self.start_with_windows))
        )
        self.show_window_on_startup = self._to_bool(
            data.get("show_window_on_startup", str(self.show_window_on_startup))
        )
        self.theme = data.get("theme", self.theme)
        self.capture_mode = data.get("capture_mode", self.capture_mode)
        self.word_count_limit = self._to_int(
            data.get("word_count_limit", str(self.word_count_limit)),
            self.word_count_limit,
        )
        self.paste_delay_ms = self._to_int(
            data.get("paste_delay_ms", str(self.paste_delay_ms)),
            self.paste_delay_ms,
        )
        self.ignore_password_fields = self._to_bool(
            data.get("ignore_password_fields", str(self.ignore_password_fields))
        )
        self.grammar_correction = self._to_bool(
            data.get("grammar_correction", str(self.grammar_correction))
        )

        trigger_value: str = data.get("auto_mode_triggers", ",".join(self.auto_mode_triggers))
        self.auto_mode_triggers = [
            item.strip() for item in trigger_value.split(",") if item.strip()
        ]

        self.store_history = self._to_bool(data.get("store_history", str(self.store_history)))
        self.history_retention_days = self._to_int(
            data.get("history_retention_days", str(self.history_retention_days)),
            self.history_retention_days,
        )
        self.debug_logging = self._to_bool(data.get("debug_logging", str(self.debug_logging)))
        self.onboarding_complete = self._to_bool(
            data.get("onboarding_complete", str(self.onboarding_complete))
        )
        self.log_level = data.get("log_level", self.log_level)

    def to_dict(self) -> dict[str, str]:
        """Serialize typed settings to flat string dictionary.

        Returns:
            dict[str, str]: Flat string mapping for persistence.
        """
        return {
            "primary_shortcut": self.primary_shortcut,
            "secondary_shortcut": self.secondary_shortcut,
            "show_window_shortcut": self.show_window_shortcut,
            "translation_mode": self.translation_mode,
            "translation_engine": self.translation_engine,
            "bing_api_key": self.bing_api_key,
            "start_with_windows": "1" if self.start_with_windows else "0",
            "show_window_on_startup": "1" if self.show_window_on_startup else "0",
            "theme": self.theme,
            "capture_mode": self.capture_mode,
            "word_count_limit": str(self.word_count_limit),
            "paste_delay_ms": str(self.paste_delay_ms),
            "ignore_password_fields": "1" if self.ignore_password_fields else "0",
            "grammar_correction": "1" if self.grammar_correction else "0",
            "auto_mode_triggers": ",".join(self.auto_mode_triggers),
            "store_history": "1" if self.store_history else "0",
            "history_retention_days": str(self.history_retention_days),
            "debug_logging": "1" if self.debug_logging else "0",
            "onboarding_complete": "1" if self.onboarding_complete else "0",
            "log_level": self.log_level,
        }

    def update(self, key: str, value: object) -> None:
        """Update one setting key with type aware casting.

        Args:
            key: Field name to update.
            value: New value.

        Raises:
            KeyError: If key is unknown.
        """
        if not hasattr(self, key):
            raise KeyError(f"Unknown settings key: {key}")

        bool_fields: set[str] = {
            "start_with_windows",
            "show_window_on_startup",
            "ignore_password_fields",
            "grammar_correction",
            "store_history",
            "debug_logging",
            "onboarding_complete",
        }
        int_fields: set[str] = {"word_count_limit", "paste_delay_ms", "history_retention_days"}

        if key in bool_fields:
            setattr(self, key, self._to_bool(value))
            return

        if key in int_fields:
            current_value: int = int(getattr(self, key))
            setattr(self, key, self._to_int(value, current_value))
            return

        if key == "auto_mode_triggers":
            if isinstance(value, list):
                triggers: list[str] = [str(item).strip() for item in value if str(item).strip()]
            else:
                triggers = [part.strip() for part in str(value).split(",") if part.strip()]
            setattr(self, key, triggers)
            return

        setattr(self, key, str(value))
