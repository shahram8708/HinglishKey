"""Controller for settings loading, validation, persistence, and side effects."""

from __future__ import annotations

import logging

from PyQt6.QtCore import QObject, pyqtSignal

from core.exceptions import ConfigurationError
from core.hotkey_manager import HotkeyManager
from database.db_manager import DatabaseManager
from database.repositories.settings_repo import SettingsRepository
from models.settings_model import SettingsModel
from utils.constants import CAPTURE_MODES, TRANSLATION_ENGINES, TRANSLATION_MODES

logger = logging.getLogger(__name__)


class SettingsController(QObject):
    """Manage application settings lifecycle between UI and persistence layer."""

    settings_saved = pyqtSignal(dict)
    settings_reset = pyqtSignal()
    shortcut_validation_result = pyqtSignal(bool, str)
    theme_changed = pyqtSignal(str)
    engine_changed = pyqtSignal(str)
    mode_changed = pyqtSignal(str)

    def __init__(
        self,
        db: DatabaseManager,
        settings: SettingsModel,
        hotkey_manager: HotkeyManager,
        startup_service_cls: object,
    ) -> None:
        """Initialize settings controller.

        Args:
            db: Database manager instance.
            settings: In memory settings model singleton.
            hotkey_manager: Hotkey manager instance.
            startup_service_cls: Startup service class with sync methods.
        """
        super().__init__()
        self._repo: SettingsRepository = SettingsRepository(db)
        self._settings: SettingsModel = settings
        self._hotkey_manager: HotkeyManager = hotkey_manager
        self._startup_service_cls: object = startup_service_cls

    def load_all_settings(self) -> SettingsModel:
        """Load all settings from database into in memory model.

        Returns:
            SettingsModel: Populated settings model.
        """
        settings_dict: dict[str, str] = self._repo.get_all()
        self._settings.load_from_dict(settings_dict)
        return self._settings

    def save(self, settings_dict: dict) -> None:
        """Validate and persist settings, then apply runtime side effects.

        Args:
            settings_dict: Partial or full settings mapping.

        Raises:
            ConfigurationError: If validation fails.
        """
        previous: dict[str, str] = self._settings.to_dict()
        candidate: SettingsModel = self._build_candidate_model(settings_dict)
        self._validate_candidate(candidate)

        candidate_dict: dict[str, str] = candidate.to_dict()
        self._repo.set_many(candidate_dict)
        self._settings.load_from_dict(candidate_dict)

        self._apply_side_effects(previous, candidate_dict)
        self.settings_saved.emit(self._settings.to_dict())

    def save_single(self, key: str, value: object) -> None:
        """Persist and apply one setting value immediately.

        Args:
            key: Setting key.
            value: Setting value.
        """
        self.save({key: value})

    def validate_shortcut(self, shortcut: str) -> None:
        """Validate hotkey format and emit validation result signal.

        Args:
            shortcut: Shortcut text to validate.
        """
        is_valid, message = HotkeyManager.validate_shortcut(shortcut)
        self.shortcut_validation_result.emit(is_valid, message)

    def reset_to_defaults(self) -> None:
        """Reset all settings to model defaults and apply side effects."""
        defaults: dict[str, str] = SettingsModel().to_dict()
        self._repo.reset_to_defaults(defaults)
        previous: dict[str, str] = self._settings.to_dict()
        self.load_all_settings()
        current: dict[str, str] = self._settings.to_dict()
        self._apply_side_effects(previous, current)
        self.settings_reset.emit()

    def get_current(self) -> dict[str, str]:
        """Return current in memory settings dictionary.

        Returns:
            dict[str, str]: Current settings mapping.
        """
        return self._settings.to_dict()

    def _build_candidate_model(self, updates: dict) -> SettingsModel:
        """Build candidate settings model from current state and updates.

        Args:
            updates: Incoming updates.

        Returns:
            SettingsModel: Candidate model for validation.

        Raises:
            ConfigurationError: If unknown key is provided.
        """
        candidate = SettingsModel()
        candidate.load_from_dict(self._settings.to_dict())

        for key, value in updates.items():
            if not hasattr(candidate, key):
                raise ConfigurationError(f"Unknown setting key: {key}")
            candidate.update(key, value)

        return candidate

    def _validate_candidate(self, candidate: SettingsModel) -> None:
        """Validate settings candidate for logical and range constraints.

        Args:
            candidate: Candidate model.

        Raises:
            ConfigurationError: If any value is invalid.
        """
        if candidate.translation_mode not in TRANSLATION_MODES:
            raise ConfigurationError(
                f"Invalid translation_mode: {candidate.translation_mode}"
            )

        if candidate.translation_engine not in TRANSLATION_ENGINES:
            raise ConfigurationError(
                f"Invalid translation_engine: {candidate.translation_engine}"
            )

        if candidate.capture_mode not in CAPTURE_MODES:
            raise ConfigurationError(f"Invalid capture_mode: {candidate.capture_mode}")

        if candidate.word_count_limit < 1:
            raise ConfigurationError("word_count_limit must be >= 1")

        if candidate.paste_delay_ms < 0:
            raise ConfigurationError("paste_delay_ms must be >= 0")

        if candidate.history_retention_days < 1:
            raise ConfigurationError("history_retention_days must be >= 1")

        valid_levels: set[str] = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if candidate.log_level.upper() not in valid_levels:
            raise ConfigurationError(f"Invalid log_level: {candidate.log_level}")

        primary_ok, primary_message = HotkeyManager.validate_shortcut(
            candidate.primary_shortcut
        )
        if not primary_ok:
            raise ConfigurationError(
                f"Invalid primary shortcut: {primary_message or candidate.primary_shortcut}"
            )

        secondary: str = candidate.secondary_shortcut.strip()
        if secondary:
            secondary_ok, secondary_message = HotkeyManager.validate_shortcut(secondary)
            if not secondary_ok:
                raise ConfigurationError(
                    "Invalid secondary shortcut: "
                    f"{secondary_message or candidate.secondary_shortcut}"
                )
            if secondary.lower() == candidate.primary_shortcut.strip().lower():
                raise ConfigurationError("Primary and secondary shortcuts cannot be identical")

    def _apply_side_effects(
        self,
        previous: dict[str, str],
        current: dict[str, str],
    ) -> None:
        """Apply runtime changes required by updated setting values.

        Args:
            previous: Previous settings dictionary.
            current: Newly applied settings dictionary.
        """
        shortcut_changed: bool = (
            previous.get("primary_shortcut") != current.get("primary_shortcut")
            or previous.get("secondary_shortcut") != current.get("secondary_shortcut")
        )
        if shortcut_changed:
            updated: bool = self._hotkey_manager.update_shortcut(
                self._settings.primary_shortcut,
                self._settings.secondary_shortcut,
            )
            if not updated:
                logger.error("Hotkey update failed after settings save.")

        if previous.get("start_with_windows") != current.get("start_with_windows"):
            try:
                sync_callable = getattr(self._startup_service_cls, "sync_with_settings")
                sync_callable(self._settings)
            except (AttributeError, TypeError) as exc:
                logger.error("Startup sync failed after settings save: %s", exc)

        if previous.get("translation_engine") != current.get("translation_engine"):
            self.engine_changed.emit(self._settings.translation_engine)

        if previous.get("translation_mode") != current.get("translation_mode"):
            self.mode_changed.emit(self._settings.translation_mode)

        if previous.get("theme") != current.get("theme"):
            self.theme_changed.emit(self._settings.theme)
