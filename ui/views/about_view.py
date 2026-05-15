"""About page view for application details and resources."""

from __future__ import annotations

import logging
import platform
import sqlite3
import sys

from PyQt6.QtCore import PYQT_VERSION_STR, QT_VERSION_STR, Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from utils.constants import APP_DATA_DIR, APP_NAME, APP_VERSION

logger = logging.getLogger(__name__)


class AboutView(QWidget):
    """Static about view showing metadata, links, and changelog."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize about view.

        Args:
            parent: Parent widget.
        """
        super().__init__(parent)
        self._init_ui()

    def refresh(self) -> None:
        """Refresh about view.

        This view is static, so refresh is a no operation.
        """

    def _init_ui(self) -> None:
        """Build the complete about view layout."""
        root = QVBoxLayout(self)
        root.setContentsMargins(40, 40, 40, 40)
        root.setSpacing(20)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)

        logo_section = QHBoxLayout()
        logo_section.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_section.setSpacing(16)

        logo_label = QLabel(self)
        logo_label.setFixedSize(64, 64)
        logo_label.setPixmap(self._draw_logo(64))

        name_layout = QVBoxLayout()
        name_layout.setSpacing(2)

        app_name = QLabel(APP_NAME, self)
        app_name.setStyleSheet("font-size: 24px; font-weight: 600;")

        version = QLabel(f"Version {APP_VERSION}", self)
        version.setStyleSheet("font-size: 14px; color: #8B9BB4;")

        subtitle = QLabel(
            "Hinglish to English translation assistant for Windows",
            self,
        )
        subtitle.setStyleSheet("font-size: 13px; color: #5A6A80;")

        name_layout.addWidget(app_name)
        name_layout.addWidget(version)
        name_layout.addWidget(subtitle)

        logo_section.addWidget(logo_label)
        logo_section.addLayout(name_layout)

        separator = QFrame(self)
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("background-color: #2A3A50; border: none; min-height: 1px;")

        description_card = QFrame(self)
        description_card.setProperty("role", "stat-card")
        description_layout = QVBoxLayout(description_card)
        description_layout.setContentsMargins(20, 20, 20, 20)

        description_text = QLabel(
            "HinglishKey is an open source Windows desktop application that helps "
            "Indian professionals, students, and remote workers translate Hinglish "
            "to professional English instantly, without leaving their current "
            "application.",
            description_card,
        )
        description_text.setWordWrap(True)
        description_text.setStyleSheet("font-size: 14px; line-height: 20px;")
        description_layout.addWidget(description_text)

        links_header = QLabel("Resources", self)
        links_header.setProperty("role", "section-header")

        links_layout = QVBoxLayout()
        links_layout.setSpacing(4)

        github_btn = self._create_link_button(
            "GitHub Repository ->",
            "https://github.com/",
        )
        issues_btn = self._create_link_button(
            "Report a Bug ->",
            "https://github.com/issues",
        )
        docs_btn = self._create_link_button(
            "Documentation ->",
            "https://github.com/",
        )

        links_layout.addWidget(github_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        links_layout.addWidget(issues_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        links_layout.addWidget(docs_btn, alignment=Qt.AlignmentFlag.AlignLeft)

        details_header = QLabel("Technical Details", self)
        details_header.setProperty("role", "section-header")

        details_card = QFrame(self)
        details_card.setProperty("role", "stat-card")
        details_layout = QGridLayout(details_card)
        details_layout.setContentsMargins(20, 16, 20, 16)
        details_layout.setHorizontalSpacing(20)
        details_layout.setVerticalSpacing(8)

        technical_rows = [
            ("Python version:", sys.version.split()[0]),
            ("PyQt6 version:", PYQT_VERSION_STR),
            ("Qt version:", QT_VERSION_STR),
            ("Database:", f"SQLite {sqlite3.sqlite_version}"),
            ("Platform:", f"{sys.platform} ({platform.release()})"),
            ("Data directory:", str(APP_DATA_DIR)),
        ]

        for row_index, (label_text, value_text) in enumerate(technical_rows):
            label = QLabel(label_text, details_card)
            label.setStyleSheet("font-size: 12px; color: #5A6A80;")

            value = QLabel(value_text, details_card)
            value.setStyleSheet("font-size: 12px; color: #8B9BB4;")
            if label_text == "Data directory:":
                value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                value.setStyleSheet(
                    "font-size: 12px; color: #8B9BB4;"
                    "font-family: Consolas, 'Courier New', monospace;"
                )

            details_layout.addWidget(label, row_index, 0)
            details_layout.addWidget(value, row_index, 1)

        changelog_header = QLabel("What's New in v1.0.0", self)
        changelog_header.setProperty("role", "section-header")

        changelog = QTextEdit(self)
        changelog.setReadOnly(True)
        changelog.setMinimumHeight(120)
        changelog.setStyleSheet(
            "border: none; border-radius: 10px; background: #253347; font-size: 13px;"
        )
        changelog.setPlainText(
            "Version 1.0.0\n\n"
            "Global hotkey translation\n"
            "Hinglish detection engine with confidence scoring\n"
            "Google Translate integration\n"
            "Translation history with search and starring\n"
            "Phrase book for reusable translations\n"
            "System tray operation for background use\n"
            "Dark and light themes\n"
            "Windows autostart support"
        )

        footer = QLabel(
            f"Copyright 2025 {APP_NAME}. Released under the MIT License.",
            self,
        )
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.setStyleSheet("font-size: 11px; color: #5A6A80;")

        root.addLayout(logo_section)
        root.addWidget(separator)
        root.addWidget(description_card)
        root.addWidget(links_header)
        root.addLayout(links_layout)
        root.addWidget(details_header)
        root.addWidget(details_card)
        root.addWidget(changelog_header)
        root.addWidget(changelog)
        root.addWidget(footer)

    def _create_link_button(self, text: str, url: str) -> QPushButton:
        """Create a link style button for external resources.

        Args:
            text: Button text.
            url: Destination URL.

        Returns:
            QPushButton: Configured button.
        """
        button = QPushButton(text, self)
        button.setStyleSheet(
            "QPushButton {"
            "border: none; background: transparent; color: #4A9FFF;"
            "padding: 0; text-align: left; font-size: 13px;"
            "}"
            "QPushButton:hover { color: #6AB4FF; text-decoration: underline; }"
        )
        button.clicked.connect(lambda checked=False, link=url: self._open_link(link))
        return button

    def _open_link(self, url: str) -> None:
        """Open an external URL.

        Args:
            url: URL string.
        """
        opened = QDesktopServices.openUrl(QUrl(url))
        if not opened:
            logger.warning("Failed to open URL from About view: %s", url)

    def _draw_logo(self, size: int) -> QPixmap:
        """Draw HK logo pixmap.

        Args:
            size: Logo size.

        Returns:
            QPixmap: Rendered logo.
        """
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#4A9FFF"))
        painter.drawRoundedRect(0, 0, size, size, 12, 12)

        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", max(18, size // 3), QFont.Weight.DemiBold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "HK")
        painter.end()

        return pixmap
