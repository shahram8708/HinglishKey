"""Compact translation entry row widget."""

from __future__ import annotations

import logging
import math

from PyQt6.QtCore import QEvent, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QEnterEvent,
    QIcon,
    QMouseEvent,
    QPaintEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSpacerItem, QWidget

from models.translation import Translation
from utils.text_utils import format_time_ago, truncate_text

logger = logging.getLogger(__name__)


class TranslationRow(QWidget):
    """Render one recent translation with actions for copy and star."""

    copy_requested = pyqtSignal(str)
    star_toggled = pyqtSignal(int, bool)
    row_clicked = pyqtSignal(int)

    def __init__(self, translation: Translation, parent: QWidget | None = None) -> None:
        """Initialize a translation row widget.

        Args:
            translation: Translation model for the row.
            parent: Optional parent widget.
        """
        super().__init__(parent)
        self._translation: Translation = translation
        self._is_hovered: bool = False

        self.setFixedHeight(56)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Translation history row")
        self.setToolTip("Click to open translation details")

        self._layout: QHBoxLayout = QHBoxLayout(self)
        self._layout.setContentsMargins(12, 8, 12, 8)
        self._layout.setSpacing(12)

        self._source_label: QLabel = QLabel(
            truncate_text(self._translation.hinglish_text, 35),
            self,
        )
        self._source_label.setProperty("role", "muted")
        self._source_label.setStyleSheet("font-size: 13px;")
        self._source_label.setAccessibleName("Hinglish text")

        self._arrow_label: QLabel = QLabel("\u2192", self)
        self._arrow_label.setProperty("role", "muted")
        self._arrow_label.setStyleSheet("font-size: 12px;")
        self._arrow_label.setAccessibleName("Direction")

        self._target_label: QLabel = QLabel(
            truncate_text(self._translation.english_text, 35),
            self,
        )
        self._target_label.setStyleSheet("font-size: 13px;")
        self._target_label.setAccessibleName("English text")

        self._layout.addWidget(self._source_label)
        self._layout.addWidget(self._arrow_label)
        self._layout.addWidget(self._target_label)

        spacer = QSpacerItem(
            1,
            1,
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        self._layout.addSpacerItem(spacer)

        self._time_label: QLabel = QLabel(self._time_ago_text(), self)
        self._time_label.setProperty("role", "muted")
        self._time_label.setStyleSheet("font-size: 11px;")
        self._time_label.setAccessibleName("Translation time")

        self._copy_button: QPushButton = QPushButton(self)
        self._copy_button.setProperty("role", "icon-only")
        self._copy_button.setIcon(QIcon(self._create_copy_icon(self._secondary_color())))
        self._copy_button.setToolTip("Copy translation to clipboard.")
        self._copy_button.setAccessibleName("Copy translation")
        self._copy_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._copy_button.clicked.connect(self._on_copy_clicked)

        self._star_button: QPushButton = QPushButton(self)
        self._star_button.setProperty("role", "icon-only")
        self._star_button.setToolTip("Star this translation.")
        self._star_button.setAccessibleName("Toggle translation star")
        self._star_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._star_button.clicked.connect(self._on_star_clicked)
        self._refresh_star_icon()

        self._layout.addWidget(self._time_label)
        self._layout.addWidget(self._copy_button)
        self._layout.addWidget(self._star_button)

        self.setTabOrder(self._copy_button, self._star_button)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint hover background and bottom divider line.

        Args:
            event: Paint event.
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self._is_hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._hover_color())
            painter.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 6, 6)

        pen = QPen(self._divider_color())
        pen.setWidth(1)
        painter.setPen(pen)
        painter.drawLine(8, self.height() - 1, self.width() - 8, self.height() - 1)

        super().paintEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Emit row click signal when left mouse button is pressed.

        Args:
            event: Mouse event.
        """
        if event.button() == Qt.MouseButton.LeftButton and self._translation.id is not None:
            self.row_clicked.emit(self._translation.id)
        super().mousePressEvent(event)

    def enterEvent(self, event: QEnterEvent) -> None:
        """Enable hover background when pointer enters the row.

        Args:
            event: Enter event object.
        """
        self._is_hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        """Disable hover background when pointer leaves the row.

        Args:
            event: Leave event object.
        """
        self._is_hovered = False
        self.update()
        super().leaveEvent(event)

    def _on_copy_clicked(self) -> None:
        """Emit copy request with translated English text."""
        self.copy_requested.emit(self._translation.english_text)

    def _on_star_clicked(self) -> None:
        """Toggle star state, refresh icon, and emit star toggle signal."""
        self._translation.is_starred = not self._translation.is_starred
        self._refresh_star_icon()

        if self._translation.id is None:
            logger.warning("Cannot emit star toggle for translation without id.")
            return

        self.star_toggled.emit(self._translation.id, self._translation.is_starred)

    def _refresh_star_icon(self) -> None:
        """Refresh star icon based on current starred state."""
        if self._translation.is_starred:
            star_color = QColor("#F39C12")
        else:
            star_color = self._muted_color()
        self._star_button.setIcon(
            QIcon(self._create_star_icon(star_color, filled=self._translation.is_starred))
        )

    def _create_copy_icon(self, color: QColor) -> QPixmap:
        """Create a clipboard icon pixmap.

        Args:
            color: Stroke color.

        Returns:
            QPixmap: Rendered icon.
        """
        pixmap = QPixmap(16, 16)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(color)
        pen.setWidth(1)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.drawRoundedRect(4, 3, 9, 11, 2, 2)
        painter.drawRoundedRect(6, 1, 5, 4, 1, 1)
        painter.drawLine(7, 6, 11, 6)
        painter.drawLine(7, 8, 11, 8)

        painter.end()
        return pixmap

    def _create_star_icon(self, color: QColor, filled: bool) -> QPixmap:
        """Create a star icon pixmap.

        Args:
            color: Border or fill color.
            filled: Whether to draw a filled star.

        Returns:
            QPixmap: Rendered icon.
        """
        pixmap = QPixmap(16, 16)
        pixmap.fill(Qt.GlobalColor.transparent)

        center_x: float = 8.0
        center_y: float = 8.0
        outer_radius: float = 6.0
        inner_radius: float = 2.6

        points: list[tuple[float, float]] = []
        for i in range(10):
            angle_deg: float = -90 + i * 36
            radius = outer_radius if i % 2 == 0 else inner_radius
            x = center_x + radius * math.cos(math.radians(angle_deg))
            y = center_y + radius * math.sin(math.radians(angle_deg))
            points.append((x, y))

        path = QPainterPath()
        path.moveTo(points[0][0], points[0][1])
        for point_x, point_y in points[1:]:
            path.lineTo(point_x, point_y)
        path.closeSubpath()

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(color)
        pen.setWidth(1)
        painter.setPen(pen)
        painter.setBrush(color if filled else Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        painter.end()
        return pixmap

    def _time_ago_text(self) -> str:
        """Build relative time label text.

        Returns:
            str: Relative time string.
        """
        return format_time_ago(self._translation.created_at)

    def _is_dark_theme(self) -> bool:
        """Return whether active palette resembles dark theme.

        Returns:
            bool: True when dark palette is active.
        """
        return self.palette().window().color().lightness() < 128

    def _secondary_color(self) -> QColor:
        """Return icon color matching the active theme.

        Returns:
            QColor: Secondary text style color.
        """
        return QColor("#8B9BB4") if self._is_dark_theme() else QColor("#4A5568")

    def _muted_color(self) -> QColor:
        """Return muted color used by low emphasis glyphs.

        Returns:
            QColor: Muted color for current theme.
        """
        return QColor("#5A6A80") if self._is_dark_theme() else QColor("#8896A8")

    def _hover_color(self) -> QColor:
        """Return hover background color for current theme.

        Returns:
            QColor: Hover background color.
        """
        return QColor("#2A3F5A") if self._is_dark_theme() else QColor("#DCE4F0")

    def _divider_color(self) -> QColor:
        """Return divider color for bottom border.

        Returns:
            QColor: Divider color.
        """
        return QColor("#2A3A50") if self._is_dark_theme() else QColor("#D0D8E4")
