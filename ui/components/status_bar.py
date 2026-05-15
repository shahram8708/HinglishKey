"""Application status bar widget with live runtime indicators."""

from __future__ import annotations

import logging
from datetime import datetime

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QStatusBar, QWidget

from utils.text_utils import format_time_ago

logger = logging.getLogger(__name__)


class AppStatusBar(QStatusBar):
    """Persistent status bar showing connectivity, mode, and translation stats."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize status bar widgets and periodic refresh behavior.

        Args:
            parent: Optional parent widget.
        """
        super().__init__(parent)
        self.setFixedHeight(32)
        self.setSizeGripEnabled(False)
        self.setProperty("role", "status-bar")
        self.setAccessibleName("Application status bar")

        self._last_translation_dt: datetime | None = None
        self._is_online: bool = True

        self._online_widget: QWidget = QWidget(self)
        online_layout = QHBoxLayout(self._online_widget)
        online_layout.setContentsMargins(0, 0, 0, 0)
        online_layout.setSpacing(6)

        self._online_dot_label: QLabel = QLabel(self._online_widget)
        self._online_dot_label.setFixedSize(10, 10)
        self._online_dot_label.setAccessibleName("Connectivity status dot")

        self._online_text_label: QLabel = QLabel("Online", self._online_widget)
        self._online_text_label.setAccessibleName("Connectivity status")

        online_layout.addWidget(self._online_dot_label)
        online_layout.addWidget(self._online_text_label)

        self._separator_1: QLabel = QLabel("|", self)
        self._mode_label: QLabel = QLabel("Manual Mode", self)
        self._separator_2: QLabel = QLabel("|", self)
        self._last_translation_label: QLabel = QLabel("No translations yet.", self)
        self._separator_3: QLabel = QLabel("|", self)
        self._today_count_label: QLabel = QLabel("Today: 0 translations", self)

        self._mode_label.setAccessibleName("Translation mode status")
        self._last_translation_label.setAccessibleName("Last translation status")
        self._today_count_label.setAccessibleName("Today translation count")

        for label in (
            self._online_text_label,
            self._separator_1,
            self._mode_label,
            self._separator_2,
            self._last_translation_label,
            self._separator_3,
            self._today_count_label,
        ):
            label.setProperty("role", "muted")
            label.setStyleSheet("font-size: 12px;")
            label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        self.addWidget(self._online_widget)
        self.addPermanentWidget(self._separator_1)
        self.addPermanentWidget(self._mode_label)
        self.addPermanentWidget(self._separator_2)
        self.addPermanentWidget(self._last_translation_label)
        self.addPermanentWidget(self._separator_3)
        self.addPermanentWidget(self._today_count_label)

        self._refresh_timer: QTimer = QTimer(self)
        self._refresh_timer.setInterval(60000)
        self._refresh_timer.timeout.connect(self._refresh_last_translation_text)
        self._refresh_timer.start()

        self.update_online_status(True)
        self.update_mode("manual")

    def update_online_status(self, is_online: bool) -> None:
        """Update connectivity indicator and text.

        Args:
            is_online: True for online state, False for offline.
        """
        self._is_online = is_online
        color = QColor("#2ECC71") if is_online else QColor("#E74C3C")
        text = "Online" if is_online else "Offline"

        self._online_dot_label.setPixmap(self._build_status_dot(color))
        self._online_text_label.setText(text)

    def update_mode(self, mode: str) -> None:
        """Update display text and color for current translation mode.

        Args:
            mode: Mode key.
        """
        normalized_mode: str = mode.strip().lower()
        mapping: dict[str, str] = {
            "manual": "Manual Mode",
            "auto": "Auto Mode",
            "paused": "Paused",
        }
        mode_text: str = mapping.get(normalized_mode, "Manual Mode")
        self._mode_label.setText(mode_text)

        if normalized_mode == "paused":
            self._mode_label.setStyleSheet("font-size: 12px; color: #F39C12;")
        else:
            self._mode_label.setStyleSheet(
                f"font-size: 12px; color: {self._secondary_color().name()};"
            )

    def update_last_translation(self, dt: datetime | None) -> None:
        """Update last translation timestamp label.

        Args:
            dt: Datetime of latest translation, or None when unavailable.
        """
        self._last_translation_dt = dt
        if dt is None:
            self._last_translation_label.setText("No translations yet.")
            return

        self._last_translation_label.setText(
            f"Last translation: {format_time_ago(self._last_translation_dt)}"
        )

    def update_today_count(self, count: int) -> None:
        """Update daily translation count text.

        Args:
            count: Number of translations completed today.
        """
        suffix: str = "translation" if count == 1 else "translations"
        self._today_count_label.setText(f"Today: {count} {suffix}")

    def set_processing(self, is_processing: bool) -> None:
        """Set transient processing message while translation is running.

        Args:
            is_processing: Processing flag.
        """
        if is_processing:
            self.showMessage("Translating...", 1500)
        else:
            self.clearMessage()

    def _refresh_last_translation_text(self) -> None:
        """Refresh relative time display every minute."""
        if self._last_translation_dt is None:
            self._last_translation_label.setText("No translations yet.")
            return
        self._last_translation_label.setText(
            f"Last translation: {format_time_ago(self._last_translation_dt)}"
        )

    def _build_status_dot(self, color: QColor) -> QPixmap:
        """Create a filled circular connectivity dot pixmap.

        Args:
            color: Dot color.

        Returns:
            QPixmap: Rendered 10x10 indicator pixmap.
        """
        pixmap = QPixmap(10, 10)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(1, 1, 8, 8)
        painter.end()

        return pixmap

    def _secondary_color(self) -> QColor:
        """Return secondary text color matching the active theme.

        Returns:
            QColor: Theme aware secondary color.
        """
        is_dark = self.palette().window().color().lightness() < 128
        return QColor("#8B9BB4") if is_dark else QColor("#4A5568")
