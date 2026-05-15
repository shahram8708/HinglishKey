"""Text capture strategies for extracting recent user input from active fields."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import pyautogui
import pyperclip
from pywinauto import Desktop

from core.exceptions import CaptureError, PasswordFieldError
from models.settings_model import SettingsModel
from utils import platform_utils
from utils.constants import APP_OVERRIDES_PATH, DEFAULT_PASTE_DELAY_MS

logger = logging.getLogger(__name__)


class TextCapture:
    """Capture recent text from the currently focused input field."""

    def __init__(self, settings: SettingsModel) -> None:
        """Initialize capture component.

        Args:
            settings: In memory settings model.
        """
        self._settings: SettingsModel = settings
        self._app_overrides: dict[str, int] = self._load_app_overrides(APP_OVERRIDES_PATH)
        self._pre_capture_clipboard: str = ""

    def capture(self) -> tuple[str, str, str]:
        """Capture text with the active capture strategy.

        Returns:
            tuple[str, str, str]: Captured text, source process name, source window title.

        Raises:
            PasswordFieldError: If focused control is a password field.
            CaptureError: If any capture step fails.
        """
        try:
            try:
                self._pre_capture_clipboard = pyperclip.paste()
            except (pyperclip.PyperclipException, RuntimeError, OSError) as exc:
                raise CaptureError("Unable to read clipboard before capture.", str(exc)) from exc

            source_app: str = platform_utils.get_active_window_process_name().strip().lower()
            source_window_title: str = platform_utils.get_active_window_title().strip()

            if self._settings.ignore_password_fields and self._is_password_field():
                raise PasswordFieldError(
                    "Password field detected - translation blocked for security."
                )

            capture_mode: str = self._settings.capture_mode.strip().lower()
            if capture_mode == "sentence":
                self._capture_sentence()
            elif capture_mode == "paragraph":
                self._capture_paragraph()
            elif capture_mode == "word_count":
                self._capture_word_count(self._settings.word_count_limit)
            elif capture_mode == "full_field":
                self._capture_full_field()
            else:
                raise CaptureError(f"Unsupported capture mode: {capture_mode}")

            captured_text: str = self._read_clipboard_with_retry()
            cleaned_text: str = captured_text.strip()

            return cleaned_text, source_app, source_window_title
        except PasswordFieldError:
            raise
        except CaptureError:
            raise
        except Exception as exc:
            raise CaptureError("Failed to capture text from active field.", str(exc)) from exc

    def _capture_sentence(self) -> None:
        """Capture all text before the caret for translation."""
        try:
            pyautogui.hotkey("ctrl", "shift", "home")
            pyautogui.hotkey("ctrl", "c")
            time.sleep(0.1)

            selected_text: str = pyperclip.paste()
            if not selected_text.strip():
                return

            full_text: str = selected_text.strip()
            pyperclip.copy(full_text)
            pyautogui.hotkey("ctrl", "v")
            time.sleep(0.08)
            pyautogui.hotkey("ctrl", "shift", "home")
        except (pyperclip.PyperclipException, RuntimeError, OSError, ValueError) as exc:
            raise CaptureError("Sentence capture failed.", str(exc)) from exc

    def _capture_paragraph(self) -> None:
        """Capture the last non empty paragraph before the caret."""
        try:
            pyautogui.hotkey("ctrl", "shift", "home")
            pyautogui.hotkey("ctrl", "c")
            time.sleep(0.05)

            selected_text: str = pyperclip.paste()
            if not selected_text.strip():
                return

            paragraphs: list[str] = [
                paragraph.strip() for paragraph in selected_text.split("\n\n") if paragraph.strip()
            ]
            if not paragraphs:
                return

            last_paragraph: str = paragraphs[-1]
            pyperclip.copy(last_paragraph)
            pyautogui.hotkey("ctrl", "v")
            time.sleep(0.05)
            self._reselect_words(last_paragraph)
        except (pyperclip.PyperclipException, RuntimeError, OSError, ValueError) as exc:
            raise CaptureError("Paragraph capture failed.", str(exc)) from exc

    def _capture_word_count(self, word_count: int) -> None:
        """Capture a fixed number of words backward from caret.

        Args:
            word_count: Number of words to select.
        """
        safe_word_count: int = max(1, int(word_count))
        try:
            for _ in range(safe_word_count):
                pyautogui.hotkey("ctrl", "shift", "left")
            pyautogui.hotkey("ctrl", "c")
            time.sleep(0.05)
        except (RuntimeError, OSError, ValueError) as exc:
            raise CaptureError("Word count capture failed.", str(exc)) from exc

    def _capture_full_field(self) -> None:
        """Capture the full active text field using select all."""
        try:
            pyautogui.hotkey("ctrl", "a")
            pyautogui.hotkey("ctrl", "c")
            time.sleep(0.05)
        except (RuntimeError, OSError, ValueError) as exc:
            raise CaptureError("Full field capture failed.", str(exc)) from exc

    def _is_password_field(self) -> bool:
        """Return True if focused control appears to be a password field.

        Returns:
            bool: True when password style UIA element is focused.
        """
        try:
            desktop = Desktop(backend="uia")
            focused_control = None
            if hasattr(desktop, "get_focus"):
                focused_control = desktop.get_focus()
            elif hasattr(desktop, "get_focused_control"):
                focused_control = desktop.get_focused_control()

            if focused_control is None:
                return False

            wrapper = (
                focused_control.wrapper_object()
                if hasattr(focused_control, "wrapper_object")
                else focused_control
            )
            element_info = getattr(wrapper, "element_info", None)
            control_type: str = str(getattr(element_info, "control_type", ""))

            is_password: bool = bool(getattr(element_info, "is_password", False))
            if not is_password and hasattr(wrapper, "get_properties"):
                properties: dict[str, object] = wrapper.get_properties()
                is_password = bool(
                    properties.get("is_password") or properties.get("is_password_edit")
                )

            if not is_password:
                iface_value = getattr(wrapper, "iface_value", None)
                if iface_value is not None and hasattr(iface_value, "CurrentIsPassword"):
                    is_password = bool(iface_value.CurrentIsPassword)

            return control_type == "Edit" and is_password
        except Exception:
            return False

    def get_paste_delay(self, process_name: str) -> float:
        """Get paste delay for a source process.

        Args:
            process_name: Source executable name.

        Returns:
            float: Delay in seconds.
        """
        default_delay_ms: int = int(self._app_overrides.get("default", DEFAULT_PASTE_DELAY_MS))
        process_key: str = process_name.strip().lower()
        override_ms: int = int(self._app_overrides.get(process_key, default_delay_ms))
        return max(0.0, override_ms / 1000.0)

    def restore_clipboard(self) -> None:
        """Restore clipboard content captured before text extraction."""
        try:
            pyperclip.copy(self._pre_capture_clipboard)
        except (pyperclip.PyperclipException, RuntimeError, OSError) as exc:
            logger.error("Failed to restore clipboard content: %s", exc)

    def _reselect_words(self, text: str) -> None:
        """Reselect inserted text to keep replacement behavior consistent.

        Args:
            text: Text that was pasted back into the selected field.
        """
        token_count: int = max(1, len([token for token in text.split() if token.strip()]))
        for _ in range(token_count):
            pyautogui.hotkey("ctrl", "shift", "left")

    def _read_clipboard_with_retry(self) -> str:
        """Read clipboard and retry once after short delay when empty.

        Returns:
            str: Clipboard text.

        Raises:
            CaptureError: If clipboard cannot be read.
        """
        try:
            captured_text: str = pyperclip.paste()
            if captured_text.strip():
                return captured_text

            time.sleep(0.1)
            return pyperclip.paste()
        except (pyperclip.PyperclipException, RuntimeError, OSError) as exc:
            raise CaptureError("Unable to read clipboard after capture.", str(exc)) from exc

    @staticmethod
    def _load_app_overrides(file_path: Path) -> dict[str, int]:
        """Load per app paste delay overrides from JSON file.

        Args:
            file_path: JSON file path.

        Returns:
            dict[str, int]: Process delay mapping in milliseconds.
        """
        try:
            if not file_path.exists():
                return {"default": DEFAULT_PASTE_DELAY_MS}

            with file_path.open("r", encoding="utf-8") as handle:
                payload: object = json.load(handle)

            if isinstance(payload, dict):
                parsed: dict[str, int] = {}
                for key, value in payload.items():
                    try:
                        parsed[str(key).strip().lower()] = int(value)
                    except (TypeError, ValueError):
                        logger.warning("Skipping invalid app override value for key %s", key)
                if "default" not in parsed:
                    parsed["default"] = DEFAULT_PASTE_DELAY_MS
                return parsed

            return {"default": DEFAULT_PASTE_DELAY_MS}
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to load app overrides from %s: %s", file_path, exc)
            return {"default": DEFAULT_PASTE_DELAY_MS}
