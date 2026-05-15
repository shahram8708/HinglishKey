"""First launch onboarding dialog for HinglishKey."""

from __future__ import annotations

import logging

from PyQt6.QtCore import Qt, QTimer, pyqtSlot
from PyQt6.QtGui import QColor, QFont, QPainter, QPixmap, QShowEvent
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from controllers.settings_controller import SettingsController
from controllers.translation_controller import TranslationController
from utils.constants import APP_NAME

logger = logging.getLogger(__name__)


class OnboardingDialog(QDialog):
    """Three step onboarding flow for first launch experience."""

    def __init__(
        self,
        translation_controller: TranslationController,
        settings_controller: SettingsController,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize onboarding dialog.

        Args:
            translation_controller: Translation controller.
            settings_controller: Settings controller.
            parent: Parent widget.
        """
        super().__init__(parent)
        self.setWindowTitle(f"Welcome to {APP_NAME}")
        self.setModal(True)
        self.setFixedSize(560, 480)

        self._translation_controller: TranslationController = translation_controller
        self._settings_controller: SettingsController = settings_controller
        self._current_step: int = 0

        self._init_ui()

    def _init_ui(self) -> None:
        """Build onboarding dialog layout and step content."""
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QWidget(self)
        header.setFixedHeight(120)
        header.setStyleSheet("background: #1E3A6E;")

        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(0, 8, 0, 8)
        header_layout.setSpacing(6)
        header_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        logo = QLabel(header)
        logo.setFixedSize(48, 48)
        logo.setPixmap(self._draw_logo(48))

        title = QLabel(f"Welcome to {APP_NAME}!", header)
        title.setStyleSheet("font-size: 20px; font-weight: 600; color: #FFFFFF;")

        subtitle = QLabel("Your Hinglish to English translation assistant", header)
        subtitle.setStyleSheet("font-size: 13px; color: #8BB4FF;")

        header_layout.addWidget(logo)
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)

        dots_widget = QWidget(self)
        dots_layout = QHBoxLayout(dots_widget)
        dots_layout.setContentsMargins(0, 12, 0, 12)
        dots_layout.setSpacing(8)
        dots_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._step_dots: list[QLabel] = []
        for _ in range(3):
            dot = QLabel(dots_widget)
            dot.setFixedSize(10, 10)
            self._step_dots.append(dot)
            dots_layout.addWidget(dot)

        self._content_stack = QStackedWidget(self)
        self._content_stack.addWidget(self._build_step_shortcut())
        self._content_stack.addWidget(self._build_step_everywhere())
        self._content_stack.addWidget(self._build_step_finish())

        bottom = QFrame(self)
        bottom.setStyleSheet("border-top: 1px solid #2A3A50;")

        bottom_layout = QHBoxLayout(bottom)
        bottom_layout.setContentsMargins(24, 12, 24, 12)
        bottom_layout.setSpacing(12)

        self._back_btn = QPushButton("<- Back", bottom)
        self._back_btn.clicked.connect(self._on_back_clicked)

        self._skip_btn = QPushButton("Skip", bottom)
        self._skip_btn.setProperty("role", "secondary")
        self._skip_btn.clicked.connect(self._finish)

        self._next_btn = QPushButton("Next ->", bottom)
        self._next_btn.setProperty("role", "primary")
        self._next_btn.clicked.connect(self._on_next_clicked)

        bottom_layout.addWidget(self._back_btn)
        bottom_layout.addStretch(1)
        bottom_layout.addWidget(self._skip_btn)
        bottom_layout.addWidget(self._next_btn)

        root.addWidget(header)
        root.addWidget(dots_widget)
        root.addWidget(self._content_stack, 1)
        root.addWidget(bottom)

        self._translation_controller.translation_complete.connect(
            self._on_test_translation_complete
        )
        self._translation_controller.translation_failed.connect(self._on_test_translation_failed)

        self._go_to_step(0)

    def _go_to_step(self, step: int) -> None:
        """Switch onboarding step and update controls.

        Args:
            step: Target step index.
        """
        if step not in (0, 1, 2):
            return

        self._current_step = step
        self._content_stack.setCurrentIndex(step)
        self._update_step_dots(step)

        self._back_btn.setVisible(step > 0)
        self._skip_btn.setVisible(step < 2)

        if step == 2:
            self._next_btn.setText("Get Started")
        else:
            self._next_btn.setText("Next ->")

    def _on_next_clicked(self) -> None:
        """Handle next button behavior based on current step."""
        if self._current_step < 2:
            self._go_to_step(self._current_step + 1)
            return
        self._finish()

    def _on_back_clicked(self) -> None:
        """Move back one step when available."""
        if self._current_step > 0:
            self._go_to_step(self._current_step - 1)

    def _finish(self) -> None:
        """Persist onboarding completion and close dialog."""
        try:
            self._settings_controller.save_single("onboarding_complete", "1")
        except Exception as exc:
            logger.error("Failed to save onboarding completion flag: %s", exc)
        self.accept()

    @pyqtSlot(str, str, float)
    def _on_test_translation_complete(
        self,
        hinglish: str,
        english: str,
        latency_ms: float,
    ) -> None:
        """Display onboarding translation result and advance flow.

        Args:
            hinglish: Source text.
            english: Translated text.
            latency_ms: Translation latency.
        """
        _ = hinglish

        if self._current_step != 0:
            return

        self._test_result_onboarding.setText(f"-> {english}")
        self._test_result_onboarding.setVisible(True)
        self._test_status_onboarding.setText(f"Translated in {latency_ms:.0f}ms ok")
        self._test_status_onboarding.setStyleSheet("font-size: 12px; color: #2ECC71;")

        QTimer.singleShot(1000, self._advance_from_step_zero_if_needed)

    @pyqtSlot(str)
    def _on_test_translation_failed(self, error: str) -> None:
        """Show onboarding translation error message.

        Args:
            error: Error message.
        """
        if self._current_step != 0:
            return

        self._test_status_onboarding.setText(f"Translation failed: {error}")
        self._test_status_onboarding.setStyleSheet("font-size: 12px; color: #E74C3C;")

    def showEvent(self, event: QShowEvent) -> None:
        """Center dialog when shown.

        Args:
            event: Show event.
        """
        super().showEvent(event)
        self._center_on_parent()

    def _build_step_shortcut(self) -> QWidget:
        """Create step 1 content widget.

        Returns:
            QWidget: Step widget.
        """
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 20, 32, 20)
        layout.setSpacing(20)

        heading = QLabel("Step 1 of 3  Try Your Shortcut", page)
        heading.setStyleSheet("font-size: 15px; font-weight: 500;")

        description = QLabel(
            "Type any Hinglish phrase in the box below and press Ctrl+Space to see it "
            "translate instantly.",
            page,
        )
        description.setWordWrap(True)
        description.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        self._test_input_onboarding = QTextEdit(page)
        self._test_input_onboarding.setPlaceholderText("e.g. kal milte hain office mein...")
        self._test_input_onboarding.setFixedHeight(72)

        self._test_result_onboarding = QLabel("", page)
        self._test_result_onboarding.setVisible(False)
        self._test_result_onboarding.setWordWrap(True)
        self._test_result_onboarding.setStyleSheet("font-size: 14px; color: #4A9FFF;")

        self._test_status_onboarding = QLabel("", page)
        self._test_status_onboarding.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        test_btn = QPushButton("Translate Now", page)
        test_btn.setProperty("role", "primary")
        test_btn.clicked.connect(self._trigger_test_translation)

        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addWidget(self._test_input_onboarding)
        layout.addWidget(test_btn)
        layout.addWidget(self._test_result_onboarding)
        layout.addWidget(self._test_status_onboarding)
        layout.addStretch(1)

        return page

    def _build_step_everywhere(self) -> QWidget:
        """Create step 2 content widget.

        Returns:
            QWidget: Step widget.
        """
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 20, 32, 20)
        layout.setSpacing(20)

        heading = QLabel("Step 2 of 3  Works in Every Application", page)
        heading.setStyleSheet("font-size: 15px; font-weight: 500;")

        description = QLabel(
            "HinglishKey works system wide in Chrome, WhatsApp Web, Gmail, Notepad, "
            "VS Code, Discord, and any other Windows application.",
            page,
        )
        description.setWordWrap(True)
        description.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        card = QFrame(page)
        card.setStyleSheet(
            "background: #253347; border-radius: 10px; border: 1px solid #2A3A50;"
        )

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 20, 16, 20)
        card_layout.setSpacing(10)

        rows = [
            ("Chrome", "#4A9FFF"),
            ("WhatsApp Web", "#2ECC71"),
            ("Gmail", "#E74C3C"),
            ("VS Code", "#3B82F6"),
            ("Notepad", "#95A5A6"),
        ]
        for app_name, color in rows:
            row = QHBoxLayout()
            dot = QLabel(card)
            dot.setFixedSize(16, 16)
            dot.setPixmap(self._draw_colored_dot(16, color))

            label = QLabel(app_name, card)
            label.setStyleSheet("font-size: 13px;")

            status = QLabel("ok Compatible", card)
            status.setStyleSheet("font-size: 12px; color: #2ECC71;")

            row.addWidget(dot)
            row.addWidget(label)
            row.addStretch(1)
            row.addWidget(status)
            card_layout.addLayout(row)

        note = QLabel("Press Ctrl+Space in any of these to translate.", page)
        note.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addWidget(card)
        layout.addWidget(note)
        layout.addStretch(1)

        return page

    def _build_step_finish(self) -> QWidget:
        """Create step 3 content widget.

        Returns:
            QWidget: Step widget.
        """
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 20, 32, 20)
        layout.setSpacing(20)

        heading = QLabel("Step 3 of 3  You are all set", page)
        heading.setStyleSheet("font-size: 15px; font-weight: 500; color: #2ECC71;")

        description = QLabel(
            "HinglishKey is now running in your system tray. You can access all "
            "features from the tray icon.",
            page,
        )
        description.setWordWrap(True)
        description.setStyleSheet("font-size: 13px; color: #8B9BB4;")

        tips_card = QFrame(page)
        tips_card.setStyleSheet(
            "background: #253347; border-radius: 10px; border: 1px solid #2A3A50;"
        )

        tips_layout = QVBoxLayout(tips_card)
        tips_layout.setContentsMargins(16, 16, 16, 16)
        tips_layout.setSpacing(8)

        tips = [
            "Press Ctrl+Space anywhere to translate",
            "Right click the tray icon for all controls",
            "Change your shortcut in Settings -> Hotkey",
            "View translation history from the tray menu",
        ]
        for tip in tips:
            row = QHBoxLayout()
            bullet = QLabel(tips_card)
            bullet.setFixedSize(8, 8)
            bullet.setPixmap(self._draw_colored_dot(8, "#4A9FFF"))

            label = QLabel(tip, tips_card)
            label.setStyleSheet("font-size: 13px;")

            row.addWidget(bullet)
            row.addWidget(label)
            row.addStretch(1)
            tips_layout.addLayout(row)

        shortcut_row = QHBoxLayout()
        shortcut_title = QLabel("Your shortcut:", page)

        shortcut_badge = QLabel("Ctrl + Space", page)
        shortcut_badge.setStyleSheet(
            "background: #1E3A6E; color: #4A9FFF; padding: 4px 12px;"
            "border-radius: 6px; font-weight: 500;"
        )

        open_settings_btn = QPushButton("Open Settings ->", page)
        open_settings_btn.setProperty("role", "secondary")
        open_settings_btn.clicked.connect(self._open_settings_view)

        shortcut_row.addWidget(shortcut_title)
        shortcut_row.addWidget(shortcut_badge)
        shortcut_row.addStretch(1)

        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addWidget(tips_card)
        layout.addLayout(shortcut_row)
        layout.addWidget(open_settings_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)

        return page

    def _trigger_test_translation(self) -> None:
        """Trigger translation test from step 0 input."""
        if self._current_step != 0:
            return

        text = self._test_input_onboarding.toPlainText().strip()
        if not text:
            self._test_status_onboarding.setText("Please enter some Hinglish text first.")
            self._test_status_onboarding.setStyleSheet("font-size: 12px; color: #E74C3C;")
            return

        self._test_status_onboarding.setText("Translating...")
        self._test_status_onboarding.setStyleSheet("font-size: 12px; color: #4A9FFF;")
        self._translation_controller.on_shortcut_pressed()

    def _advance_from_step_zero_if_needed(self) -> None:
        """Advance to step 1 when still on step 0 after successful test."""
        if self._current_step == 0:
            self._go_to_step(1)

    def _open_settings_view(self) -> None:
        """Ask parent window to open settings page if available."""
        parent = self.parentWidget()
        if parent is not None and hasattr(parent, "switch_to_view"):
            try:
                parent.switch_to_view(3)
            except RuntimeError as exc:
                logger.error("Unable to switch to settings view from onboarding: %s", exc)

    def _update_step_dots(self, active_step: int) -> None:
        """Refresh step indicator dots.

        Args:
            active_step: Current active index.
        """
        for idx, dot in enumerate(self._step_dots):
            if idx < active_step:
                color = "#2ECC71"
            elif idx == active_step:
                color = "#4A9FFF"
            else:
                color = "#5A6A80"
            dot.setPixmap(self._draw_colored_dot(10, color))

    def _draw_logo(self, size: int) -> QPixmap:
        """Draw HK square logo.

        Args:
            size: Pixmap size.

        Returns:
            QPixmap: Drawn logo.
        """
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#4A9FFF"))
        painter.drawRoundedRect(0, 0, size, size, 10, 10)

        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", max(12, size // 2), QFont.Weight.DemiBold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "HK")
        painter.end()

        return pixmap

    def _draw_colored_dot(self, size: int, color: str) -> QPixmap:
        """Draw a filled circular dot.

        Args:
            size: Dot size.
            color: Fill color.

        Returns:
            QPixmap: Dot pixmap.
        """
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawEllipse(0, 0, size, size)
        painter.end()

        return pixmap

    def _center_on_parent(self) -> None:
        """Center dialog in parent geometry when available."""
        parent = self.parentWidget()
        if parent is not None:
            geometry = self.frameGeometry()
            geometry.moveCenter(parent.frameGeometry().center())
            self.move(geometry.topLeft())
            return

        screen = self.screen()
        if screen is None:
            return

        geometry = self.frameGeometry()
        geometry.moveCenter(screen.availableGeometry().center())
        self.move(geometry.topLeft())
