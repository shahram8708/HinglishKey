"""Segmented mode toggle component for translation mode switching."""

from __future__ import annotations

import logging

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QSizePolicy, QWidget

logger = logging.getLogger(__name__)


class ModeToggle(QWidget):
    """Three state segmented toggle for manual, auto, and paused modes."""

    mode_changed = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize the mode toggle segmented control.

        Args:
            parent: Optional parent widget.
        """
        super().__init__(parent)
        self.setAccessibleName("Translation mode toggle")

        self._layout: QHBoxLayout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        self._button_group: QButtonGroup = QButtonGroup(self)
        self._button_group.setExclusive(True)

        self._manual_button: QPushButton = self._create_button(
            text="Manual",
            tooltip="Translation only occurs when you press the shortcut key.",
            accessible_name="Manual mode",
        )
        self._auto_button: QPushButton = self._create_button(
            text="Auto",
            tooltip=(
                "Translation triggers automatically after sentence ending punctuation."
            ),
            accessible_name="Auto mode",
        )
        self._paused_button: QPushButton = self._create_button(
            text="Paused",
            tooltip="All translation is suspended. Keyboard hooks are inactive.",
            accessible_name="Paused mode",
        )

        self._manual_button.setStyleSheet(
            "QPushButton {"
            "border-top-right-radius: 0px;"
            "border-bottom-right-radius: 0px;"
            "}"
        )
        self._auto_button.setStyleSheet(
            "QPushButton {"
            "border-radius: 0px;"
            "border-left-width: 0px;"
            "border-right-width: 0px;"
            "}"
        )
        self._paused_button.setStyleSheet(
            "QPushButton {"
            "border-top-left-radius: 0px;"
            "border-bottom-left-radius: 0px;"
            "}"
        )

        for button in (self._manual_button, self._auto_button, self._paused_button):
            self._button_group.addButton(button)
            self._layout.addWidget(button)

        self._manual_button.setChecked(True)
        self._button_group.buttonClicked.connect(self._on_mode_selected)

        self.setTabOrder(self._manual_button, self._auto_button)
        self.setTabOrder(self._auto_button, self._paused_button)

    def set_mode(self, mode: str) -> None:
        """Set selected mode without emitting ``mode_changed``.

        Args:
            mode: Mode key, one of ``manual``, ``auto``, or ``paused``.
        """
        normalized_mode: str = mode.strip().lower()
        mode_to_button: dict[str, QPushButton] = {
            "manual": self._manual_button,
            "auto": self._auto_button,
            "paused": self._paused_button,
        }
        target_button: QPushButton | None = mode_to_button.get(normalized_mode)
        if target_button is None:
            logger.warning("Unsupported mode for ModeToggle.set_mode: %s", mode)
            return

        self._button_group.blockSignals(True)
        target_button.setChecked(True)
        self._button_group.blockSignals(False)

    def current_mode(self) -> str:
        """Return current selected mode string.

        Returns:
            str: Current mode key.
        """
        if self._manual_button.isChecked():
            return "manual"
        if self._auto_button.isChecked():
            return "auto"
        return "paused"

    def _on_mode_selected(self, button: QPushButton) -> None:
        """Emit mode key when user selects a segment.

        Args:
            button: Clicked button.
        """
        mode_map: dict[str, str] = {
            "manual": "manual",
            "auto": "auto",
            "paused": "paused",
        }
        mode_key: str = mode_map.get(button.text().strip().lower(), "manual")
        self.mode_changed.emit(mode_key)

    def _create_button(self, text: str, tooltip: str, accessible_name: str) -> QPushButton:
        """Create a configured segmented button.

        Args:
            text: Button text.
            tooltip: Tooltip text.
            accessible_name: Accessibility label.

        Returns:
            QPushButton: Configured mode button.
        """
        button = QPushButton(text, self)
        button.setCheckable(True)
        button.setProperty("role", "mode-btn")
        button.setToolTip(tooltip)
        button.setAccessibleName(accessible_name)
        button.setMinimumHeight(36)
        button.setFocusPolicy(button.focusPolicy())
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return button
