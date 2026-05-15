"""Clipboard and paste interaction helpers."""

from __future__ import annotations

import logging
import time

import pyautogui
import pyperclip

from core.exceptions import CaptureError

logger = logging.getLogger(__name__)


class ClipboardService:
    """Manage clipboard read, write, restore, and paste simulation operations."""

    def __init__(self) -> None:
        """Initialize clipboard service state."""
        self._saved_content: str = ""

    def save(self) -> str:
        """Save current clipboard content.

        Returns:
            str: Saved clipboard text.

        Raises:
            CaptureError: If clipboard cannot be read.
        """
        try:
            self._saved_content = pyperclip.paste()
            return self._saved_content
        except (pyperclip.PyperclipException, RuntimeError, OSError) as exc:
            raise CaptureError("Failed to read clipboard content.", str(exc)) from exc

    def restore(self) -> None:
        """Restore last saved clipboard content."""
        try:
            pyperclip.copy(self._saved_content)
        except (pyperclip.PyperclipException, RuntimeError, OSError) as exc:
            logger.error("Failed to restore clipboard content: %s", exc)

    def copy(self, text: str) -> None:
        """Copy provided text to clipboard.

        Args:
            text: Text to copy.

        Raises:
            CaptureError: If clipboard write fails.
        """
        try:
            pyperclip.copy(text)
        except (pyperclip.PyperclipException, RuntimeError, OSError) as exc:
            raise CaptureError("Failed to copy text to clipboard.", str(exc)) from exc

    def paste_to_active_field(self, paste_delay_seconds: float = 0.1) -> None:
        """Paste clipboard to active field with small timing delays.

        Args:
            paste_delay_seconds: Delay before triggering paste.

        Raises:
            CaptureError: If paste simulation fails.
        """
        try:
            time.sleep(max(0.0, paste_delay_seconds))
            pyautogui.hotkey("ctrl", "v")
            time.sleep(0.05)
            pyautogui.press("end")
        except (RuntimeError, OSError, ValueError) as exc:
            raise CaptureError("Failed to paste clipboard content.", str(exc)) from exc

    def get_current(self) -> str:
        """Read current clipboard content.

        Returns:
            str: Clipboard text, or empty string when unavailable.
        """
        try:
            return pyperclip.paste()
        except (pyperclip.PyperclipException, RuntimeError, OSError):
            return ""
