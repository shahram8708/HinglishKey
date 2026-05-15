"""History browser view for searching, filtering, and managing translation records."""

from __future__ import annotations

import logging
import math

import pyperclip
from PyQt6.QtCore import QDate, QModelIndex, QTimer, Qt, pyqtSlot
from PyQt6.QtGui import QIcon, QColor, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from controllers.history_controller import HistoryController
from models.translation import Translation
from ui.dialogs.confirm_dialog import ConfirmDialog
from utils.constants import MAX_HISTORY_PAGE_SIZE
from utils.text_utils import format_time_ago, truncate_text

logger = logging.getLogger(__name__)


class _HistoryEmptyState(QWidget):
    """Centered empty state for history results."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize history empty state widget.

        Args:
            parent: Parent widget.
        """
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon = QLabel(self)
        icon.setFixedSize(86, 56)
        icon.setPixmap(self._draw_history_icon())

        title = QLabel("No translations found", self)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 16px;")

        subtitle = QLabel(
            "Try adjusting search keywords or filters.",
            self,
        )
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        layout.addWidget(icon)
        layout.addWidget(title)
        layout.addWidget(subtitle)

    def _draw_history_icon(self) -> QPixmap:
        """Draw speech bubble icon for history empty state.

        Returns:
            QPixmap: Rendered icon.
        """
        pixmap = QPixmap(86, 56)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bubble_path = QPainterPath()
        bubble_path.addRoundedRect(8, 8, 60, 34, 10, 10)
        tail = QPainterPath()
        tail.moveTo(28, 42)
        tail.lineTo(23, 50)
        tail.lineTo(37, 44)
        tail.closeSubpath()
        bubble_path.addPath(tail)

        pen = QPen(QColor("#5A6A80"))
        pen.setWidth(2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(bubble_path)

        painter.drawLine(18, 20, 58, 20)
        painter.drawLine(18, 27, 44, 27)
        painter.end()

        return pixmap


class HistoryView(QWidget):
    """Translation history view with filters, pagination, and detail panel."""

    def __init__(
        self,
        history_controller: HistoryController,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize history view.

        Args:
            history_controller: History controller instance.
            parent: Parent widget.
        """
        super().__init__(parent)
        self._history_controller: HistoryController = history_controller
        self._current_page: int = 1
        self._total_pages: int = 1
        self._total_results: int = 0
        self._current_results: list[Translation] = []
        self._selected_translation: Translation | None = None

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(300)
        self._search_timer.timeout.connect(self._execute_search)

        self._init_ui()
        self._connect_signals()
        self._load_page()

    def refresh(self) -> None:
        """Reload filters and current page data."""
        selected_id = self._selected_translation.id if self._selected_translation else None
        self._populate_app_filter()
        self._load_page(self._current_page)
        self._reselect_translation_by_id(selected_id)

    def _init_ui(self) -> None:
        """Build full history view layout and controls."""
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header_container = QWidget(self)
        header_layout = QHBoxLayout(header_container)
        header_layout.setContentsMargins(24, 16, 24, 8)
        header_layout.setSpacing(8)

        title = QLabel("Translation History", header_container)
        title.setStyleSheet("font-size: 20px; font-weight: 500;")

        self._clear_all_btn = QPushButton("Clear All", header_container)
        self._clear_all_btn.setProperty("role", "destructive")
        self._clear_all_btn.setToolTip("Delete all translation history.")

        header_layout.addWidget(title)
        header_layout.addStretch(1)
        header_layout.addWidget(self._clear_all_btn)

        filter_frame = QFrame(self)
        filter_frame.setStyleSheet(
            "background: #253347; border-bottom: 1px solid #2A3A50;"
        )

        filter_layout = QHBoxLayout(filter_frame)
        filter_layout.setContentsMargins(24, 12, 24, 12)
        filter_layout.setSpacing(8)

        self._search_input = QLineEdit(filter_frame)
        self._search_input.setPlaceholderText("Search Hinglish or English...")
        self._search_input.setMinimumWidth(200)

        self._app_filter = QComboBox(filter_frame)
        self._app_filter.setMinimumWidth(140)
        self._app_filter.addItem("All Applications")

        from_label = QLabel("From:", filter_frame)
        from_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._date_from = QDateEdit(filter_frame)
        self._date_from.setCalendarPopup(True)
        self._date_from.setMinimumWidth(110)
        self._date_from.setDate(QDate.currentDate().addDays(-30))

        to_label = QLabel("To:", filter_frame)
        to_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._date_to = QDateEdit(filter_frame)
        self._date_to.setCalendarPopup(True)
        self._date_to.setMinimumWidth(110)
        self._date_to.setDate(QDate.currentDate())

        self._apply_filter_btn = QPushButton("Apply", filter_frame)
        self._apply_filter_btn.setProperty("role", "primary")
        self._apply_filter_btn.setFixedWidth(70)

        self._reset_filter_btn = QPushButton("Reset", filter_frame)
        self._reset_filter_btn.setFixedWidth(70)

        filter_layout.addWidget(self._search_input)
        filter_layout.addWidget(self._app_filter)
        filter_layout.addWidget(from_label)
        filter_layout.addWidget(self._date_from)
        filter_layout.addWidget(to_label)
        filter_layout.addWidget(self._date_to)
        filter_layout.addWidget(self._apply_filter_btn)
        filter_layout.addWidget(self._reset_filter_btn)

        self._splitter = QSplitter(Qt.Orientation.Horizontal, self)

        left_panel = QWidget(self._splitter)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        self._table_stack = QStackedWidget(left_panel)

        self._table = QTableWidget(left_panel)
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(
            ["#", "Original (Hinglish)", "Translated (English)", "Application", "Time", "Actions"]
        )

        self._table.setColumnWidth(0, 40)
        self._table.setColumnWidth(1, 220)
        self._table.setColumnWidth(2, 220)
        self._table.setColumnWidth(3, 120)
        self._table.setColumnWidth(4, 100)
        self._table.setColumnWidth(5, 80)

        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setStretchLastSection(False)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._table.verticalHeader().setDefaultSectionSize(44)
        self._table.setMouseTracking(True)
        self._table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

        self._empty_state = _HistoryEmptyState(left_panel)

        loading_widget = QWidget(left_panel)
        loading_layout = QVBoxLayout(loading_widget)
        loading_layout.setContentsMargins(20, 20, 20, 20)
        loading_layout.setSpacing(12)
        loading_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        loading_label = QLabel("Loading...", loading_widget)
        loading_label.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        loading_bar = QProgressBar(loading_widget)
        loading_bar.setRange(0, 0)
        loading_bar.setFixedWidth(180)

        loading_layout.addWidget(loading_label)
        loading_layout.addWidget(loading_bar)

        self._table_stack.addWidget(self._table)
        self._table_stack.addWidget(self._empty_state)
        self._table_stack.addWidget(loading_widget)

        left_layout.addWidget(self._table_stack)

        self._detail_panel = QWidget(self._splitter)
        self._detail_panel.setMinimumWidth(280)
        self._detail_panel.setMaximumWidth(380)

        detail_root = QVBoxLayout(self._detail_panel)
        detail_root.setContentsMargins(16, 20, 16, 20)
        detail_root.setSpacing(12)

        self._detail_stack = QStackedWidget(self._detail_panel)

        detail_placeholder = QLabel("Select a translation to view details", self._detail_panel)
        detail_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        detail_placeholder.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        detail_content = QWidget(self._detail_panel)
        content_layout = QVBoxLayout(detail_content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)

        self._detail_hinglish_label = QLabel("ORIGINAL", detail_content)
        self._detail_hinglish_label.setStyleSheet("font-size: 11px; color: #5A6A80;")

        self._detail_hinglish_text = QTextEdit(detail_content)
        self._detail_hinglish_text.setReadOnly(True)
        self._detail_hinglish_text.setMinimumHeight(80)
        self._detail_hinglish_text.setStyleSheet(
            "background: #1A2433; border-radius: 6px; border: none;"
        )

        self._detail_english_label = QLabel("TRANSLATION", detail_content)
        self._detail_english_label.setStyleSheet("font-size: 11px; color: #5A6A80;")

        self._detail_english_text = QTextEdit(detail_content)
        self._detail_english_text.setReadOnly(True)
        self._detail_english_text.setMinimumHeight(80)
        self._detail_english_text.setStyleSheet(
            "background: #1A2433; border-radius: 6px; border: none;"
        )

        self._copy_english_btn = QPushButton("Copy English", detail_content)
        self._copy_english_btn.setProperty("role", "primary")

        self._star_btn = QPushButton("☆ Star", detail_content)

        detail_separator = QFrame(detail_content)
        detail_separator.setFrameShape(QFrame.Shape.HLine)
        detail_separator.setStyleSheet("background-color: #2A3A50; border: none; min-height: 1px;")

        self._detail_app_label = QLabel("", detail_content)
        self._detail_app_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._detail_time_label = QLabel("", detail_content)
        self._detail_time_label.setStyleSheet("font-size: 12px; color: #5A6A80;")

        self._detail_confidence_label = QLabel("", detail_content)
        self._detail_confidence_label.setStyleSheet("font-size: 12px; color: #5A6A80;")

        self._detail_engine_label = QLabel("", detail_content)
        self._detail_engine_label.setStyleSheet("font-size: 12px; color: #5A6A80;")

        self._delete_selected_btn = QPushButton("Delete This Entry", detail_content)
        self._delete_selected_btn.setProperty("role", "destructive")

        content_layout.addWidget(self._detail_hinglish_label)
        content_layout.addWidget(self._detail_hinglish_text)
        content_layout.addWidget(self._detail_english_label)
        content_layout.addWidget(self._detail_english_text)
        content_layout.addWidget(self._copy_english_btn)
        content_layout.addWidget(self._star_btn)
        content_layout.addWidget(detail_separator)
        content_layout.addWidget(self._detail_app_label)
        content_layout.addWidget(self._detail_time_label)
        content_layout.addWidget(self._detail_confidence_label)
        content_layout.addWidget(self._detail_engine_label)
        content_layout.addWidget(self._delete_selected_btn)
        content_layout.addStretch(1)

        self._detail_stack.addWidget(detail_placeholder)
        self._detail_stack.addWidget(detail_content)

        detail_root.addWidget(self._detail_stack)

        self._splitter.addWidget(left_panel)
        self._splitter.addWidget(self._detail_panel)
        self._splitter.setStretchFactor(0, 2)
        self._splitter.setStretchFactor(1, 1)

        pagination_widget = QWidget(self)
        pagination_layout = QHBoxLayout(pagination_widget)
        pagination_layout.setContentsMargins(24, 12, 24, 12)
        pagination_layout.setSpacing(8)

        self._prev_btn = QPushButton("<- Previous", pagination_widget)
        self._prev_btn.setEnabled(False)

        self._page_label = QLabel("Page 1 of 1", pagination_widget)
        self._page_label.setMinimumWidth(100)
        self._page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._page_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._next_btn = QPushButton("Next ->", pagination_widget)
        self._next_btn.setEnabled(False)

        page_size_label = QLabel("Results per page:", pagination_widget)
        page_size_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._page_size_combo = QComboBox(pagination_widget)
        self._page_size_combo.addItems(["25", "50", "100"])
        self._page_size_combo.setCurrentText(str(MAX_HISTORY_PAGE_SIZE))

        self._results_count_label = QLabel("0 results", pagination_widget)
        self._results_count_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        pagination_layout.addWidget(self._prev_btn)
        pagination_layout.addWidget(self._page_label)
        pagination_layout.addWidget(self._next_btn)
        pagination_layout.addStretch(1)
        pagination_layout.addWidget(page_size_label)
        pagination_layout.addWidget(self._page_size_combo)
        pagination_layout.addWidget(self._results_count_label)

        root.addWidget(header_container)
        root.addWidget(filter_frame)
        root.addWidget(self._splitter, 1)
        root.addWidget(pagination_widget)

    def _connect_signals(self) -> None:
        """Connect controls to handlers and controller signals."""
        self._search_input.textChanged.connect(lambda _: self._search_timer.start(300))
        self._apply_filter_btn.clicked.connect(self._execute_search)
        self._reset_filter_btn.clicked.connect(self._reset_filters)
        self._prev_btn.clicked.connect(lambda: self._go_to_page(self._current_page - 1))
        self._next_btn.clicked.connect(lambda: self._go_to_page(self._current_page + 1))
        self._clear_all_btn.clicked.connect(self._confirm_clear_all)
        self._page_size_combo.currentTextChanged.connect(self._on_page_size_changed)
        self._history_controller.history_updated.connect(self.refresh)
        self._star_btn.clicked.connect(self._toggle_star_selected)
        self._copy_english_btn.clicked.connect(self._copy_selected_english)
        self._delete_selected_btn.clicked.connect(self._delete_selected)

        self._table.currentCellChanged.connect(self._on_current_cell_changed)
        self._table.doubleClicked.connect(self._on_row_double_clicked)

        self._populate_app_filter()

    def _load_page(self, page: int = 1) -> None:
        """Load one page of history results based on active filters.

        Args:
            page: Target page number.
        """
        page_size = self._current_page_size()

        query = self._search_input.text().strip()
        source_app = self._app_filter.currentText().strip()
        if source_app == "All Applications":
            source_app = ""

        date_from = self._date_from.date().toString("yyyy-MM-dd")
        date_to = self._date_to.date().toString("yyyy-MM-dd")

        self._table_stack.setCurrentIndex(2)
        QApplication.processEvents()

        try:
            try:
                results, total_count = self._history_controller.search(
                    query=query,
                    source_app=source_app,
                    date_from=date_from,
                    date_to=date_to,
                    page=page,
                    page_size=page_size,
                )
            except TypeError:
                results, total_count = self._history_controller.search(
                    query=query,
                    source_app=source_app,
                    date_from=date_from,
                    date_to=date_to,
                    page=page,
                )

            self._current_results = results
            self._total_results = total_count
            self._current_page = max(1, page)

            if total_count <= 0:
                self._total_pages = 1
            else:
                self._total_pages = max(1, math.ceil(total_count / page_size))

            if self._current_page > self._total_pages:
                self._current_page = self._total_pages

            self._populate_table()
            self._update_pagination_controls()
            self._results_count_label.setText(f"{self._total_results} results")
        except Exception as exc:
            logger.error("Failed to load history page: %s", exc)
            self._current_results = []
            self._total_results = 0
            self._total_pages = 1
            self._populate_table()
            self._update_pagination_controls()
            self._results_count_label.setText("0 results")

    def _populate_table(self) -> None:
        """Populate table rows with current result set."""
        self._table.setRowCount(0)

        if not self._current_results:
            self._table_stack.setCurrentIndex(1)
            self._clear_detail_panel()
            return

        self._table_stack.setCurrentIndex(0)

        page_size = self._current_page_size()
        row_start = (self._current_page - 1) * page_size

        for row_index, translation in enumerate(self._current_results):
            self._table.insertRow(row_index)

            display_index = row_start + row_index + 1
            index_item = QTableWidgetItem(str(display_index))
            index_item.setData(Qt.ItemDataRole.UserRole, translation.id)
            index_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            hinglish_item = QTableWidgetItem(truncate_text(translation.hinglish_text, 40))
            hinglish_item.setToolTip(translation.hinglish_text)

            english_item = QTableWidgetItem(truncate_text(translation.english_text, 40))
            english_item.setToolTip(translation.english_text)

            source_app = translation.source_app if translation.source_app else "Unknown"
            app_item = QTableWidgetItem(source_app)

            time_item = QTableWidgetItem(format_time_ago(translation.created_at))
            time_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self._table.setItem(row_index, 0, index_item)
            self._table.setItem(row_index, 1, hinglish_item)
            self._table.setItem(row_index, 2, english_item)
            self._table.setItem(row_index, 3, app_item)
            self._table.setItem(row_index, 4, time_item)

            action_widget = QWidget(self._table)
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(4, 0, 4, 0)
            action_layout.setSpacing(4)
            action_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

            copy_btn = QPushButton(action_widget)
            copy_btn.setProperty("role", "icon-only")
            copy_btn.setToolTip("Copy English")
            copy_btn.setIcon(QIcon(self._draw_copy_icon()))
            copy_btn.clicked.connect(
                lambda checked=False, text=translation.english_text: self._copy_row_english(text)
            )

            star_btn = QPushButton(action_widget)
            star_btn.setProperty("role", "icon-only")
            star_btn.setToolTip("Star or Unstar")
            star_btn.setIcon(QIcon(self._draw_star_icon(translation.is_starred)))
            star_btn.clicked.connect(
                lambda checked=False, t=translation: self._toggle_star_for_row(t)
            )

            action_layout.addWidget(copy_btn)
            action_layout.addWidget(star_btn)
            self._table.setCellWidget(row_index, 5, action_widget)

    def _on_row_selected(self, row: int) -> None:
        """Handle table row selection and update detail panel.

        Args:
            row: Selected row index.
        """
        if row < 0 or row >= len(self._current_results):
            self._clear_detail_panel()
            return

        translation = self._current_results[row]
        self._show_detail(translation)

    def _show_detail(self, translation: Translation) -> None:
        """Populate detail panel with translation data.

        Args:
            translation: Selected translation.
        """
        self._selected_translation = translation
        self._detail_stack.setCurrentIndex(1)

        self._detail_hinglish_text.setPlainText(translation.hinglish_text)
        self._detail_english_text.setPlainText(translation.english_text)

        if translation.is_starred:
            self._star_btn.setText("★ Unstar")
        else:
            self._star_btn.setText("☆ Star")

        source = translation.source_app or "Unknown"
        self._detail_app_label.setText(f"Application: {source}")
        self._detail_time_label.setText(
            f"Created: {translation.created_at.strftime('%Y-%m-%d %H:%M:%S')}"
        )
        self._detail_confidence_label.setText(
            f"Confidence: {translation.confidence_score:.2f}"
        )
        self._detail_engine_label.setText(f"Engine: {translation.engine_used}")

    def _toggle_star_selected(self) -> None:
        """Toggle star state for selected translation entry."""
        if self._selected_translation is None or self._selected_translation.id is None:
            return

        selected_id = self._selected_translation.id
        self._history_controller.toggle_star(
            self._selected_translation.id,
            self._selected_translation.is_starred,
        )
        self._load_page(self._current_page)
        self._reselect_translation_by_id(selected_id)

    def _delete_selected(self) -> None:
        """Delete selected translation entry after confirmation."""
        if self._selected_translation is None or self._selected_translation.id is None:
            return

        accepted = ConfirmDialog.ask_destructive(
            title="Delete Entry",
            message="Delete this translation from history? This cannot be undone.",
            confirm_text="Delete",
            parent=self,
        )
        if not accepted:
            return

        self._history_controller.delete_entry(self._selected_translation.id)
        self._clear_detail_panel()
        self._load_page(self._current_page)

    def _confirm_clear_all(self) -> None:
        """Confirm and clear all history entries."""
        accepted = ConfirmDialog.ask_destructive(
            title="Clear All History",
            message="Delete ALL translation history? This action cannot be undone.",
            confirm_text="Delete All",
            parent=self,
        )
        if not accepted:
            return

        self._history_controller.delete_all(confirm=True)
        self._current_page = 1
        self.refresh()

    def _execute_search(self) -> None:
        """Execute filters and reset pagination to first page."""
        self._load_page(1)

    def _reset_filters(self) -> None:
        """Reset all filters to default values and rerun search."""
        self._search_input.clear()
        self._app_filter.setCurrentIndex(0)
        self._date_from.setDate(QDate.currentDate().addDays(-30))
        self._date_to.setDate(QDate.currentDate())
        self._execute_search()

    def _go_to_page(self, page: int) -> None:
        """Navigate to a specific page when within valid bounds.

        Args:
            page: Target page number.
        """
        if page < 1 or page > self._total_pages:
            return
        self._load_page(page)

    def _on_page_size_changed(self) -> None:
        """Handle per page result count changes."""
        self._load_page(1)

    def _populate_app_filter(self) -> None:
        """Populate application filter with distinct source app names."""
        selected = self._app_filter.currentText()
        apps = self._history_controller.get_distinct_source_apps()

        self._app_filter.blockSignals(True)
        self._app_filter.clear()
        self._app_filter.addItem("All Applications")
        for app_name in apps:
            self._app_filter.addItem(app_name)

        index = self._app_filter.findText(selected)
        if index >= 0:
            self._app_filter.setCurrentIndex(index)
        else:
            self._app_filter.setCurrentIndex(0)
        self._app_filter.blockSignals(False)

    def _update_pagination_controls(self) -> None:
        """Refresh pagination button enabled state and labels."""
        self._page_label.setText(f"Page {self._current_page} of {self._total_pages}")
        self._prev_btn.setEnabled(self._current_page > 1)
        self._next_btn.setEnabled(self._current_page < self._total_pages)

    def _clear_detail_panel(self) -> None:
        """Reset detail panel when nothing is selected."""
        self._selected_translation = None
        self._detail_hinglish_text.clear()
        self._detail_english_text.clear()
        self._detail_app_label.clear()
        self._detail_time_label.clear()
        self._detail_confidence_label.clear()
        self._detail_engine_label.clear()
        self._star_btn.setText("☆ Star")
        self._detail_stack.setCurrentIndex(0)

    def _copy_selected_english(self) -> None:
        """Copy selected translation english text to clipboard."""
        if self._selected_translation is None:
            return
        self._copy_row_english(self._selected_translation.english_text)

    def _copy_row_english(self, english_text: str) -> None:
        """Copy one row's english text to clipboard.

        Args:
            english_text: Text to copy.
        """
        try:
            pyperclip.copy(english_text)
        except pyperclip.PyperclipException as exc:
            logger.error("Failed to copy history translation text: %s", exc)

    def _toggle_star_for_row(self, translation: Translation) -> None:
        """Toggle star state from table action button.

        Args:
            translation: Translation row model.
        """
        if translation.id is None:
            return

        selected_id = self._selected_translation.id if self._selected_translation else None
        self._history_controller.toggle_star(translation.id, translation.is_starred)
        self._load_page(self._current_page)
        self._reselect_translation_by_id(selected_id or translation.id)

    def _reselect_translation_by_id(self, translation_id: int | None) -> None:
        """Reselect row by translation id after data refresh.

        Args:
            translation_id: Translation id to reselect.
        """
        if translation_id is None:
            self._clear_detail_panel()
            return

        for row_index, item in enumerate(self._current_results):
            if item.id == translation_id:
                self._table.selectRow(row_index)
                self._show_detail(item)
                return

        self._clear_detail_panel()

    def _current_page_size(self) -> int:
        """Return selected page size value.

        Returns:
            int: Page size.
        """
        try:
            return max(1, int(self._page_size_combo.currentText()))
        except ValueError:
            return MAX_HISTORY_PAGE_SIZE

    def _draw_copy_icon(self) -> QPixmap:
        """Draw copy icon for action buttons.

        Returns:
            QPixmap: Icon pixmap.
        """
        pixmap = QPixmap(14, 14)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#8B9BB4"))
        pen.setWidth(1)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(4, 3, 8, 9, 2, 2)
        painter.drawRoundedRect(6, 1, 4, 4, 1, 1)
        painter.end()

        return pixmap

    def _draw_star_icon(self, is_starred: bool) -> QPixmap:
        """Draw star icon for action buttons.

        Args:
            is_starred: Star state.

        Returns:
            QPixmap: Icon pixmap.
        """
        color = QColor("#F39C12") if is_starred else QColor("#8B9BB4")

        pixmap = QPixmap(14, 14)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(color)
        pen.setWidth(1)
        painter.setPen(pen)
        painter.setBrush(color if is_starred else Qt.BrushStyle.NoBrush)

        path = QPainterPath()
        path.moveTo(7, 1)
        path.lineTo(8.8, 5)
        path.lineTo(13, 5.2)
        path.lineTo(9.7, 7.9)
        path.lineTo(10.8, 12)
        path.lineTo(7, 9.6)
        path.lineTo(3.2, 12)
        path.lineTo(4.3, 7.9)
        path.lineTo(1, 5.2)
        path.lineTo(5.2, 5)
        path.closeSubpath()

        painter.drawPath(path)
        painter.end()

        return pixmap

    @pyqtSlot(int, int, int, int)
    def _on_current_cell_changed(
        self,
        current_row: int,
        current_column: int,
        previous_row: int,
        previous_column: int,
    ) -> None:
        """Forward current row changes to detail selection handler.

        Args:
            current_row: Current row index.
            current_column: Current column index.
            previous_row: Previous row index.
            previous_column: Previous column index.
        """
        _ = current_column
        _ = previous_row
        _ = previous_column
        self._on_row_selected(current_row)

    @pyqtSlot(QModelIndex)
    def _on_row_double_clicked(self, index: QModelIndex) -> None:
        """Ensure detail panel displays selected row on double click.

        Args:
            index: Double clicked model index.
        """
        _ = index
        row = self._table.currentRow()
        self._on_row_selected(row)
