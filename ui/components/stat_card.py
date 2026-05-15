"""Statistic card widget with animated numeric value updates."""

from __future__ import annotations

import logging
from pathlib import Path

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPaintEvent, QPen, QPixmap
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger(__name__)


class StatCard(QFrame):
    """Display one statistic value with title, icon, and accent style."""

    def __init__(
        self,
        title: str,
        value: str = "0",
        icon_name: str = "",
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the statistic card.

        Args:
            title: Card title label.
            value: Initial value displayed in the card.
            icon_name: Optional icon key or filename.
            parent: Optional parent widget.
        """
        super().__init__(parent)
        self.setProperty("role", "stat-card")
        self.setMinimumHeight(110)
        self.setAccessibleName(f"Stat card {title}")
        self.setToolTip(title)

        self._accent_color: QColor = QColor("#4A9FFF")
        self._icon_name: str = icon_name.strip()

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(15)
        shadow.setOffset(0, 2)
        shadow.setColor(QColor(0, 0, 0, 64))
        self.setGraphicsEffect(shadow)

        self._root_layout: QVBoxLayout = QVBoxLayout(self)
        self._root_layout.setContentsMargins(20, 16, 20, 16)
        self._root_layout.setSpacing(8)

        self._header_widget: QWidget = QWidget(self)
        self._header_layout: QHBoxLayout = QHBoxLayout(self._header_widget)
        self._header_layout.setContentsMargins(0, 0, 0, 0)
        self._header_layout.setSpacing(8)

        self._icon_label: QLabel = QLabel(self._header_widget)
        self._icon_label.setFixedSize(18, 18)
        self._icon_label.setAccessibleName(f"{title} icon")

        self._title_label: QLabel = QLabel(title.upper(), self._header_widget)
        self._title_label.setProperty("role", "stat-label")
        self._title_label.setAccessibleName(f"{title} label")

        if self._icon_name:
            self._icon_label.setPixmap(self._create_icon_pixmap(self._icon_name, 18))
        else:
            self._icon_label.hide()

        self._header_layout.addWidget(self._icon_label)
        self._header_layout.addWidget(self._title_label, 1)

        self._value_label: QLabel = QLabel(value, self)
        self._value_label.setProperty("role", "stat-value")
        self._value_label.setAccessibleName(f"{title} value")

        self._root_layout.addWidget(self._header_widget)
        self._root_layout.addWidget(self._value_label)
        self._root_layout.addStretch(1)

        self._target_value: int = 0
        self._current_display_value: int = 0
        self._animation_timer: QTimer = QTimer(self)
        self._animation_timer.setInterval(16)
        self._animation_timer.timeout.connect(self._animate_counter)

        self.update_value(value)

    def update_value(self, new_value: str | int) -> None:
        """Update the card value and animate count up when applicable.

        Args:
            new_value: New value as text or integer.
        """
        parsed_value: int = 0
        if isinstance(new_value, int):
            parsed_value = new_value
        else:
            try:
                parsed_value = int(str(new_value).replace(",", "").strip())
            except ValueError:
                parsed_value = 0

        self._target_value = parsed_value
        if self._target_value - self._current_display_value > 0:
            if not self._animation_timer.isActive():
                self._animation_timer.start()
            return

        self._current_display_value = parsed_value
        self._value_label.setText(str(new_value))

    def _animate_counter(self) -> None:
        """Advance the numeric display value toward the target value."""
        if self._current_display_value >= self._target_value:
            self._animation_timer.stop()
            self._current_display_value = self._target_value
            self._value_label.setText(str(self._target_value))
            return

        step: int = max(1, (self._target_value - self._current_display_value) // 8)
        self._current_display_value = min(
            self._target_value,
            self._current_display_value + step,
        )
        self._value_label.setText(str(self._current_display_value))

        if self._current_display_value >= self._target_value:
            self._animation_timer.stop()
            self._value_label.setText(str(self._target_value))

    def set_color_accent(self, color: str) -> None:
        """Set card accent color.

        Args:
            color: Hex color string used for accent visuals.
        """
        chosen_color: QColor = QColor(color)
        if not chosen_color.isValid():
            logger.warning("Invalid accent color for StatCard: %s", color)
            return

        self._accent_color = chosen_color
        if self._icon_name and not self._icon_label.isHidden():
            self._icon_label.setPixmap(self._create_icon_pixmap(self._icon_name, 18))
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Render card accent detail on the left edge.

        Args:
            event: Paint event.
        """
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._accent_color)
        painter.drawRoundedRect(0, 8, 3, max(0, self.height() - 16), 1.5, 1.5)

    def _create_icon_pixmap(self, icon_name: str, size: int) -> QPixmap:
        """Build icon pixmap from asset file or painter fallback.

        Args:
            icon_name: Icon key or filename.
            size: Output icon size in pixels.

        Returns:
            QPixmap: Rendered icon pixmap.
        """
        icon_candidates: list[Path] = []
        clean_name: str = icon_name.strip()
        if clean_name:
            root_dir: Path = Path(__file__).resolve().parents[2]
            icon_dir: Path = root_dir / "assets" / "icons"
            if "." in clean_name:
                icon_candidates.append(icon_dir / clean_name)
            else:
                icon_candidates.append(icon_dir / f"{clean_name}.png")
                icon_candidates.append(icon_dir / f"{clean_name}.svg")

        for candidate in icon_candidates:
            if candidate.exists():
                loaded = QPixmap(str(candidate))
                if not loaded.isNull():
                    return loaded.scaled(
                        size,
                        size,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )

        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(self._accent_color)
        pen.setWidth(2)
        painter.setPen(pen)

        center = pixmap.rect().center()
        radius = max(4, (size // 2) - 3)
        painter.drawEllipse(center, radius, radius)

        painter.setPen(QPen(self._accent_color))
        font = QFont("Segoe UI", max(8, size // 2 - 1), QFont.Weight.DemiBold)
        painter.setFont(font)
        symbol: str = (clean_name[:1] if clean_name else "S").upper()
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, symbol)

        painter.end()
        return pixmap
