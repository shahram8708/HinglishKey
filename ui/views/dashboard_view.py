"""Dashboard home view for live stats, mode control, and recent translations."""

from __future__ import annotations

import logging
from datetime import datetime

import pyperclip
from PyQt6.QtCore import Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.application import AppState
from controllers.history_controller import HistoryController
from controllers.settings_controller import SettingsController
from controllers.translation_controller import TranslationController
from models.translation import Translation
from ui.components.mode_toggle import ModeToggle
from ui.components.stat_card import StatCard
from ui.components.translation_row import TranslationRow

logger = logging.getLogger(__name__)


class _RecentEmptyState(QWidget):
    """Empty state widget for recent translations area."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize empty state widget.

        Args:
            parent: Parent widget.
        """
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon = QLabel(self)
        icon.setFixedSize(80, 56)
        icon.setPixmap(self._draw_speech_bubble())

        title = QLabel("No translations yet.", self)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 16px;")

        subtitle = QLabel(
            "Press your shortcut in any app to get started.",
            self,
        )
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        layout.addWidget(icon)
        layout.addWidget(title)
        layout.addWidget(subtitle)

    def _draw_speech_bubble(self) -> QPixmap:
        """Draw empty state speech bubble symbol.

        Returns:
            QPixmap: Rendered symbol.
        """
        pixmap = QPixmap(80, 56)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bubble_path = QPainterPath()
        bubble_path.addRoundedRect(6, 8, 58, 34, 10, 10)
        tail = QPainterPath()
        tail.moveTo(28, 42)
        tail.lineTo(22, 50)
        tail.lineTo(36, 44)
        tail.closeSubpath()
        bubble_path.addPath(tail)

        pen = QPen(QColor("#5A6A80"))
        pen.setWidth(2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(bubble_path)
        painter.end()

        return pixmap


class DashboardView(QWidget):
    """Dashboard view displaying summary metrics and quick translation actions."""

    view_all_requested = pyqtSignal()

    def __init__(
        self,
        translation_controller: TranslationController,
        history_controller: HistoryController,
        settings_controller: SettingsController,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize dashboard view.

        Args:
            translation_controller: Translation controller instance.
            history_controller: History controller instance.
            settings_controller: Settings controller instance.
            parent: Parent widget.
        """
        super().__init__(parent)
        self._translation_controller: TranslationController = translation_controller
        self._history_controller: HistoryController = history_controller
        self._settings_controller: SettingsController = settings_controller

        self._recent_translations: list[Translation] = []
        self._pending_test_text: str = ""

        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor("#1E2A3A"))
        self.setPalette(palette)
        self.setAutoFillBackground(True)

        self._init_ui()
        self._connect_signals()
        self._load_initial_data()

    def refresh(self) -> None:
        """Reload dashboard stats and recent translation list."""
        self._set_loading(True)
        try:
            stats = self._history_controller.get_stats()
            self._stat_today.update_value(int(stats.get("today", 0)))
            self._stat_week.update_value(int(stats.get("this_week", 0)))
            self._stat_alltime.update_value(int(stats.get("all_time", 0)))

            self._recent_translations = self._history_controller.get_recent(5)
            self._populate_recent_list()
        finally:
            self._set_loading(False)

    def _init_ui(self) -> None:
        """Build dashboard UI controls and sections."""
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._scroll_area = QScrollArea(self)
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._content = QWidget(self)
        self._content_layout = QVBoxLayout(self._content)
        self._content_layout.setContentsMargins(24, 24, 24, 24)
        self._content_layout.setSpacing(24)

        self._loading_label = QLabel("Loading...", self._content)
        self._loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._loading_label.setVisible(False)
        self._loading_label.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        self._content_layout.addWidget(self._loading_label)

        header_row = QHBoxLayout()
        title = QLabel("Dashboard", self._content)
        title.setStyleSheet("font-size: 20px; font-weight: 500;")

        today_label = QLabel(
            datetime.now().strftime("%A, %d %B %Y"),
            self._content,
        )
        today_label.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        header_row.addWidget(title)
        header_row.addStretch(1)
        header_row.addWidget(today_label)

        self._content_layout.addLayout(header_row)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(16)

        self._stat_today = StatCard("TODAY", "0", parent=self._content)
        self._stat_week = StatCard("THIS WEEK", "0", parent=self._content)
        self._stat_alltime = StatCard("ALL TIME", "0", parent=self._content)

        self._set_stat_icon(self._stat_today, self._draw_sun_icon())
        self._set_stat_icon(self._stat_week, self._draw_calendar_icon())
        self._set_stat_icon(self._stat_alltime, self._draw_chart_icon())

        for card in (self._stat_today, self._stat_week, self._stat_alltime):
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            stats_row.addWidget(card)

        self._content_layout.addLayout(stats_row)

        self._content_layout.addWidget(self._create_section_header("Translation Mode"))
        self._mode_toggle = ModeToggle(self._content)
        self._content_layout.addWidget(self._mode_toggle)

        self._mode_description_label = QLabel(
            "Translation only occurs when you press the shortcut key (Ctrl+Space).",
            self._content,
        )
        self._mode_description_label.setWordWrap(True)
        self._mode_description_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")
        self._content_layout.addWidget(self._mode_description_label)

        self._content_layout.addWidget(self._create_section_header("Test Your Shortcut"))

        self._test_card = QFrame(self._content)
        self._test_card.setProperty("role", "stat-card")
        self._test_card.setStyleSheet(
            "QFrame[role='stat-card'] {"
            "padding: 16px 20px; border-radius: 10px;"
            "background: #253347; border: 1px solid #2A3A50;"
            "}"
        )

        test_layout = QVBoxLayout(self._test_card)
        test_layout.setContentsMargins(16, 16, 16, 16)
        test_layout.setSpacing(12)

        test_prompt = QLabel("Type Hinglish here, then press your shortcut:", self._test_card)
        test_prompt.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._test_input = QTextEdit(self._test_card)
        self._test_input.setPlaceholderText("e.g. kal milte hain office mein...")
        self._test_input.setFixedHeight(80)
        self._test_input.setStyleSheet(
            "background: #1A2433; border: 1px solid #2E4060; border-radius: 8px;"
        )

        test_status_row = QHBoxLayout()
        self._test_status_label = QLabel("", self._test_card)
        self._test_status_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        clear_btn = QPushButton("Clear", self._test_card)
        clear_btn.setProperty("role", "icon-only")
        clear_btn.clicked.connect(self._clear_test_area)

        test_status_row.addWidget(self._test_status_label)
        test_status_row.addStretch(1)
        test_status_row.addWidget(clear_btn)

        self._test_result_frame = QFrame(self._test_card)
        self._test_result_frame.setVisible(False)
        self._test_result_frame.setStyleSheet(
            "background: #1A2433; border-radius: 8px; padding: 12px;"
        )

        result_layout = QVBoxLayout(self._test_result_frame)
        result_layout.setContentsMargins(12, 12, 12, 12)
        result_layout.setSpacing(6)

        original_label = QLabel("Original:", self._test_result_frame)
        original_label.setStyleSheet("font-size: 11px; color: #5A6A80;")

        self._test_original_label = QLabel("", self._test_result_frame)
        self._test_original_label.setWordWrap(True)
        self._test_original_label.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        translated_label = QLabel("Translated:", self._test_result_frame)
        translated_label.setStyleSheet("font-size: 11px; color: #5A6A80;")

        self._test_translated_label = QLabel("", self._test_result_frame)
        self._test_translated_label.setWordWrap(True)
        self._test_translated_label.setStyleSheet("font-size: 13px;")

        result_layout.addWidget(original_label)
        result_layout.addWidget(self._test_original_label)
        result_layout.addWidget(translated_label)
        result_layout.addWidget(self._test_translated_label)

        self._test_translate_btn = QPushButton("Translate Now", self._test_card)
        self._test_translate_btn.setProperty("role", "primary")
        self._test_translate_btn.clicked.connect(self._trigger_manual_translation)

        self._test_progress = QProgressBar(self._test_card)
        self._test_progress.setRange(0, 0)
        self._test_progress.setVisible(False)
        self._test_progress.setFixedHeight(6)

        test_layout.addWidget(test_prompt)
        test_layout.addWidget(self._test_input)
        test_layout.addLayout(test_status_row)
        test_layout.addWidget(self._test_result_frame)
        test_layout.addWidget(self._test_translate_btn, alignment=Qt.AlignmentFlag.AlignRight)
        test_layout.addWidget(self._test_progress)

        self._content_layout.addWidget(self._test_card)

        recent_header = QHBoxLayout()
        recent_title = QLabel("Recent Translations", self._content)
        recent_title.setProperty("role", "section-header")

        self._view_all_btn = QPushButton("View All ->", self._content)
        self._view_all_btn.setStyleSheet(
            "QPushButton {"
            "border: none; background: transparent; color: #4A9FFF; font-size: 12px;"
            "padding: 0;"
            "}"
            "QPushButton:hover { color: #6AB4FF; text-decoration: underline; }"
        )

        recent_header.addWidget(recent_title)
        recent_header.addStretch(1)
        recent_header.addWidget(self._view_all_btn)

        self._content_layout.addLayout(recent_header)
        self._content_layout.addWidget(self._create_separator())

        self._recent_stack = QFrame(self._content)
        self._recent_stack_layout = QVBoxLayout(self._recent_stack)
        self._recent_stack_layout.setContentsMargins(0, 0, 0, 0)
        self._recent_stack_layout.setSpacing(0)

        self._recent_list_container = QWidget(self._recent_stack)
        self._recent_list_layout = QVBoxLayout(self._recent_list_container)
        self._recent_list_layout.setContentsMargins(0, 0, 0, 0)
        self._recent_list_layout.setSpacing(0)

        self._recent_empty_widget = _RecentEmptyState(self._recent_stack)
        self._recent_empty_widget.setVisible(False)

        self._recent_stack_layout.addWidget(self._recent_list_container)
        self._recent_stack_layout.addWidget(self._recent_empty_widget)

        self._content_layout.addWidget(self._recent_stack)
        self._content_layout.addStretch(1)

        self._scroll_area.setWidget(self._content)
        root.addWidget(self._scroll_area)

    def _connect_signals(self) -> None:
        """Connect dashboard widget signals to handlers."""
        self._translation_controller.translation_complete.connect(self._on_translation_complete)
        self._translation_controller.translation_started.connect(self._on_translation_started)
        self._translation_controller.translation_failed.connect(self._on_translation_failed)
        self._mode_toggle.mode_changed.connect(self._on_mode_changed)
        self._history_controller.history_updated.connect(self.refresh)
        self._view_all_btn.clicked.connect(self._on_view_all_clicked)

    def _load_initial_data(self) -> None:
        """Load startup data for stats, recent rows, and current mode."""
        self.refresh()
        app_state = AppState.get_instance()
        self._mode_toggle.set_mode(app_state.current_mode)
        self._update_mode_description(app_state.current_mode)

    @pyqtSlot(str, str, float)
    def _on_translation_complete(self, hinglish: str, english: str, latency_ms: float) -> None:
        """Handle successful translation signal updates.

        Args:
            hinglish: Captured Hinglish input.
            english: Translated text.
            latency_ms: Translation latency in milliseconds.
        """
        typed = self._test_input.toPlainText().strip()
        if typed and typed.lower() == hinglish.strip().lower():
            self._test_original_label.setText(hinglish)
            self._test_translated_label.setText(english)
            self._test_result_frame.setVisible(True)
        elif self._pending_test_text:
            self._test_original_label.setText(self._pending_test_text)
            self._test_translated_label.setText(english)
            self._test_result_frame.setVisible(True)

        self._test_status_label.setText(f"Translated in {latency_ms:.0f}ms")
        self._test_status_label.setStyleSheet("font-size: 12px; color: #2ECC71;")
        self._test_progress.setVisible(False)
        self._test_translate_btn.setEnabled(True)
        self._test_translate_btn.setText("Translate Now")
        self._pending_test_text = ""
        self.refresh()

    @pyqtSlot()
    def _on_translation_started(self) -> None:
        """Update status while translation is in progress."""
        self._test_status_label.setText("Translating...")
        self._test_status_label.setStyleSheet("font-size: 12px; color: #4A9FFF;")
        self._test_progress.setVisible(True)
        self._test_translate_btn.setEnabled(False)
        self._test_translate_btn.setText("Translating...")

    @pyqtSlot(str)
    def _on_translation_failed(self, error: str) -> None:
        """Show translation failure feedback.

        Args:
            error: Error message.
        """
        self._test_status_label.setText(f"Failed: {error}")
        self._test_status_label.setStyleSheet("font-size: 12px; color: #E74C3C;")
        self._test_progress.setVisible(False)
        self._test_translate_btn.setEnabled(True)
        self._test_translate_btn.setText("Translate Now")

    @pyqtSlot(str)
    def _on_mode_changed(self, mode: str) -> None:
        """Persist mode changes and update helper description.

        Args:
            mode: New mode key.
        """
        app_state = AppState.get_instance()
        app_state.current_mode = mode

        try:
            self._settings_controller.save_single("translation_mode", mode)
        except Exception as exc:
            logger.error("Failed to save translation mode from dashboard: %s", exc)

        self._update_mode_description(mode)

    def _clear_test_area(self) -> None:
        """Clear test input and translation output area."""
        self._test_input.clear()
        self._test_result_frame.setVisible(False)
        self._test_status_label.clear()
        self._pending_test_text = ""

    def _trigger_manual_translation(self) -> None:
        """Trigger manual translation pipeline from dashboard test area."""
        text = self._test_input.toPlainText().strip()
        if not text:
            self._test_status_label.setText("Please enter Hinglish text to test.")
            self._test_status_label.setStyleSheet("font-size: 12px; color: #E74C3C;")
            return

        self._pending_test_text = text
        self._translation_controller.on_shortcut_pressed()

    def _on_view_all_clicked(self) -> None:
        """Open history view from dashboard recent section."""
        parent = self.parentWidget()
        if parent is not None and hasattr(parent, "switch_to_view"):
            try:
                parent.switch_to_view(1)
                return
            except RuntimeError as exc:
                logger.error("Unable to switch to history view from dashboard: %s", exc)

        self.view_all_requested.emit()

    def _populate_recent_list(self) -> None:
        """Populate recent translation rows or empty state."""
        self._clear_recent_rows()

        if not self._recent_translations:
            self._recent_list_container.setVisible(False)
            self._recent_empty_widget.setVisible(True)
            return

        self._recent_list_container.setVisible(True)
        self._recent_empty_widget.setVisible(False)

        for translation in self._recent_translations[:5]:
            row = TranslationRow(translation, self._recent_list_container)
            row.copy_requested.connect(self._copy_recent_text)
            row.star_toggled.connect(self._on_recent_star_toggled)
            row.row_clicked.connect(self._on_recent_row_clicked)
            self._recent_list_layout.addWidget(row)

        self._recent_list_layout.addStretch(1)

    def _clear_recent_rows(self) -> None:
        """Remove all widgets from recent translations layout."""
        while self._recent_list_layout.count() > 0:
            item = self._recent_list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    @pyqtSlot(str)
    def _copy_recent_text(self, english_text: str) -> None:
        """Copy translated text from recent row.

        Args:
            english_text: English output text.
        """
        try:
            pyperclip.copy(english_text)
        except pyperclip.PyperclipException as exc:
            logger.error("Failed to copy recent translation text: %s", exc)

    @pyqtSlot(int, bool)
    def _on_recent_star_toggled(self, translation_id: int, is_starred: bool) -> None:
        """Handle star state toggle from recent rows.

        Args:
            translation_id: Translation id.
            is_starred: New star state from row widget.
        """
        self._history_controller.toggle_star(translation_id, not is_starred)

    @pyqtSlot(int)
    def _on_recent_row_clicked(self, translation_id: int) -> None:
        """Open history view when clicking a recent translation row.

        Args:
            translation_id: Translation id.
        """
        _ = translation_id
        self._on_view_all_clicked()

    def _update_mode_description(self, mode: str) -> None:
        """Update mode description helper text.

        Args:
            mode: Mode key.
        """
        descriptions = {
            "manual": "Translation only occurs when you press the shortcut key.",
            "auto": (
                "Translation triggers automatically after sentence ending punctuation "
                "(. ! ? Enter)."
            ),
            "paused": "All translation is suspended. The keyboard hook is inactive.",
        }
        self._mode_description_label.setText(descriptions.get(mode, descriptions["manual"]))

    def _set_loading(self, is_loading: bool) -> None:
        """Show or hide dashboard loading indicator.

        Args:
            is_loading: Loading state.
        """
        self._loading_label.setVisible(is_loading)

    def _create_section_header(self, text: str) -> QWidget:
        """Create section header with divider line.

        Args:
            text: Header text.

        Returns:
            QWidget: Section header widget.
        """
        container = QWidget(self._content)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        label = QLabel(text, container)
        label.setProperty("role", "section-header")

        layout.addWidget(label)
        layout.addWidget(self._create_separator())
        return container

    def _create_separator(self) -> QFrame:
        """Create horizontal section separator.

        Returns:
            QFrame: Separator line.
        """
        line = QFrame(self)
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("background-color: #2A3A50; border: none; min-height: 1px;")
        return line

    def _set_stat_icon(self, card: StatCard, icon: QPixmap) -> None:
        """Apply custom icon pixmap to StatCard icon label when available.

        Args:
            card: StatCard instance.
            icon: Icon pixmap.
        """
        icon_label = getattr(card, "_icon_label", None)
        if isinstance(icon_label, QLabel):
            icon_label.setPixmap(icon)

    def _draw_sun_icon(self) -> QPixmap:
        """Draw sun icon for daily stats card.

        Returns:
            QPixmap: Sun icon.
        """
        pixmap = QPixmap(18, 18)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#4A9FFF"))
        pen.setWidth(2)
        painter.setPen(pen)

        painter.drawEllipse(5, 5, 8, 8)
        painter.drawLine(9, 0, 9, 3)
        painter.drawLine(9, 15, 9, 18)
        painter.drawLine(0, 9, 3, 9)
        painter.drawLine(15, 9, 18, 9)
        painter.end()

        return pixmap

    def _draw_calendar_icon(self) -> QPixmap:
        """Draw calendar icon for weekly stats card.

        Returns:
            QPixmap: Calendar icon.
        """
        pixmap = QPixmap(18, 18)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#4A9FFF"))
        pen.setWidth(2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.drawRoundedRect(2, 3, 14, 13, 3, 3)
        painter.drawLine(2, 7, 16, 7)
        painter.drawLine(6, 1, 6, 5)
        painter.drawLine(12, 1, 12, 5)
        painter.end()

        return pixmap

    def _draw_chart_icon(self) -> QPixmap:
        """Draw bar chart icon for all time stats card.

        Returns:
            QPixmap: Chart icon.
        """
        pixmap = QPixmap(18, 18)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#4A9FFF"))

        painter.drawRoundedRect(2, 10, 3, 6, 1, 1)
        painter.drawRoundedRect(7, 7, 3, 9, 1, 1)
        painter.drawRoundedRect(12, 4, 3, 12, 1, 1)
        painter.end()

        return pixmap
