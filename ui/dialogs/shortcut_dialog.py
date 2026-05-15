"""Dialog to record and validate global keyboard shortcuts."""

from __future__ import annotations

import logging

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtGui import QKeyEvent, QShowEvent
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.hotkey_manager import HotkeyManager

logger = logging.getLogger(__name__)


class ShortcutDialog(QDialog):
    """Modal dialog that captures a key combination and validates it."""

    def __init__(
        self,
        current_shortcut: str = "",
        parent: QWidget | None = None,
    ) -> None:
        """Initialize shortcut dialog.

        Args:
            current_shortcut: Existing shortcut text.
            parent: Parent widget.
        """
        super().__init__(parent)
        self.setWindowTitle("Set New Shortcut Key")
        self.setModal(True)
        self.setFixedSize(420, 280)

        self._captured_shortcut: str = ""
        self._is_valid: bool = False
        self._current_shortcut: str = current_shortcut
        self._recording: bool = False

        self._init_ui()

    def _init_ui(self) -> None:
        """Build shortcut dialog layout and controls."""
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        title = QLabel("Set New Keyboard Shortcut", self)
        title.setStyleSheet("font-size: 16px; font-weight: 500;")

        instruction = QLabel(
            "Press the key combination you want to use. Avoid using single "
            "modifier keys alone.",
            self,
        )
        instruction.setWordWrap(True)
        instruction.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        current_row = QHBoxLayout()
        current_label = QLabel("Current shortcut:", self)

        self._current_badge = QLabel(self._format_badge_text(self._current_shortcut), self)
        self._current_badge.setStyleSheet(
            "background: #1E3A6E; color: #4A9FFF; padding: 4px 12px;"
            "border-radius: 6px; font-weight: 500;"
        )

        current_row.addWidget(current_label)
        current_row.addWidget(self._current_badge)
        current_row.addStretch(1)

        self._capture_frame = QFrame(self)
        self._capture_frame.setFixedHeight(80)
        self._capture_frame.setStyleSheet(
            "background: #1A2433; border: 2px solid #2E4060; border-radius: 10px;"
        )

        capture_layout = QVBoxLayout(self._capture_frame)
        capture_layout.setContentsMargins(8, 8, 8, 8)
        capture_layout.setSpacing(4)

        self._capture_label = QLabel("Click below to start recording", self._capture_frame)
        self._capture_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._capture_label.setStyleSheet("font-size: 14px; color: #8B9BB4;")

        self._key_display = QLabel("", self._capture_frame)
        self._key_display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._key_display.setStyleSheet("font-size: 22px; font-weight: 600;")

        capture_layout.addWidget(self._capture_label)
        capture_layout.addWidget(self._key_display)

        self._record_btn = QPushButton("Click to Record Shortcut", self)
        self._record_btn.setProperty("role", "primary")
        self._record_btn.clicked.connect(self._start_recording)

        self._status_label = QLabel("", self)
        self._status_label.setVisible(False)
        self._status_label.setStyleSheet("font-size: 12px;")

        separator = QFrame(self)
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("background-color: #2A3A50; border: none; min-height: 1px;")

        buttons = QHBoxLayout()
        self._set_btn = QPushButton("Set Shortcut", self)
        self._set_btn.setProperty("role", "primary")
        self._set_btn.setEnabled(False)
        self._set_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancel", self)
        cancel_btn.clicked.connect(self.reject)

        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(self._set_btn)

        root.addWidget(title)
        root.addWidget(instruction)
        root.addLayout(current_row)
        root.addWidget(self._capture_frame)
        root.addWidget(self._record_btn)
        root.addWidget(self._status_label)
        root.addWidget(separator)
        root.addLayout(buttons)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Capture shortcut when recording mode is active.

        Args:
            event: Key press event.
        """
        if self._recording:
            self._capture_from_event(event)
            event.accept()
            return
        super().keyPressEvent(event)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # type: ignore[name-defined]
        """Capture key presses via event filter while recording.

        Args:
            watched: Event source object.
            event: Current event.

        Returns:
            bool: True when handled.
        """
        if self._recording and event.type() == QEvent.Type.KeyPress:
            key_event = event
            if isinstance(key_event, QKeyEvent):
                self._capture_from_event(key_event)
                return True
        return super().eventFilter(watched, event)

    def get_shortcut(self) -> str:
        """Return captured shortcut string.

        Returns:
            str: Captured shortcut.
        """
        return self._captured_shortcut

    def accept(self) -> None:
        """Accept dialog only when captured shortcut is valid."""
        if self._is_valid:
            super().accept()
            return

        self._status_label.setVisible(True)
        self._status_label.setText("x Please record a valid shortcut first.")
        self._status_label.setStyleSheet("font-size: 12px; color: #E74C3C;")

    def showEvent(self, event: QShowEvent) -> None:
        """Center dialog on parent when shown.

        Args:
            event: Show event.
        """
        super().showEvent(event)
        self._center_on_parent()

    def _start_recording(self) -> None:
        """Enable recording mode and prepare capture UI."""
        self._recording = True
        self._is_valid = False
        self._set_btn.setEnabled(False)
        self._captured_shortcut = ""
        self._key_display.setText("")
        self._status_label.setVisible(False)
        self._capture_label.setText("Recording... Press your keys now")

        self._record_btn.setText("Recording... Press your keys now")
        self._capture_frame.setStyleSheet(
            "background: #1A2433; border: 2px solid #4A9FFF; border-radius: 10px;"
        )

        self.installEventFilter(self)
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
        self.grabKeyboard()

    def _stop_recording(self) -> None:
        """Disable recording mode and restore controls."""
        if self._recording:
            self.releaseKeyboard()
            self.removeEventFilter(self)

        self._recording = False
        self._record_btn.setText("Click to Record Shortcut")
        self._capture_label.setText("Captured shortcut")
        self._capture_frame.setStyleSheet(
            "background: #1A2433; border: 2px solid #2E4060; border-radius: 10px;"
        )

    def _capture_from_event(self, event: QKeyEvent) -> None:
        """Build shortcut string from key event and validate it.

        Args:
            event: Key event.
        """
        shortcut = self._build_shortcut_from_event(event)
        if not shortcut:
            return

        self._key_display.setText(self._format_badge_text(shortcut))
        self._validate_shortcut(shortcut)
        self._stop_recording()

    def _build_shortcut_from_event(self, event: QKeyEvent) -> str:
        """Create normalized keyboard format shortcut from key event.

        Args:
            event: Key event.

        Returns:
            str: Shortcut text or empty string.
        """
        modifier_tokens: list[str] = []
        modifiers = event.modifiers()

        if modifiers & Qt.KeyboardModifier.ControlModifier:
            modifier_tokens.append("ctrl")
        if modifiers & Qt.KeyboardModifier.AltModifier:
            modifier_tokens.append("alt")
        if modifiers & Qt.KeyboardModifier.ShiftModifier:
            modifier_tokens.append("shift")

        key_name = self._key_to_name(event.key())
        if not key_name:
            return ""

        if key_name in {"ctrl", "alt", "shift", "meta"}:
            return ""

        return "+".join(modifier_tokens + [key_name])

    def _key_to_name(self, key: int) -> str:
        """Map Qt key code to keyboard package token.

        Args:
            key: Qt key code.

        Returns:
            str: Keyboard token.
        """
        key_map: dict[int, str] = {
            int(Qt.Key.Key_Space): "space",
            int(Qt.Key.Key_Return): "enter",
            int(Qt.Key.Key_Enter): "enter",
            int(Qt.Key.Key_Tab): "tab",
            int(Qt.Key.Key_Backspace): "backspace",
            int(Qt.Key.Key_Escape): "esc",
            int(Qt.Key.Key_Delete): "delete",
            int(Qt.Key.Key_Insert): "insert",
            int(Qt.Key.Key_Home): "home",
            int(Qt.Key.Key_End): "end",
            int(Qt.Key.Key_PageUp): "page up",
            int(Qt.Key.Key_PageDown): "page down",
            int(Qt.Key.Key_Up): "up",
            int(Qt.Key.Key_Down): "down",
            int(Qt.Key.Key_Left): "left",
            int(Qt.Key.Key_Right): "right",
            int(Qt.Key.Key_Control): "ctrl",
            int(Qt.Key.Key_Shift): "shift",
            int(Qt.Key.Key_Alt): "alt",
            int(Qt.Key.Key_Meta): "meta",
        }

        if key in key_map:
            return key_map[key]

        if int(Qt.Key.Key_A) <= key <= int(Qt.Key.Key_Z):
            return chr(key).lower()

        if int(Qt.Key.Key_0) <= key <= int(Qt.Key.Key_9):
            return chr(key)

        if int(Qt.Key.Key_F1) <= key <= int(Qt.Key.Key_F24):
            return f"f{key - int(Qt.Key.Key_F1) + 1}"

        return ""

    def _validate_shortcut(self, shortcut: str) -> None:
        """Validate shortcut and update status UI.

        Args:
            shortcut: Shortcut candidate.
        """
        self._captured_shortcut = shortcut
        is_valid, message = HotkeyManager.validate_shortcut(shortcut)

        warning_shortcuts = {
            "alt+tab",
            "ctrl+shift+esc",
            "win+r",
            "win+l",
            "ctrl+alt+t",
        }

        self._status_label.setVisible(True)

        if is_valid and shortcut in warning_shortcuts:
            self._status_label.setText(
                "! This shortcut may conflict with a common system shortcut."
            )
            self._status_label.setStyleSheet("font-size: 12px; color: #F39C12;")
            self._is_valid = True
            self._set_btn.setEnabled(True)
            return

        if is_valid:
            self._status_label.setText("ok This shortcut is available.")
            self._status_label.setStyleSheet("font-size: 12px; color: #2ECC71;")
            self._is_valid = True
            self._set_btn.setEnabled(True)
            return

        self._status_label.setText(f"x Conflict detected: {message}")
        self._status_label.setStyleSheet("font-size: 12px; color: #E74C3C;")
        self._is_valid = False
        self._set_btn.setEnabled(False)

    def _format_badge_text(self, shortcut: str) -> str:
        """Format shortcut text as badge style notation.

        Args:
            shortcut: Shortcut text.

        Returns:
            str: Badge text.
        """
        if not shortcut.strip():
            return "None"

        pretty_parts: list[str] = []
        for part in shortcut.split("+"):
            normalized = part.strip().lower()
            if normalized == "ctrl":
                pretty_parts.append("[Ctrl]")
            elif normalized == "alt":
                pretty_parts.append("[Alt]")
            elif normalized == "shift":
                pretty_parts.append("[Shift]")
            elif normalized == "space":
                pretty_parts.append("[Space]")
            elif normalized == "enter":
                pretty_parts.append("[Enter]")
            else:
                pretty_parts.append(f"[{normalized.capitalize()}]")

        return " + ".join(pretty_parts)

    def _center_on_parent(self) -> None:
        """Center dialog in parent or active screen."""
        parent = self.parentWidget()
        if parent is not None:
            parent_center = parent.frameGeometry().center()
            geometry = self.frameGeometry()
            geometry.moveCenter(parent_center)
            self.move(geometry.topLeft())
            return

        screen = self.screen()
        if screen is None:
            return

        geometry = self.frameGeometry()
        geometry.moveCenter(screen.availableGeometry().center())
        self.move(geometry.topLeft())
