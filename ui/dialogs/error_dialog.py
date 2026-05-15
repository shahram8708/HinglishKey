"""Error dialog with optional technical details and copy report support."""

from __future__ import annotations

import logging

import pyperclip
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPixmap, QShowEvent
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger(__name__)


class ErrorDialog(QDialog):
    """Modal dialog for presenting user friendly and technical error information."""

    def __init__(
        self,
        title: str,
        description: str,
        suggested_fix: str = "",
        stack_trace: str = "",
        parent: QWidget | None = None,
    ) -> None:
        """Initialize error dialog.

        Args:
            title: Error title.
            description: User facing description.
            suggested_fix: Optional suggested fix text.
            stack_trace: Optional technical details.
            parent: Parent widget.
        """
        super().__init__(parent)
        self._title: str = title
        self._description: str = description
        self._suggested_fix: str = suggested_fix
        self._stack_trace: str = stack_trace

        self.setWindowTitle(f"Error - {title}")
        self.setModal(True)
        self.setMinimumSize(480, 240)
        self.setMaximumWidth(600)

        self._init_ui(title, description, suggested_fix, stack_trace)

    def _init_ui(
        self,
        title: str,
        description: str,
        suggested_fix: str,
        stack_trace: str,
    ) -> None:
        """Build dialog controls.

        Args:
            title: Error title.
            description: Main description.
            suggested_fix: Optional suggested fix text.
            stack_trace: Optional technical details.
        """
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        header = QHBoxLayout()
        header.setSpacing(12)

        icon_label = QLabel(self)
        icon_label.setFixedSize(32, 32)
        icon_label.setPixmap(self._draw_error_icon())

        title_label = QLabel(title, self)
        title_label.setStyleSheet("font-size: 15px; font-weight: 500; color: #E74C3C;")

        header.addWidget(icon_label)
        header.addWidget(title_label)
        header.addStretch(1)

        description_label = QLabel(description, self)
        description_label.setWordWrap(True)
        description_label.setStyleSheet("font-size: 13px;")

        root.addLayout(header)
        root.addWidget(description_label)

        if suggested_fix.strip():
            fix_label = QLabel(f"Tip: {suggested_fix}", self)
            fix_label.setWordWrap(True)
            fix_label.setStyleSheet(
                "font-size: 12px; color: #8B9BB4;"
                "background: #1E2A1E; border-radius: 6px; padding: 8px 12px;"
            )
            root.addWidget(fix_label)

        self._details_btn: QPushButton | None = None
        self._details_widget: QTextEdit | None = None
        self._details_visible: bool = False

        if stack_trace.strip():
            self._details_btn = QPushButton("Show Technical Details v", self)
            self._details_btn.setStyleSheet(
                "QPushButton {"
                "background: transparent; border: none; color: #4A9FFF;"
                "padding: 0; text-align: left; font-size: 12px;"
                "}"
            )
            self._details_btn.clicked.connect(self._toggle_details)
            root.addWidget(self._details_btn)

            self._details_widget = QTextEdit(self)
            self._details_widget.setReadOnly(True)
            self._details_widget.setVisible(False)
            self._details_widget.setFixedHeight(120)
            self._details_widget.setStyleSheet(
                "font-family: Consolas, 'Courier New', monospace;"
                "font-size: 11px; background: #1A2433; border-radius: 8px;"
            )
            self._details_widget.setPlainText(stack_trace)
            root.addWidget(self._details_widget)

        separator = QFrame(self)
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("background-color: #2A3A50; border: none; min-height: 1px;")
        root.addWidget(separator)

        buttons = QHBoxLayout()

        self._copy_btn = QPushButton("Copy Error Report", self)
        self._copy_btn.clicked.connect(self._copy_error_report)

        ok_btn = QPushButton("OK", self)
        ok_btn.setProperty("role", "primary")
        ok_btn.clicked.connect(self.accept)

        buttons.addWidget(self._copy_btn)
        buttons.addStretch(1)
        buttons.addWidget(ok_btn)

        root.addLayout(buttons)

    def showEvent(self, event: QShowEvent) -> None:
        """Center dialog on parent when shown.

        Args:
            event: Qt show event.
        """
        super().showEvent(event)
        self._center_on_parent()

    @staticmethod
    def show_error(
        title: str,
        description: str,
        suggested_fix: str = "",
        stack_trace: str = "",
        parent: QWidget | None = None,
    ) -> None:
        """Show the error dialog as modal.

        Args:
            title: Error title.
            description: User facing description.
            suggested_fix: Optional suggestion.
            stack_trace: Optional technical details.
            parent: Parent widget.
        """
        dialog = ErrorDialog(
            title=title,
            description=description,
            suggested_fix=suggested_fix,
            stack_trace=stack_trace,
            parent=parent,
        )
        dialog.exec()

    def _toggle_details(self) -> None:
        """Toggle technical details visibility."""
        if self._details_btn is None or self._details_widget is None:
            return

        self._details_visible = not self._details_visible
        self._details_widget.setVisible(self._details_visible)
        if self._details_visible:
            self._details_btn.setText("Hide Technical Details ^")
        else:
            self._details_btn.setText("Show Technical Details v")

    def _copy_error_report(self) -> None:
        """Copy formatted error report to clipboard."""
        report_parts = [
            f"Title: {self._title}",
            f"Description: {self._description}",
        ]
        if self._suggested_fix.strip():
            report_parts.append(f"Suggested Fix: {self._suggested_fix}")
        if self._stack_trace.strip():
            report_parts.append("Technical Details:")
            report_parts.append(self._stack_trace)

        report = "\n".join(report_parts)

        try:
            pyperclip.copy(report)
            self._copy_btn.setText("Copied! ")
            QTimer.singleShot(1500, lambda: self._copy_btn.setText("Copy Error Report"))
        except pyperclip.PyperclipException as exc:
            logger.error("Failed to copy error report: %s", exc)
            self._copy_btn.setText("Copy Failed")
            QTimer.singleShot(1500, lambda: self._copy_btn.setText("Copy Error Report"))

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

    def _draw_error_icon(self) -> QPixmap:
        """Draw the error icon.

        Returns:
            QPixmap: Error icon pixmap.
        """
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#E74C3C"))
        painter.drawEllipse(1, 1, 30, 30)

        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "x")
        painter.end()

        return pixmap
