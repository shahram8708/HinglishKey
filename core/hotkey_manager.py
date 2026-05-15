"""Global hotkey registration and event bridging for HinglishKey."""

from __future__ import annotations

import logging
import threading

import keyboard
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from utils.constants import DEFAULT_HOTKEY, DEFAULT_SHOW_WINDOW_HOTKEY

logger = logging.getLogger(__name__)


class HotkeyManager(QObject):
    """Register and monitor global keyboard shortcuts.

    This class uses the `keyboard` package for low level global hooks and safely
    forwards callback execution to the Qt main thread.
    """

    shortcut_pressed = pyqtSignal()
    show_window_pressed = pyqtSignal()
    auto_trigger_pressed = pyqtSignal()
    shortcut_conflict_detected = pyqtSignal(str)
    hotkey_registered = pyqtSignal(str)

    _blocked_shortcuts: set[str] = {
        "ctrl+c",
        "ctrl+v",
        "ctrl+z",
        "ctrl+a",
        "ctrl+s",
        "alt+f4",
        "ctrl+alt+del",
    }
    _modifier_only_tokens: set[str] = {"ctrl", "alt", "shift", "win", "windows", "cmd"}

    def __init__(
        self,
        primary_shortcut: str = DEFAULT_HOTKEY,
        secondary_shortcut: str = "",
        show_window_shortcut: str = DEFAULT_SHOW_WINDOW_HOTKEY,
        auto_mode_triggers: list[str] | None = None,
    ) -> None:
        """Initialize the hotkey manager and register shortcuts.

        Args:
            primary_shortcut: Main global hotkey combination.
            secondary_shortcut: Optional secondary shortcut combination.
            show_window_shortcut: Shortcut to show the main application window.
            auto_mode_triggers: Trigger keys used for auto translation mode.
        """
        super().__init__()
        self._primary_shortcut: str = primary_shortcut.strip().lower()
        self._secondary_shortcut: str = secondary_shortcut.strip().lower()
        self._show_window_shortcut: str = show_window_shortcut.strip().lower()
        self._auto_mode_enabled: bool = False
        self._auto_trigger_hook = None
        self._registered_hotkey_handles: list[object] = []
        trigger_tokens = auto_mode_triggers if auto_mode_triggers is not None else [".", "!", "?", "enter"]
        self._auto_trigger_tokens: set[str] = {
            token.strip().lower() for token in trigger_tokens if token and token.strip()
        }
        self._is_active: bool = False
        self._hook_thread: threading.Thread | None = None
        self._register_hotkeys()

    @staticmethod
    def _is_punctuation_key(key_name: str) -> bool:
        """Return True when key name represents punctuation or symbol input."""
        punctuation_aliases: set[str] = {
            "dot",
            "period",
            "comma",
            "semicolon",
            "colon",
            "apostrophe",
            "quote",
            "left bracket",
            "right bracket",
            "backslash",
            "slash",
            "grave",
            "minus",
            "equal",
        }
        if len(key_name) == 1:
            return not key_name.isalnum() and not key_name.isspace()
        return key_name in punctuation_aliases

    def _normalize_key_name(self, key_name: str) -> str:
        """Normalize keyboard event key names to predictable trigger tokens."""
        lowered = key_name.strip().lower()
        key_aliases: dict[str, str] = {
            "return": "enter",
            "spacebar": "space",
            "period": ".",
            "dot": ".",
            "decimal": ".",
            "exclamation": "!",
            "question": "?",
            "question mark": "?",
        }
        return key_aliases.get(lowered, lowered)

    def _is_auto_trigger_key(self, key_name: str) -> bool:
        """Check whether a normalized key name should trigger auto translation."""
        if key_name in self._auto_trigger_tokens:
            return True

        if key_name == "enter" and "enter" in self._auto_trigger_tokens:
            return True

        # Real world typing often includes punctuation aliases across layouts.
        if key_name == "." and any(token in self._auto_trigger_tokens for token in {".", "dot", "period"}):
            return True
        if key_name == "!" and any(token in self._auto_trigger_tokens for token in {"!", "exclamation"}):
            return True
        if key_name == "?" and any(token in self._auto_trigger_tokens for token in {"?", "question", "question mark"}):
            return True

        # Always support symbol based triggering in auto mode.
        return self._is_punctuation_key(key_name)

    def _register_auto_trigger_hook(self) -> None:
        """Register keyboard hook that emits signal for auto mode triggers."""
        try:
            if self._auto_trigger_hook is not None:
                keyboard.unhook(self._auto_trigger_hook)
                self._auto_trigger_hook = None
        except Exception as exc:
            logger.warning("Failed to remove previous auto trigger hook: %s", exc)

        def _on_key_release(event: object) -> None:
            if not self._auto_mode_enabled:
                return

            event_name = str(getattr(event, "name", "")).strip()
            if not event_name:
                return

            normalized = self._normalize_key_name(event_name)
            if normalized == "1" and keyboard.is_pressed("shift"):
                normalized = "!"
            elif normalized == "/" and keyboard.is_pressed("shift"):
                normalized = "?"
            elif normalized == "period" and keyboard.is_pressed("shift"):
                normalized = ">"
            elif normalized == "semicolon" and keyboard.is_pressed("shift"):
                normalized = ":"
            if self._is_auto_trigger_key(normalized):
                self.auto_trigger_pressed.emit()

        try:
            self._auto_trigger_hook = keyboard.on_release(_on_key_release, suppress=False)
        except Exception as exc:
            logger.warning("Failed to register auto trigger hook: %s", exc)
            self._auto_trigger_hook = None

    @staticmethod
    def validate_shortcut(shortcut: str) -> tuple[bool, str]:
        """Validate a user supplied shortcut string.

        Args:
            shortcut: Hotkey text such as ``ctrl+space``.

        Returns:
            tuple[bool, str]: ``(True, "")`` if valid, else ``(False, reason)``.
        """
        normalized: str = "+".join(
            part.strip().lower() for part in shortcut.split("+") if part.strip()
        )
        if not normalized:
            return False, "Shortcut cannot be empty."

        parts: list[str] = normalized.split("+")
        if any(not part for part in parts):
            return False, "Shortcut format is invalid."

        if len(set(parts)) != len(parts):
            return False, "Shortcut contains duplicate keys."

        if all(part in HotkeyManager._modifier_only_tokens for part in parts):
            return False, "Shortcut must include at least one non modifier key."

        if normalized in HotkeyManager._blocked_shortcuts:
            return False, "Shortcut is reserved by the operating system."

        return True, ""

    def _register_hotkeys(self) -> None:
        """Register configured hotkeys with thread safe Qt callback forwarding."""
        self._clear_registered_hotkeys()

        self._is_active = False

        is_valid_primary, reason = self.validate_shortcut(self._primary_shortcut)
        if not is_valid_primary:
            logger.error("Primary shortcut validation failed: %s", reason)
            self.shortcut_conflict_detected.emit(self._primary_shortcut)
            return

        if self._secondary_shortcut:
            is_valid_secondary, secondary_reason = self.validate_shortcut(
                self._secondary_shortcut
            )
            if not is_valid_secondary:
                logger.error("Secondary shortcut validation failed: %s", secondary_reason)
                self.shortcut_conflict_detected.emit(self._secondary_shortcut)
                return

        def _hotkey_callback() -> None:
            self.shortcut_pressed.emit()

        def _show_window_callback() -> None:
            self.show_window_pressed.emit()

        try:
            primary_handle = keyboard.add_hotkey(
                self._primary_shortcut,
                _hotkey_callback,
                suppress=True,
            )
            self._registered_hotkey_handles.append(primary_handle)
            if self._secondary_shortcut:
                secondary_handle = keyboard.add_hotkey(
                    self._secondary_shortcut,
                    _hotkey_callback,
                    suppress=True,
                )
                self._registered_hotkey_handles.append(secondary_handle)
            if self._show_window_shortcut:
                show_window_handle = keyboard.add_hotkey(
                    self._show_window_shortcut,
                    _show_window_callback,
                    suppress=False,
                )
                self._registered_hotkey_handles.append(show_window_handle)

            self._register_auto_trigger_hook()

            self._is_active = True
            self.hotkey_registered.emit(self._primary_shortcut)
            logger.info("Registered hotkey: %s", self._primary_shortcut)
            if self._secondary_shortcut:
                logger.info("Registered secondary hotkey: %s", self._secondary_shortcut)
            if self._show_window_shortcut:
                logger.info("Registered show window hotkey: %s", self._show_window_shortcut)
        except Exception as exc:
            logger.exception("Failed to register hotkey(s): %s", exc)
            self._clear_registered_hotkeys()
            self._is_active = False
            self.shortcut_conflict_detected.emit(self._primary_shortcut)

    def _clear_registered_hotkeys(self) -> None:
        """Remove only hotkeys created by this manager instance."""
        for handle in self._registered_hotkey_handles:
            try:
                keyboard.remove_hotkey(handle)
            except Exception as exc:
                logger.debug("Failed removing hotkey handle %s: %s", handle, exc)
        self._registered_hotkey_handles.clear()

    @pyqtSlot()
    def _on_shortcut_fired(self) -> None:
        """Emit shortcut pressed signal from the Qt main thread."""
        self.shortcut_pressed.emit()

    def update_shortcut(self, new_primary: str, new_secondary: str = "", new_show_window: str = "") -> bool:
        """Update shortcut configuration and apply registration immediately.

        Args:
            new_primary: New primary shortcut text.
            new_secondary: New optional secondary shortcut text.
            new_show_window: New show window shortcut text.

        Returns:
            bool: True when registration succeeded.
        """
        self._primary_shortcut = new_primary.strip().lower()
        self._secondary_shortcut = new_secondary.strip().lower()
        if new_show_window:
            self._show_window_shortcut = new_show_window.strip().lower()
        self._register_hotkeys()
        return self._is_active

    def update_auto_triggers(self, triggers: list[str]) -> None:
        """Update configured auto trigger tokens used in auto translation mode."""
        self._auto_trigger_tokens = {
            token.strip().lower() for token in triggers if token and token.strip()
        }

    def set_auto_mode_enabled(self, enabled: bool) -> None:
        """Enable or disable symbol based auto translation trigger handling."""
        self._auto_mode_enabled = enabled

    def pause(self) -> None:
        """Temporarily disable all registered hotkeys."""
        self._clear_registered_hotkeys()
        self._is_active = False

    def resume(self) -> None:
        """Re register hotkeys after pause."""
        self._register_hotkeys()

    def is_active(self) -> bool:
        """Return whether hotkeys are currently active.

        Returns:
            bool: Active state.
        """
        return self._is_active

    def cleanup(self) -> None:
        """Release all hotkeys during application shutdown."""
        self._clear_registered_hotkeys()
        try:
            if self._auto_trigger_hook is not None:
                keyboard.unhook(self._auto_trigger_hook)
                self._auto_trigger_hook = None
        except Exception as exc:
            logger.warning("Failed to cleanup auto trigger hook: %s", exc)
        self._is_active = False
