"""Phrase book view for custom and imported reusable phrase pairs."""

from __future__ import annotations

import logging
from typing import Callable

import pyperclip
from PyQt6.QtCore import QPropertyAnimation, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from controllers.history_controller import HistoryController
from controllers.phrasebook_controller import PhrasebookController
from models.phrase import Phrase
from ui.dialogs.confirm_dialog import ConfirmDialog

logger = logging.getLogger(__name__)


class _PhrasebookEmptyState(QWidget):
    """Empty state for phrase book list."""

    def __init__(
        self,
        import_callback: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        """Initialize empty state widget.

        Args:
            import_callback: Callback for import button.
            parent: Parent widget.
        """
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon = QLabel(self)
        icon.setFixedSize(84, 64)
        icon.setPixmap(self._draw_icon())

        title = QLabel("No phrases yet.", self)
        title.setStyleSheet("font-size: 16px;")

        subtitle = QLabel(
            "Star translations in History or add custom phrases.",
            self,
        )
        subtitle.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        import_btn = QPushButton("Import Starred", self)
        import_btn.setProperty("role", "primary")
        import_btn.clicked.connect(import_callback)

        layout.addWidget(icon)
        layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(import_btn, alignment=Qt.AlignmentFlag.AlignCenter)

    def _draw_icon(self) -> QPixmap:
        """Draw bookmark star icon.

        Returns:
            QPixmap: Icon pixmap.
        """
        pixmap = QPixmap(84, 64)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(QColor("#5A6A80"))
        pen.setWidth(2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        bookmark = QPainterPath()
        bookmark.moveTo(22, 8)
        bookmark.lineTo(62, 8)
        bookmark.lineTo(62, 52)
        bookmark.lineTo(42, 40)
        bookmark.lineTo(22, 52)
        bookmark.closeSubpath()
        painter.drawPath(bookmark)

        star = QPainterPath()
        star.moveTo(42, 18)
        star.lineTo(45.5, 26)
        star.lineTo(54, 26.6)
        star.lineTo(47, 31.8)
        star.lineTo(49.4, 40)
        star.lineTo(42, 35.2)
        star.lineTo(34.6, 40)
        star.lineTo(37, 31.8)
        star.lineTo(30, 26.6)
        star.lineTo(38.5, 26)
        star.closeSubpath()
        painter.drawPath(star)

        painter.end()
        return pixmap


class PhrasebookView(QWidget):
    """Phrase book view for searchable custom phrase pairs."""

    def __init__(
        self,
        phrasebook_controller: PhrasebookController,
        history_controller: HistoryController,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize phrase book view.

        Args:
            phrasebook_controller: Phrasebook controller.
            history_controller: History controller.
            parent: Parent widget.
        """
        super().__init__(parent)
        self._phrasebook_controller: PhrasebookController = phrasebook_controller
        self._history_controller: HistoryController = history_controller

        self._current_phrases: list[Phrase] = []
        self._toast_animation: QPropertyAnimation | None = None

        self._init_ui()
        self._connect_signals()
        self._load_data()

    def refresh(self) -> None:
        """Refresh categories and list with current filters."""
        search_text = self._search_input.text().strip()
        selected_category = self._category_filter.currentText()

        self._populate_categories()

        category_index = self._category_filter.findText(selected_category)
        if category_index >= 0:
            self._category_filter.setCurrentIndex(category_index)

        self._search_input.setText(search_text)
        self._execute_search()

    def _init_ui(self) -> None:
        """Build phrase book layout and controls."""
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        header = QHBoxLayout()
        title = QLabel("Phrase Book", self)
        title.setStyleSheet("font-size: 20px; font-weight: 500;")

        self._import_btn = QPushButton("Import Starred", self)
        self._import_btn.setProperty("role", "secondary")
        self._import_btn.setToolTip("Import all starred translations into the phrase book.")

        self._add_btn = QPushButton("+ Add Phrase", self)
        self._add_btn.setProperty("role", "primary")

        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self._import_btn)
        header.addWidget(self._add_btn)

        search_row = QHBoxLayout()
        self._search_input = QLineEdit(self)
        self._search_input.setPlaceholderText("Search phrases...")

        self._category_filter = QComboBox(self)
        self._category_filter.addItem("All Categories")

        self._search_btn = QPushButton("Search", self)

        search_row.addWidget(self._search_input)
        search_row.addWidget(self._category_filter)
        search_row.addWidget(self._search_btn)

        count_row = QHBoxLayout()
        count_row.addStretch(1)

        self._count_label = QLabel("0 phrases", self)
        self._count_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")
        count_row.addWidget(self._count_label)

        toast_row = QHBoxLayout()
        toast_row.addStretch(1)

        self._toast_label = QLabel("", self)
        self._toast_label.setVisible(False)
        self._toast_label.setStyleSheet(
            "background: #253347; border: 1px solid #2A3A50; border-radius: 6px;"
            "padding: 6px 10px; color: #2ECC71;"
        )
        self._toast_effect = QGraphicsOpacityEffect(self._toast_label)
        self._toast_label.setGraphicsEffect(self._toast_effect)
        toast_row.addWidget(self._toast_label)

        self._stack = QStackedWidget(self)

        self._phrase_list = QListWidget(self)
        self._phrase_list.setSpacing(4)
        self._phrase_list.setAlternatingRowColors(True)
        self._phrase_list.setMouseTracking(True)
        self._phrase_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._phrase_list.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

        self._empty_state = _PhrasebookEmptyState(self._import_starred, self)

        loading_widget = QWidget(self)
        loading_layout = QVBoxLayout(loading_widget)
        loading_layout.setContentsMargins(24, 24, 24, 24)
        loading_layout.setSpacing(8)
        loading_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        loading_label = QLabel("Loading...", loading_widget)
        loading_label.setStyleSheet("font-size: 13px; color: #8B9BB4;")
        loading_layout.addWidget(loading_label)

        self._stack.addWidget(self._phrase_list)
        self._stack.addWidget(self._empty_state)
        self._stack.addWidget(loading_widget)

        root.addLayout(header)
        root.addLayout(search_row)
        root.addLayout(count_row)
        root.addLayout(toast_row)
        root.addWidget(self._stack, 1)

    def _connect_signals(self) -> None:
        """Connect controls and controller update signals."""
        self._add_btn.clicked.connect(self._show_add_dialog)
        self._import_btn.clicked.connect(self._import_starred)
        self._search_btn.clicked.connect(self._execute_search)
        self._search_input.returnPressed.connect(self._execute_search)
        self._phrasebook_controller.phrasebook_updated.connect(self.refresh)

    def _show_add_dialog(self) -> None:
        """Show dialog to add a custom phrase."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Custom Phrase")
        dialog.setModal(True)
        dialog.setMinimumSize(420, 240)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        hinglish_label = QLabel("Hinglish phrase:", dialog)
        input_hinglish = QLineEdit(dialog)

        english_label = QLabel("English phrase:", dialog)
        input_english = QLineEdit(dialog)

        category_label = QLabel("Category:", dialog)
        category_combo = QComboBox(dialog)
        category_combo.addItems(self._phrasebook_controller.get_categories())
        category_combo.addItem("Add new...")

        custom_category_input = QLineEdit(dialog)
        custom_category_input.setPlaceholderText("New category")
        custom_category_input.setVisible(False)

        error_label = QLabel("", dialog)
        error_label.setVisible(False)
        error_label.setStyleSheet("font-size: 11px; color: #E74C3C;")

        button_row = QHBoxLayout()
        add_btn = QPushButton("Add Phrase", dialog)
        add_btn.setProperty("role", "primary")
        cancel_btn = QPushButton("Cancel", dialog)
        cancel_btn.clicked.connect(dialog.reject)

        button_row.addStretch(1)
        button_row.addWidget(cancel_btn)
        button_row.addWidget(add_btn)

        layout.addWidget(hinglish_label)
        layout.addWidget(input_hinglish)
        layout.addWidget(english_label)
        layout.addWidget(input_english)
        layout.addWidget(category_label)
        layout.addWidget(category_combo)
        layout.addWidget(custom_category_input)
        layout.addWidget(error_label)
        layout.addLayout(button_row)

        def _on_category_changed(text: str) -> None:
            custom_category_input.setVisible(text == "Add new...")

        def _on_add_clicked() -> None:
            hinglish_text = input_hinglish.text().strip()
            english_text = input_english.text().strip()

            category_text = category_combo.currentText().strip()
            if category_text == "Add new...":
                category_text = custom_category_input.text().strip()

            if not hinglish_text or not english_text:
                error_label.setText("Both fields are required.")
                error_label.setVisible(True)
                return

            if not category_text:
                category_text = "general"

            try:
                self._phrasebook_controller.add(hinglish_text, english_text, category_text)
                dialog.accept()
            except ValueError as exc:
                error_label.setText(str(exc))
                error_label.setVisible(True)

        category_combo.currentTextChanged.connect(_on_category_changed)
        add_btn.clicked.connect(_on_add_clicked)

        dialog.exec()

    def _import_starred(self) -> None:
        """Import starred history entries into phrase book after confirmation."""
        accepted, _ = ConfirmDialog.ask(
            title="Import Starred",
            message=(
                "Import all starred translations into the phrase book? "
                "Duplicates will be skipped."
            ),
            confirm_text="Import",
            cancel_text="Cancel",
            destructive=False,
            parent=self,
        )
        if not accepted:
            return

        count = self._phrasebook_controller.import_from_starred(self._history_controller)
        self._show_toast(f"Imported {count} starred phrase(s).")

    def _execute_search(self) -> None:
        """Run phrase search with selected filters and populate list."""
        search_text = self._search_input.text().strip()
        category = self._category_filter.currentText().strip()
        if category == "All Categories":
            category = ""

        self._stack.setCurrentIndex(2)

        phrases = self._phrasebook_controller.get_all(category=category, search=search_text)
        self._current_phrases = phrases

        self._phrase_list.clear()

        for phrase in phrases:
            self._add_phrase_item(phrase)

        if phrases:
            self._stack.setCurrentIndex(0)
        else:
            self._stack.setCurrentIndex(1)

        count_text = "phrase" if len(phrases) == 1 else "phrases"
        self._count_label.setText(f"{len(phrases)} {count_text}")

    def _load_data(self) -> None:
        """Load categories and initial phrase list."""
        self._populate_categories()
        self._execute_search()

    def _on_copy_phrase(self, english: str, button: QPushButton) -> None:
        """Copy phrase and show brief visual feedback on copy button.

        Args:
            english: English phrase text.
            button: Copy button to update tooltip.
        """
        try:
            pyperclip.copy(english)
            button.setToolTip("Copied!")
            QTimer.singleShot(1500, lambda: button.setToolTip("Copy English phrase."))
        except pyperclip.PyperclipException as exc:
            logger.error("Failed to copy phrase text: %s", exc)

    def _on_delete_phrase(self, phrase_id: int) -> None:
        """Delete phrase after user confirmation.

        Args:
            phrase_id: Phrase id.
        """
        accepted, _ = ConfirmDialog.ask(
            title="Delete Phrase",
            message="Delete this phrase from the phrase book?",
            confirm_text="Delete",
            cancel_text="Cancel",
            destructive=True,
            parent=self,
        )
        if not accepted:
            return

        self._phrasebook_controller.delete(phrase_id)

    def _populate_categories(self) -> None:
        """Populate category filter combo with available categories."""
        selected = self._category_filter.currentText()
        categories = self._phrasebook_controller.get_categories()

        self._category_filter.blockSignals(True)
        self._category_filter.clear()
        self._category_filter.addItem("All Categories")
        for category in categories:
            self._category_filter.addItem(category)

        idx = self._category_filter.findText(selected)
        if idx >= 0:
            self._category_filter.setCurrentIndex(idx)
        else:
            self._category_filter.setCurrentIndex(0)
        self._category_filter.blockSignals(False)

    def _add_phrase_item(self, phrase: Phrase) -> None:
        """Add one phrase card item to list widget.

        Args:
            phrase: Phrase data model.
        """
        item = QListWidgetItem(self._phrase_list)
        item.setSizeHint(self._item_size_hint())

        card = QFrame(self._phrase_list)
        card.setStyleSheet(
            "background: #253347; border-radius: 8px; border: 1px solid #2A3A50;"
        )

        row = QHBoxLayout(card)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(10)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)

        hinglish = QLabel(phrase.hinglish_phrase, card)
        hinglish.setStyleSheet("font-size: 13px; font-weight: 500;")

        english = QLabel(phrase.english_phrase, card)
        english.setWordWrap(True)
        english.setStyleSheet("font-size: 12px; color: #8B9BB4; font-style: italic;")

        text_col.addWidget(hinglish)
        text_col.addWidget(english)

        badge = QLabel(phrase.category, card)
        badge.setStyleSheet(
            "background: #1E3A6E; color: #4A9FFF; padding: 2px 8px;"
            "border-radius: 10px; font-size: 11px;"
        )

        copy_btn = QPushButton(card)
        copy_btn.setProperty("role", "icon-only")
        copy_btn.setToolTip("Copy English phrase.")
        copy_btn.setIcon(QIcon(self._draw_copy_icon()))

        delete_btn = QPushButton(card)
        delete_btn.setProperty("role", "icon-only")
        delete_btn.setToolTip("Delete this phrase.")
        delete_btn.setIcon(QIcon(self._draw_delete_icon()))

        copy_btn.clicked.connect(
            lambda checked=False, text=phrase.english_phrase, btn=copy_btn: self._on_copy_phrase(
                text,
                btn,
            )
        )
        delete_btn.clicked.connect(
            lambda checked=False, phrase_id=phrase.id: self._on_delete_phrase(phrase_id or 0)
        )

        row.addLayout(text_col, 1)
        row.addWidget(badge)
        row.addWidget(copy_btn)
        row.addWidget(delete_btn)

        self._phrase_list.addItem(item)
        self._phrase_list.setItemWidget(item, card)

    def _show_toast(self, message: str) -> None:
        """Show temporary notification label with fade out.

        Args:
            message: Notification text.
        """
        self._toast_label.setText(message)
        self._toast_effect.setOpacity(1.0)
        self._toast_label.setVisible(True)

        if self._toast_animation is not None:
            self._toast_animation.stop()

        QTimer.singleShot(3000, self._fade_toast)

    def _fade_toast(self) -> None:
        """Fade out toast message label."""
        self._toast_animation = QPropertyAnimation(self._toast_effect, b"opacity", self)
        self._toast_animation.setDuration(350)
        self._toast_animation.setStartValue(1.0)
        self._toast_animation.setEndValue(0.0)
        self._toast_animation.finished.connect(lambda: self._toast_label.setVisible(False))
        self._toast_animation.start()

    def _item_size_hint(self) -> QSize:
        """Return fixed list item height hint.

        Returns:
            QSize: Item size hint.
        """
        return QSize(10, 74)

    def _draw_copy_icon(self) -> QPixmap:
        """Draw copy icon pixmap.

        Returns:
            QPixmap: Copy icon.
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

    def _draw_delete_icon(self) -> QPixmap:
        """Draw delete icon pixmap.

        Returns:
            QPixmap: Delete icon.
        """
        pixmap = QPixmap(14, 14)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#E74C3C"))
        pen.setWidth(1)
        painter.setPen(pen)
        painter.drawLine(3, 4, 11, 4)
        painter.drawRect(4, 4, 6, 8)
        painter.drawLine(5, 6, 5, 10)
        painter.drawLine(7, 6, 7, 10)
        painter.drawLine(9, 6, 9, 10)
        painter.end()

        return pixmap
