"""Replace captured Hinglish text with translated output in active field."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import pyautogui

from core.exceptions import CaptureError
from models.settings_model import SettingsModel
from services.clipboard_service import ClipboardService
from utils.constants import APP_OVERRIDES_PATH

logger = logging.getLogger(__name__)


class TextReplacer:
    """Paste translated text into the currently focused field."""

    def __init__(self, settings: SettingsModel, clipboard_service: ClipboardService) -> None:
        """Initialize text replacement component.

        Args:
            settings: Active settings model.
            clipboard_service: Clipboard operations service.
        """
        self._settings: SettingsModel = settings
        self._clipboard_service: ClipboardService = clipboard_service
        self._app_overrides: dict[str, int] = self._load_app_overrides(APP_OVERRIDES_PATH)

    def replace_text(self, translated_text: str, source_app: str = "") -> None:
        """Replace selected source text with translated text.

        Args:
            translated_text: Translated output to paste.
            source_app: Source process executable name.

        Raises:
            CaptureError: If replacement fails.
        """
        if not translated_text or not translated_text.strip():
            raise CaptureError("Cannot replace text with an empty translation.")

        try:
            paste_delay_seconds: float = self._resolve_paste_delay(source_app)
            self._clipboard_service.copy(translated_text)
            time.sleep(paste_delay_seconds)
            pyautogui.hotkey("ctrl", "v")
            time.sleep(0.05)
            pyautogui.press("end")
        except CaptureError:
            raise
        except (RuntimeError, OSError, ValueError) as exc:
            raise CaptureError("Failed to replace text in active field.", str(exc)) from exc

    def _resolve_paste_delay(self, source_app: str) -> float:
        """Resolve effective paste delay for source application.

        Args:
            source_app: Source process executable name.

        Returns:
            float: Delay in seconds.
        """
        base_delay_ms: int = max(0, int(self._settings.paste_delay_ms))
        process_key: str = source_app.strip().lower()
        if process_key and process_key in self._app_overrides:
            return max(0.0, self._app_overrides[process_key] / 1000.0)
        return max(0.0, base_delay_ms / 1000.0)

    @staticmethod
    def _load_app_overrides(file_path: Path) -> dict[str, int]:
        """Load source app paste delay overrides.

        Args:
            file_path: JSON path.

        Returns:
            dict[str, int]: Process delay map in milliseconds.
        """
        try:
            with file_path.open("r", encoding="utf-8") as handle:
                payload: object = json.load(handle)
            if not isinstance(payload, dict):
                return {}

            overrides: dict[str, int] = {}
            for key, value in payload.items():
                try:
                    overrides[str(key).strip().lower()] = int(value)
                except (TypeError, ValueError):
                    logger.warning("Invalid app override for key %s", key)
            return overrides
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Could not load app overrides: %s", exc)
            return {}
