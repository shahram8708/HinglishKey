"""Collapsible navigation sidebar for the main window."""

from __future__ import annotations

import logging
import math

from PyQt6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPointF,
    QParallelAnimationGroup,
    QPropertyAnimation,
    QSize,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger(__name__)


class Sidebar(QWidget):
    """Animated sidebar with logo, navigation buttons, and collapse control."""

    view_changed = pyqtSignal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize sidebar structure and animation behavior.

        Args:
            parent: Optional parent widget.
        """
        super().__init__(parent)
        self.setProperty("role", "sidebar")
        self.setAccessibleName("Main navigation sidebar")

        self._expanded: bool = True
        self._expanded_width: int = 220
        self._collapsed_width: int = 64
        self.setFixedWidth(self._expanded_width)

        self._min_width_animation: QPropertyAnimation = QPropertyAnimation(self, b"minimumWidth")
        self._max_width_animation: QPropertyAnimation = QPropertyAnimation(self, b"maximumWidth")

        for animation in (self._min_width_animation, self._max_width_animation):
            animation.setDuration(200)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._width_group: QParallelAnimationGroup = QParallelAnimationGroup(self)
        self._width_group.addAnimation(self._min_width_animation)
        self._width_group.addAnimation(self._max_width_animation)
        self._width_group.finished.connect(self._on_animation_finished)

        self._nav_titles: list[str] = [
            "Dashboard",
            "History",
            "Phrase Book",
            "Settings",
            "About",
        ]
        self._nav_buttons: list[QPushButton] = []

        self._layout: QVBoxLayout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        self._build_logo_section()
        self._build_navigation_items()
        self._build_footer()

        if self._nav_buttons:
            self._nav_buttons[0].setChecked(True)

        for idx in range(len(self._nav_buttons) - 1):
            self.setTabOrder(self._nav_buttons[idx], self._nav_buttons[idx + 1])
        if self._nav_buttons:
            self.setTabOrder(self._nav_buttons[-1], self._collapse_button)

    def _on_nav_clicked(self, index: int) -> None:
        """Emit view index when a navigation button is selected.

        Args:
            index: Target stacked view index.
        """
        self.view_changed.emit(index)

    def toggle_collapse(self) -> None:
        """Toggle expanded and collapsed states with width animation."""
        if self._width_group.state() == QAbstractAnimation.State.Running:
            self._width_group.stop()

        self._expanded = not self._expanded
        current_width: int = self.width()
        target_width: int = self._expanded_width if self._expanded else self._collapsed_width

        if self._expanded:
            self._logo_text_label.show()
            for idx, button in enumerate(self._nav_buttons):
                button.setText(self._nav_titles[idx])

        self._min_width_animation.setStartValue(current_width)
        self._min_width_animation.setEndValue(target_width)
        self._max_width_animation.setStartValue(current_width)
        self._max_width_animation.setEndValue(target_width)

        self._update_collapse_icon()
        self._width_group.start()

    def _on_animation_finished(self) -> None:
        """Finalize text visibility and labels after sidebar width animation."""
        if not self._expanded:
            self._logo_text_label.hide()
            for button in self._nav_buttons:
                button.setText("")
        else:
            self._logo_text_label.show()
            for idx, button in enumerate(self._nav_buttons):
                button.setText(self._nav_titles[idx])

    def set_active_view(self, index: int) -> None:
        """Externally set the selected navigation item.

        Args:
            index: View index corresponding to a nav button.
        """
        if 0 <= index < len(self._nav_buttons):
            self._nav_buttons[index].setChecked(True)

    def _on_nav_clicked_handler(self, index: int) -> None:
        """Forward lambda captured navigation index to click handler.

        Args:
            index: Navigation index.
        """
        self._on_nav_clicked(index)

    def _build_logo_section(self) -> None:
        """Build top logo row containing icon and application title."""
        logo_container = QWidget(self)
        logo_container.setFixedHeight(72)

        logo_layout = QHBoxLayout(logo_container)
        logo_layout.setContentsMargins(16, 0, 12, 0)
        logo_layout.setSpacing(10)

        logo_icon_label = QLabel(logo_container)
        logo_icon_label.setPixmap(self._draw_logo_icon())
        logo_icon_label.setFixedSize(32, 32)
        logo_icon_label.setAccessibleName("HinglishKey logo icon")

        self._logo_text_label: QLabel = QLabel("HinglishKey", logo_container)
        self._logo_text_label.setAccessibleName("HinglishKey logo text")
        self._logo_text_label.setStyleSheet("font-size: 15px; font-weight: 500;")

        logo_layout.addWidget(logo_icon_label)
        logo_layout.addWidget(self._logo_text_label, 1)

        self._layout.addWidget(logo_container)

    def _build_navigation_items(self) -> None:
        """Build all navigation buttons and connect view change handlers."""
        self._button_group: QButtonGroup = QButtonGroup(self)
        self._button_group.setExclusive(True)

        icon_map: list[str] = ["home", "history", "phrasebook", "settings", "about"]

        for idx, title in enumerate(self._nav_titles):
            button = QPushButton(title, self)
            button.setProperty("role", "nav-item")
            button.setCheckable(True)
            button.setFixedHeight(44)
            button.setIcon(QIcon(self._draw_icon(icon_map[idx], 20, "#8B9BB4")))
            button.setIconSize(QSize(20, 20))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(title)
            button.setAccessibleName(f"Navigate to {title}")
            button.clicked.connect(lambda checked=False, i=idx: self._on_nav_clicked_handler(i))

            self._button_group.addButton(button)
            self._layout.addWidget(button)
            self._nav_buttons.append(button)

        separator = QFrame(self)
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("background-color: #2A3A50; border: none; min-height: 1px;")
        self._layout.addWidget(separator)

    def _build_footer(self) -> None:
        """Build spacer and collapse button at the bottom of sidebar."""
        self._layout.addSpacerItem(
            QSpacerItem(
                1,
                1,
                QSizePolicy.Policy.Minimum,
                QSizePolicy.Policy.Expanding,
            )
        )

        self._collapse_button: QPushButton = QPushButton(self)
        self._collapse_button.setFixedHeight(44)
        self._collapse_button.setProperty("role", "icon-only")
        self._collapse_button.setToolTip("Collapse sidebar")
        self._collapse_button.setAccessibleName("Toggle sidebar collapse")
        self._collapse_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._collapse_button.clicked.connect(self.toggle_collapse)
        self._layout.addWidget(self._collapse_button)

        self._update_collapse_icon()

    def _update_collapse_icon(self) -> None:
        """Refresh collapse button icon orientation and tooltip."""
        pointing_left: bool = self._expanded
        self._collapse_button.setIcon(QIcon(self._draw_chevron_icon(pointing_left)))
        self._collapse_button.setIconSize(QSize(16, 16))
        tooltip = "Collapse sidebar" if self._expanded else "Expand sidebar"
        self._collapse_button.setToolTip(tooltip)

    def _draw_logo_icon(self) -> QPixmap:
        """Draw the HK logo icon used in sidebar header.

        Returns:
            QPixmap: 32x32 logo pixmap.
        """
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#4A9FFF"))
        painter.drawRoundedRect(0, 0, 32, 32, 8, 8)

        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", 12, QFont.Weight.DemiBold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "HK")
        painter.end()

        return pixmap

    def _draw_icon(self, name: str, size: int, color: str) -> QPixmap:
        """Draw a symbolic sidebar icon.

        Args:
            name: Icon identifier.
            size: Output icon size in pixels.
            color: Stroke and fill color.

        Returns:
            QPixmap: Rendered icon pixmap.
        """
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        icon_color = QColor(color)
        pen = QPen(icon_color)
        pen.setWidth(2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if name == "home":
            roof = QPolygonF([
                self._pt(10, 4),
                self._pt(3, 10),
                self._pt(17, 10),
            ])
            painter.drawPolyline(roof)
            painter.drawRect(5, 10, 10, 7)

        elif name == "history":
            painter.drawEllipse(3, 3, 14, 14)
            painter.drawLine(10, 10, 10, 6)
            painter.drawLine(10, 10, 13, 11)

        elif name == "phrasebook":
            painter.setBrush(icon_color)
            path = QPainterPath()
            path.moveTo(5, 3)
            path.lineTo(15, 3)
            path.lineTo(15, 17)
            path.lineTo(10, 13)
            path.lineTo(5, 17)
            path.closeSubpath()
            painter.drawPath(path)

        elif name == "settings":
            painter.setBrush(Qt.BrushStyle.NoBrush)
            center_x = 10
            center_y = 10
            outer_radius = 7
            inner_radius = 5
            tooth_radius = 8.5

            gear_points: list[tuple[float, float]] = []
            for i in range(16):
                angle = math.radians(i * 22.5)
                radius = tooth_radius if i % 2 == 0 else outer_radius
                x = center_x + radius * math.cos(angle)
                y = center_y + radius * math.sin(angle)
                gear_points.append((x, y))

            polygon = QPolygonF([self._pt(x, y) for x, y in gear_points])
            painter.drawPolygon(polygon)
            painter.drawEllipse(
                int(center_x - inner_radius),
                int(center_y - inner_radius),
                inner_radius * 2,
                inner_radius * 2,
            )

        elif name == "about":
            painter.drawEllipse(3, 3, 14, 14)
            painter.drawLine(10, 8, 10, 13)
            painter.drawPoint(10, 6)

        painter.end()
        return pixmap

    def _draw_chevron_icon(self, pointing_left: bool) -> QPixmap:
        """Draw collapse toggle chevron icon.

        Args:
            pointing_left: True for left chevron, False for right chevron.

        Returns:
            QPixmap: Rendered icon pixmap.
        """
        pixmap = QPixmap(16, 16)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(QColor("#8B9BB4"))
        pen.setWidth(2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)

        if pointing_left:
            painter.drawLine(10, 4, 6, 8)
            painter.drawLine(6, 8, 10, 12)
        else:
            painter.drawLine(6, 4, 10, 8)
            painter.drawLine(10, 8, 6, 12)

        painter.end()
        return pixmap

    @staticmethod
    def _pt(x: float, y: float) -> QPointF:
        """Create QPointF without repetitive imports in icon builders.

        Args:
            x: X coordinate.
            y: Y coordinate.

        Returns:
            QPointF: Point instance.
        """
        return QPointF(x, y)
