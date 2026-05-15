"""Reusable confirmation dialog for destructive and non destructive actions."""

from __future__ import annotations

import logging

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPixmap, QShowEvent
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger(__name__)


class ConfirmDialog(QDialog):
    """Modal confirmation dialog with optional destructive styling and checkbox."""

    def __init__(
        self,
        title: str,
        message: str,
        confirm_text: str = "Confirm",
        cancel_text: str = "Cancel",
        destructive: bool = False,
        checkbox_text: str = "",
        parent: QWidget | None = None,
    ) -> None:
        """Initialize dialog UI.

        Args:
            title: Dialog title text.
            message: Main confirmation message.
            confirm_text: Confirm button label.
            cancel_text: Cancel button label.
            destructive: Whether confirm action is destructive.
            checkbox_text: Optional checkbox label.
            parent: Parent widget.
        """
        if isinstance(confirm_text, QWidget) and parent is None:
            parent = confirm_text
            confirm_text = "Confirm"

        super().__init__(parent)
        self._title: str = title
        self._checkbox_checked: bool = False
        self._checkbox: QCheckBox | None = None

        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedWidth(420)
        self.setMinimumHeight(160)

        self._init_ui(message, confirm_text, cancel_text, destructive, checkbox_text)

    def _init_ui(
        self,
        message: str,
        confirm_text: str,
        cancel_text: str,
        destructive: bool,
        checkbox_text: str,
    ) -> None:
        """Build dialog controls.

        Args:
            message: Message body.
            confirm_text: Confirm button text.
            cancel_text: Cancel button text.
            destructive: Whether to emphasize destructive styling.
            checkbox_text: Optional checkbox label.
        """
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        icon_title_row = QHBoxLayout()
        icon_title_row.setSpacing(12)

        icon_label = QLabel(self)
        icon_label.setFixedSize(32, 32)
        icon_label.setPixmap(self._draw_dialog_icon(destructive))

        title_label = QLabel(self._title, self)
        title_label.setStyleSheet("font-size: 15px; font-weight: 500;")

        icon_title_row.addWidget(icon_label)
        icon_title_row.addWidget(title_label)
        icon_title_row.addStretch(1)

        message_label = QLabel(message, self)
        message_label.setWordWrap(True)
        message_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        message_label.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        root.addLayout(icon_title_row)
        root.addWidget(message_label)

        if checkbox_text.strip():
            self._checkbox = QCheckBox(checkbox_text, self)
            self._checkbox.stateChanged.connect(self._on_checkbox_state_changed)
            root.addWidget(self._checkbox)

        separator = QFrame(self)
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("background-color: #2A3A50; border: none; min-height: 1px;")
        root.addWidget(separator)

        button_row = QHBoxLayout()
        button_row.addStretch(1)

        self._cancel_btn = QPushButton(cancel_text, self)
        self._cancel_btn.clicked.connect(self.reject)

        self._confirm_btn = QPushButton(confirm_text, self)
        if destructive:
            self._confirm_btn.setProperty("role", "destructive")
            self._cancel_btn.setDefault(True)
            self._cancel_btn.setAutoDefault(True)
        else:
            self._confirm_btn.setProperty("role", "primary")
            self._confirm_btn.setDefault(True)
            self._confirm_btn.setAutoDefault(True)

        self._confirm_btn.clicked.connect(self.accept)

        button_row.addWidget(self._cancel_btn)
        button_row.addWidget(self._confirm_btn)
        root.addLayout(button_row)

    def is_checkbox_checked(self) -> bool:
        """Return optional checkbox state.

        Returns:
            bool: True when optional checkbox is checked.
        """
        return self._checkbox_checked

    def showEvent(self, event: QShowEvent) -> None:
        """Center dialog on parent when shown.

        Args:
            event: Qt show event.
        """
        super().showEvent(event)
        self._center_on_parent()

    @staticmethod
    def ask(
        title: str,
        message: str,
        confirm_text: str = "Confirm",
        cancel_text: str = "Cancel",
        destructive: bool = False,
        checkbox_text: str = "",
        parent: QWidget | None = None,
    ) -> tuple[bool, bool]:
        """Show a confirmation dialog and return accept and checkbox state.

        Args:
            title: Dialog title.
            message: Main message.
            confirm_text: Confirm button text.
            cancel_text: Cancel button text.
            destructive: Whether to style as destructive.
            checkbox_text: Optional checkbox text.
            parent: Parent widget.

        Returns:
            tuple[bool, bool]: Accepted state and checkbox state.
        """
        dialog = ConfirmDialog(
            title=title,
            message=message,
            confirm_text=confirm_text,
            cancel_text=cancel_text,
            destructive=destructive,
            checkbox_text=checkbox_text,
            parent=parent,
        )
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        return accepted, dialog.is_checkbox_checked()

    @staticmethod
    def ask_destructive(
        title: str,
        message: str,
        confirm_text: str = "Delete",
        parent: QWidget | None = None,
    ) -> bool:
        """Show a destructive confirmation prompt.

        Args:
            title: Dialog title.
            message: Main message.
            confirm_text: Confirm button label.
            parent: Parent widget.

        Returns:
            bool: True when user confirms.
        """
        accepted, _ = ConfirmDialog.ask(
            title=title,
            message=message,
            confirm_text=confirm_text,
            destructive=True,
            parent=parent,
        )
        return accepted

    def _on_checkbox_state_changed(self, state: int) -> None:
        """Update stored checkbox state.

        Args:
            state: Qt checkbox state integer.
        """
        state_value = state.value if hasattr(state, "value") else state
        self._checkbox_checked = state_value == Qt.CheckState.Checked.value

    def _center_on_parent(self) -> None:
        """Center dialog inside parent geometry when available."""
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

        available = screen.availableGeometry()
        geometry = self.frameGeometry()
        geometry.moveCenter(available.center())
        self.move(geometry.topLeft())

    def _draw_dialog_icon(self, destructive: bool) -> QPixmap:
        """Draw warning or info icon.

        Args:
            destructive: Whether this is destructive.

        Returns:
            QPixmap: Icon pixmap.
        """
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if destructive:
            path = QPainterPath()
            path.moveTo(16, 3)
            path.lineTo(30, 28)
            path.lineTo(2, 28)
            path.closeSubpath()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#F39C12"))
            painter.drawPath(path)

            painter.setPen(QColor("#1E2A3A"))
            painter.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
            painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "!")
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#4A9FFF"))
            painter.drawEllipse(1, 1, 30, 30)

            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
            painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "i")

        painter.end()
        return pixmap
