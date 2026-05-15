"""Settings view with tabbed navigation, validation, and unsaved change handling."""

from __future__ import annotations

import logging
import os

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpacerItem,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from controllers.history_controller import HistoryController
from controllers.settings_controller import SettingsController
from core.hotkey_manager import HotkeyManager
from database.db_manager import DatabaseManager
from database.repositories.translation_repo import TranslationRepository
from ui.components.mode_toggle import ModeToggle
from ui.dialogs.confirm_dialog import ConfirmDialog
from ui.dialogs.shortcut_dialog import ShortcutDialog
from ui.styles.theme_manager import get_theme_manager
from utils.constants import LOG_DIR

logger = logging.getLogger(__name__)


class SettingsView(QWidget):
    """Comprehensive application settings view."""

    _theme_map: dict[str, str] = {"Dark": "dark", "Light": "light"}
    _theme_map_reverse: dict[str, str] = {"dark": "Dark", "light": "Light"}

    _engine_map: dict[str, str] = {
        "Google Translate (Free)": "google",
        "Microsoft Bing (API Key Required)": "bing",
    }
    _engine_map_reverse: dict[str, str] = {
        "google": "Google Translate (Free)",
        "bing": "Microsoft Bing (API Key Required)",
    }

    _capture_mode_map: dict[str, str] = {
        "Sentence Mode": "sentence",
        "Paragraph Mode": "paragraph",
        "Word Count Mode": "word_count",
        "Full Field Mode": "full_field",
    }
    _capture_mode_map_reverse: dict[str, str] = {
        "sentence": "Sentence Mode",
        "paragraph": "Paragraph Mode",
        "word_count": "Word Count Mode",
        "full_field": "Full Field Mode",
    }

    _retention_map: dict[str, str] = {
        "7 days": "7",
        "30 days": "30",
        "90 days": "90",
        "Forever": "36500",
    }

    def __init__(
        self,
        settings_controller: SettingsController,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize settings view.

        Args:
            settings_controller: Settings controller.
            parent: Parent widget.
        """
        super().__init__(parent)
        self._settings_controller: SettingsController = settings_controller
        self._has_unsaved_changes: bool = False
        self._pending_settings: dict[str, str] = {
            str(k): str(v) for k, v in self._settings_controller.get_current().items()
        }
        self._is_loading: bool = False
        self._last_shortcut_target: str = "primary"

        self._init_ui()
        self._connect_signals()
        self._load_settings()

    def refresh(self) -> None:
        """Refresh settings view from persisted settings."""
        self._load_settings()

    def has_unsaved_changes(self) -> bool:
        """Return whether settings view contains unsaved edits.

        Returns:
            bool: Unsaved change state.
        """
        return self._has_unsaved_changes

    def save_changes(self) -> None:
        """Public save alias used by parent containers."""
        self._save_settings()

    def get_pending_settings(self) -> dict[str, str]:
        """Return pending in memory settings.

        Returns:
            dict[str, str]: Pending setting values.
        """
        return dict(self._pending_settings)

    def _init_ui(self) -> None:
        """Build full settings layout with left nav and right stacked pages."""
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header_widget = QWidget(self)
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(24, 16, 24, 8)
        header_layout.setSpacing(8)

        title = QLabel("Settings", header_widget)
        title.setStyleSheet("font-size: 20px; font-weight: 500;")

        self._save_btn = QPushButton("Save Changes", header_widget)
        self._save_btn.setProperty("role", "primary")
        self._save_btn.setEnabled(False)

        self._cancel_btn = QPushButton("Cancel", header_widget)
        self._cancel_btn.setEnabled(False)

        header_layout.addWidget(title)
        header_layout.addStretch(1)
        header_layout.addWidget(self._save_btn)
        header_layout.addWidget(self._cancel_btn)

        separator = QFrame(self)
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("background-color: #2A3A50; border: none; min-height: 1px;")

        content_widget = QWidget(self)
        content_layout = QHBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        nav_widget = QWidget(content_widget)
        nav_widget.setFixedWidth(180)
        nav_widget.setStyleSheet("background: #182232;")

        nav_layout = QVBoxLayout(nav_widget)
        nav_layout.setContentsMargins(8, 8, 8, 8)
        nav_layout.setSpacing(4)

        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)
        self._tab_buttons: list[QPushButton] = []

        tab_names = [
            "General",
            "Translation",
            "Hotkey",
            "Capture",
            "Privacy",
            "Advanced",
        ]
        for index, tab_name in enumerate(tab_names):
            button = QPushButton(tab_name, nav_widget)
            button.setCheckable(True)
            button.setProperty("role", "nav-item")
            button.clicked.connect(lambda checked=False, i=index: self._content_stack.setCurrentIndex(i))
            self._tab_group.addButton(button)
            self._tab_buttons.append(button)
            nav_layout.addWidget(button)

        self._tab_buttons[0].setChecked(True)
        nav_layout.addSpacerItem(
            QSpacerItem(
                1,
                1,
                QSizePolicy.Policy.Minimum,
                QSizePolicy.Policy.Expanding,
            )
        )

        self._content_stack = QStackedWidget(content_widget)

        self._content_stack.addWidget(self._build_general_page())
        self._content_stack.addWidget(self._build_translation_page())
        self._content_stack.addWidget(self._build_hotkey_page())
        self._content_stack.addWidget(self._build_capture_page())
        self._content_stack.addWidget(self._build_privacy_page())
        self._content_stack.addWidget(self._build_advanced_page())

        content_layout.addWidget(nav_widget)
        content_layout.addWidget(self._content_stack, 1)

        footer_note = QLabel(
            "Some settings require restarting HinglishKey to take effect.",
            self,
        )
        footer_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer_note.setStyleSheet("font-size: 11px; color: #5A6A80; padding: 8px;")

        root.addWidget(header_widget)
        root.addWidget(separator)
        root.addWidget(content_widget, 1)
        root.addWidget(footer_note)

    def _connect_signals(self) -> None:
        """Connect settings controls to change handlers and actions."""
        self._save_btn.clicked.connect(self._save_settings)
        self._cancel_btn.clicked.connect(self._cancel_changes)
        self._reset_btn.clicked.connect(self._confirm_reset)
        self._clear_history_btn.clicked.connect(self._confirm_clear_history)

        self._settings_controller.shortcut_validation_result.connect(
            self._on_shortcut_validated
        )
        self._settings_controller.settings_reset.connect(self._load_settings)

        self._startup_check.stateChanged.connect(
            lambda state: self._on_setting_changed("start_with_windows", self._is_checked_state(state))
        )
        self._show_on_start_check.stateChanged.connect(
            lambda state: self._on_setting_changed(
                "show_window_on_startup",
                self._is_checked_state(state),
            )
        )
        self._theme_combo.currentTextChanged.connect(self._on_theme_combo_changed)

        self._engine_combo.currentTextChanged.connect(self._on_engine_combo_changed)
        self._bing_key_input.textChanged.connect(
            lambda text: self._on_setting_changed("bing_api_key", text)
        )
        self._grammar_check.stateChanged.connect(
            lambda state: self._on_setting_changed("grammar_correction", self._is_checked_state(state))
        )
        self._mode_toggle_settings.mode_changed.connect(self._on_mode_changed)

        self._trigger_period.stateChanged.connect(self._on_auto_triggers_changed)
        self._trigger_exclamation.stateChanged.connect(self._on_auto_triggers_changed)
        self._trigger_question.stateChanged.connect(self._on_auto_triggers_changed)
        self._trigger_enter.stateChanged.connect(self._on_auto_triggers_changed)

        self._change_primary_btn.clicked.connect(self._change_primary_shortcut)
        self._change_secondary_btn.clicked.connect(self._change_secondary_shortcut)
        self._test_shortcut_btn.clicked.connect(self._test_current_shortcut)

        self._capture_mode_combo.currentTextChanged.connect(self._on_capture_mode_changed)
        self._word_count_spin.valueChanged.connect(
            lambda value: self._on_setting_changed("word_count_limit", value)
        )
        self._paste_delay_slider.valueChanged.connect(self._on_paste_delay_changed)
        self._password_check.stateChanged.connect(
            lambda state: self._on_setting_changed(
                "ignore_password_fields",
                self._is_checked_state(state),
            )
        )

        self._store_history_check.stateChanged.connect(self._on_store_history_changed)
        self._retention_combo.currentTextChanged.connect(self._on_retention_changed)

        self._debug_check.stateChanged.connect(
            lambda state: self._on_setting_changed("debug_logging", self._is_checked_state(state))
        )
        self._open_log_folder_btn.clicked.connect(self._open_log_folder)

    def _load_settings(self) -> None:
        """Load persisted settings into all controls without marking dirty state."""
        self._is_loading = True

        current = self._settings_controller.get_current()
        self._pending_settings = {str(k): str(v) for k, v in current.items()}

        self._block_form_signals(True)
        try:
            self._startup_check.setChecked(self._as_bool(self._pending_settings.get("start_with_windows")))
            self._show_on_start_check.setChecked(
                self._as_bool(self._pending_settings.get("show_window_on_startup"))
            )

            theme_value = self._pending_settings.get("theme", "dark")
            self._theme_combo.setCurrentText(self._theme_map_reverse.get(theme_value, "Dark"))

            engine_value = self._pending_settings.get("translation_engine", "google")
            self._engine_combo.setCurrentText(
                self._engine_map_reverse.get(engine_value, "Google Translate (Free)")
            )
            self._bing_key_input.setText(self._pending_settings.get("bing_api_key", ""))
            self._grammar_check.setChecked(self._as_bool(self._pending_settings.get("grammar_correction")))

            mode_value = self._pending_settings.get("translation_mode", "manual")
            self._mode_toggle_settings.set_mode(mode_value)

            trigger_values = [
                token.strip()
                for token in self._pending_settings.get("auto_mode_triggers", "").split(",")
                if token.strip()
            ]
            self._trigger_period.setChecked("." in trigger_values)
            self._trigger_exclamation.setChecked("!" in trigger_values)
            self._trigger_question.setChecked("?" in trigger_values)
            self._trigger_enter.setChecked("enter" in trigger_values)

            self._primary_shortcut_label.setText(
                self._format_shortcut_badge(self._pending_settings.get("primary_shortcut", ""))
            )
            self._secondary_shortcut_label.setText(
                self._format_shortcut_badge(self._pending_settings.get("secondary_shortcut", ""))
            )

            capture_mode = self._pending_settings.get("capture_mode", "sentence")
            self._capture_mode_combo.setCurrentText(
                self._capture_mode_map_reverse.get(capture_mode, "Sentence Mode")
            )
            self._word_count_spin.setValue(self._as_int(self._pending_settings.get("word_count_limit"), 30))
            paste_delay = self._as_int(self._pending_settings.get("paste_delay_ms"), 100)
            self._paste_delay_slider.setValue(paste_delay)
            self._paste_delay_label.setText(f"{paste_delay}ms")
            self._password_check.setChecked(
                self._as_bool(self._pending_settings.get("ignore_password_fields"))
            )

            self._store_history_check.setChecked(
                self._as_bool(self._pending_settings.get("store_history"))
            )
            self._retention_combo.setCurrentText(
                self._retention_display_from_days(self._pending_settings.get("history_retention_days", "30"))
            )

            self._debug_check.setChecked(self._as_bool(self._pending_settings.get("debug_logging")))

            self._update_engine_visibility(engine_value)
            self._update_mode_description(mode_value)
            self._update_auto_trigger_visibility(mode_value)
            self._update_capture_mode_ui(capture_mode)
            self._update_history_controls()
            self._update_clear_history_button_state()
            self._clear_inline_errors()
        finally:
            self._block_form_signals(False)
            self._is_loading = False

        self._set_dirty(False)

    def _on_setting_changed(self, key: str, value: object) -> None:
        """Mark pending setting value as modified.

        Args:
            key: Setting key.
            value: New setting value.
        """
        if self._is_loading:
            return

        self._pending_settings[key] = self._serialize_setting_value(key, value)
        self._set_dirty(True)

    def _save_settings(self) -> None:
        """Validate and save pending settings."""
        self._clear_inline_errors()

        validation_ok = True

        engine_value = self._pending_settings.get("translation_engine", "google")
        if engine_value == "bing" and not self._pending_settings.get("bing_api_key", "").strip():
            self._bing_key_error.setText("Bing API key is required when Bing engine is selected.")
            self._bing_key_error.setVisible(True)
            validation_ok = False

        primary_shortcut = self._pending_settings.get("primary_shortcut", "").strip()
        secondary_shortcut = self._pending_settings.get("secondary_shortcut", "").strip()

        primary_ok, primary_message = HotkeyManager.validate_shortcut(primary_shortcut)
        if not primary_ok:
            self._primary_conflict_label.setText(primary_message)
            self._primary_conflict_label.setVisible(True)
            validation_ok = False

        if secondary_shortcut:
            secondary_ok, secondary_message = HotkeyManager.validate_shortcut(secondary_shortcut)
            if not secondary_ok:
                self._secondary_conflict_label.setText(secondary_message)
                self._secondary_conflict_label.setVisible(True)
                validation_ok = False
            if secondary_shortcut.lower() == primary_shortcut.lower():
                self._secondary_conflict_label.setText(
                    "Secondary shortcut cannot match the primary shortcut."
                )
                self._secondary_conflict_label.setVisible(True)
                validation_ok = False

        if not validation_ok:
            return

        try:
            self._settings_controller.save(self._pending_settings)
            self._set_dirty(False)
            self._save_btn.setText("Saved")
            QTimer.singleShot(1500, lambda: self._save_btn.setText("Save Changes"))
            self._shortcut_test_result.setText("")
        except Exception as exc:
            logger.error("Failed to save settings: %s", exc)

    def _cancel_changes(self) -> None:
        """Discard pending changes and restore persisted settings."""
        self._load_settings()

    def _confirm_reset(self) -> None:
        """Confirm and reset all settings to defaults."""
        accepted = ConfirmDialog.ask_destructive(
            title="Reset Settings",
            message=(
                "Reset all settings to default values? This will overwrite your "
                "current configuration and cannot be undone."
            ),
            confirm_text="Reset",
            parent=self,
        )
        if not accepted:
            return

        self._settings_controller.reset_to_defaults()

    def _confirm_clear_history(self) -> None:
        """Confirm and clear all translation history entries."""
        accepted = ConfirmDialog.ask_destructive(
            title="Clear History",
            message="Delete all translation history now? This action cannot be undone.",
            confirm_text="Delete All",
            parent=self,
        )
        if not accepted:
            return

        try:
            history_controller = HistoryController(DatabaseManager())
            history_controller.delete_all(confirm=True)
            self._update_clear_history_button_state()
        except Exception as exc:
            logger.error("Failed to clear history from settings: %s", exc)

    def _on_shortcut_validated(self, is_valid: bool, message: str) -> None:
        """Update shortcut validation labels from controller signal.

        Args:
            is_valid: Validation result.
            message: Validation message.
        """
        target_label = (
            self._primary_conflict_label
            if self._last_shortcut_target == "primary"
            else self._secondary_conflict_label
        )
        target_label.setVisible(not is_valid)
        if not is_valid:
            target_label.setText(message)

    def _on_theme_combo_changed(self, display_text: str) -> None:
        """Apply selected theme immediately and mark settings as changed.

        Args:
            display_text: Theme display text.
        """
        theme_value = self._theme_map.get(display_text, "dark")
        get_theme_manager().apply(theme_value)
        self._on_setting_changed("theme", theme_value)

    def _on_capture_mode_changed(self, display_text: str) -> None:
        """Handle capture mode changes and related control visibility.

        Args:
            display_text: Capture mode display text.
        """
        mode_value = self._capture_mode_map.get(display_text, "sentence")
        self._update_capture_mode_ui(mode_value)
        self._on_setting_changed("capture_mode", mode_value)

    def _on_engine_combo_changed(self, display_text: str) -> None:
        """Handle translation engine change and API key visibility.

        Args:
            display_text: Engine display text.
        """
        engine_value = self._engine_map.get(display_text, "google")
        self._update_engine_visibility(engine_value)
        self._on_setting_changed("translation_engine", engine_value)

    def _on_mode_changed(self, mode: str) -> None:
        """Handle translation mode selection changes.

        Args:
            mode: Mode key.
        """
        self._update_mode_description(mode)
        self._update_auto_trigger_visibility(mode)
        self._on_setting_changed("translation_mode", mode)

    def _on_auto_triggers_changed(self) -> None:
        """Serialize and store auto mode trigger checkboxes."""
        triggers: list[str] = []
        if self._trigger_period.isChecked():
            triggers.append(".")
        if self._trigger_exclamation.isChecked():
            triggers.append("!")
        if self._trigger_question.isChecked():
            triggers.append("?")
        if self._trigger_enter.isChecked():
            triggers.append("enter")

        if not triggers:
            self._trigger_period.setChecked(True)
            triggers = ["."]

        self._on_setting_changed("auto_mode_triggers", ",".join(triggers))

    def _on_paste_delay_changed(self, value: int) -> None:
        """Update paste delay label and pending value.

        Args:
            value: Slider value in milliseconds.
        """
        self._paste_delay_label.setText(f"{value}ms")
        self._on_setting_changed("paste_delay_ms", value)

    def _on_store_history_changed(self, state: int) -> None:
        """Handle store history toggle.

        Args:
            state: Checkbox state.
        """
        enabled = self._is_checked_state(state)
        self._on_setting_changed("store_history", enabled)
        self._update_history_controls()
        self._update_clear_history_button_state()

    def _on_retention_changed(self, display_text: str) -> None:
        """Handle retention period changes.

        Args:
            display_text: Combo display text.
        """
        days = self._retention_map.get(display_text, "30")
        self._on_setting_changed("history_retention_days", days)

    def _change_primary_shortcut(self) -> None:
        """Open shortcut dialog to update primary shortcut."""
        dialog = ShortcutDialog(
            current_shortcut=self._pending_settings.get("primary_shortcut", ""),
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        shortcut = dialog.get_shortcut().strip()
        if not shortcut:
            return

        self._primary_shortcut_label.setText(self._format_shortcut_badge(shortcut))
        self._on_setting_changed("primary_shortcut", shortcut)
        self._last_shortcut_target = "primary"
        self._settings_controller.validate_shortcut(shortcut)

    def _change_secondary_shortcut(self) -> None:
        """Open shortcut dialog to update secondary shortcut."""
        dialog = ShortcutDialog(
            current_shortcut=self._pending_settings.get("secondary_shortcut", ""),
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        shortcut = dialog.get_shortcut().strip()
        self._secondary_shortcut_label.setText(self._format_shortcut_badge(shortcut))
        self._on_setting_changed("secondary_shortcut", shortcut)
        self._last_shortcut_target = "secondary"
        self._settings_controller.validate_shortcut(shortcut)

    def _test_current_shortcut(self) -> None:
        """Validate and test whether current primary shortcut can be registered."""
        shortcut = self._pending_settings.get("primary_shortcut", "").strip()
        valid, message = HotkeyManager.validate_shortcut(shortcut)
        if not valid:
            self._shortcut_test_result.setText(f"x {message}")
            self._shortcut_test_result.setStyleSheet("font-size: 12px; color: #E74C3C;")
            return

        manager: HotkeyManager | None = None
        try:
            manager = HotkeyManager(shortcut)
            if manager.is_active():
                self._shortcut_test_result.setText("Shortcut is active and responding!")
                self._shortcut_test_result.setStyleSheet("font-size: 12px; color: #2ECC71;")
            else:
                self._shortcut_test_result.setText("x Could not activate this shortcut.")
                self._shortcut_test_result.setStyleSheet("font-size: 12px; color: #E74C3C;")
        except Exception as exc:
            logger.error("Shortcut test failed: %s", exc)
            self._shortcut_test_result.setText("x Shortcut test failed.")
            self._shortcut_test_result.setStyleSheet("font-size: 12px; color: #E74C3C;")
        finally:
            if manager is not None:
                manager.cleanup()

    def _open_log_folder(self) -> None:
        """Open log folder in Windows Explorer."""
        try:
            os.startfile(str(LOG_DIR))
        except OSError as exc:
            logger.error("Failed to open log folder: %s", exc)

    def _set_dirty(self, dirty: bool) -> None:
        """Set unsaved state and update action button enabled states.

        Args:
            dirty: Dirty state.
        """
        self._has_unsaved_changes = dirty
        self._save_btn.setEnabled(dirty)
        self._cancel_btn.setEnabled(dirty)

    def _block_form_signals(self, block: bool) -> None:
        """Block or unblock all mutable form controls.

        Args:
            block: Whether to block signals.
        """
        controls = [
            self._startup_check,
            self._show_on_start_check,
            self._theme_combo,
            self._engine_combo,
            self._bing_key_input,
            self._grammar_check,
            self._trigger_period,
            self._trigger_exclamation,
            self._trigger_question,
            self._trigger_enter,
            self._capture_mode_combo,
            self._word_count_spin,
            self._paste_delay_slider,
            self._password_check,
            self._store_history_check,
            self._retention_combo,
            self._debug_check,
        ]
        for control in controls:
            control.blockSignals(block)

    def _clear_inline_errors(self) -> None:
        """Hide all inline validation labels."""
        self._bing_key_error.clear()
        self._bing_key_error.setVisible(False)
        self._primary_conflict_label.clear()
        self._primary_conflict_label.setVisible(False)
        self._secondary_conflict_label.clear()
        self._secondary_conflict_label.setVisible(False)

    def _update_engine_visibility(self, engine_value: str) -> None:
        """Show or hide Bing API key controls.

        Args:
            engine_value: Engine key.
        """
        self._bing_key_container.setVisible(engine_value == "bing")

    def _update_mode_description(self, mode: str) -> None:
        """Update translation mode description helper label.

        Args:
            mode: Mode key.
        """
        mapping = {
            "manual": "Translation only occurs when you press the shortcut key.",
            "auto": (
                "Translation triggers automatically after sentence ending punctuation "
                "(. ! ? Enter)."
            ),
            "paused": "All translation is suspended. The keyboard hook is inactive.",
        }
        self._mode_description_label.setText(mapping.get(mode, mapping["manual"]))

    def _update_auto_trigger_visibility(self, mode: str) -> None:
        """Show auto trigger controls only in auto mode.

        Args:
            mode: Translation mode.
        """
        self._auto_trigger_container.setVisible(mode == "auto")

    def _update_capture_mode_ui(self, mode_value: str) -> None:
        """Update capture mode helper text and word count visibility.

        Args:
            mode_value: Capture mode key.
        """
        descriptions = {
            "sentence": "Selects text back to the last sentence ending punctuation mark.",
            "paragraph": "Selects text back to the last blank line.",
            "word_count": "Selects the last N words from the cursor position.",
            "full_field": "Selects all text in the current input field.",
        }
        self._capture_mode_description.setText(descriptions.get(mode_value, descriptions["sentence"]))
        self._word_count_container.setVisible(mode_value == "word_count")

    def _update_history_controls(self) -> None:
        """Enable or disable history retention controls based on store toggle."""
        store_history = self._store_history_check.isChecked()
        self._retention_combo.setEnabled(store_history)

    def _update_clear_history_button_state(self) -> None:
        """Update clear history button availability."""
        enabled = self._store_history_check.isChecked() and self._has_history_entries()
        self._clear_history_btn.setEnabled(enabled)

    def _has_history_entries(self) -> bool:
        """Return whether any history entries are stored.

        Returns:
            bool: True when history has rows.
        """
        try:
            repo = TranslationRepository(DatabaseManager())
            return repo.count_all() > 0
        except Exception as exc:
            logger.error("Failed checking history row count: %s", exc)
            return False

    def _serialize_setting_value(self, key: str, value: object) -> str:
        """Serialize setting value to controller compatible string.

        Args:
            key: Setting key.
            value: Raw value.

        Returns:
            str: Serialized value.
        """
        bool_keys = {
            "start_with_windows",
            "show_window_on_startup",
            "grammar_correction",
            "ignore_password_fields",
            "store_history",
            "debug_logging",
        }
        int_keys = {
            "word_count_limit",
            "paste_delay_ms",
            "history_retention_days",
        }

        if key in bool_keys:
            return "1" if bool(value) else "0"
        if key in int_keys:
            return str(int(value))
        return str(value)

    @staticmethod
    def _as_bool(value: str | None) -> bool:
        """Parse truthy string values.

        Args:
            value: Input string.

        Returns:
            bool: Parsed boolean.
        """
        return str(value or "").strip().lower() in {"1", "true", "yes"}

    @staticmethod
    def _as_int(value: str | None, default: int) -> int:
        """Parse integer string values.

        Args:
            value: Input string.
            default: Fallback value.

        Returns:
            int: Parsed integer.
        """
        try:
            return int(str(value or "").strip())
        except ValueError:
            return default

    @staticmethod
    def _is_checked_state(state: int) -> bool:
        """Convert Qt checkbox state to bool.

        Args:
            state: Qt state integer.

        Returns:
            bool: Checked state.
        """
        state_value = state.value if hasattr(state, "value") else state
        return state_value == Qt.CheckState.Checked.value

    def _retention_display_from_days(self, days: str) -> str:
        """Map retention day count to combo display text.

        Args:
            days: Retention day value.

        Returns:
            str: Display text.
        """
        normalized = str(days).strip()
        for text, mapped in self._retention_map.items():
            if mapped == normalized:
                return text
        return "30 days"

    def _format_shortcut_badge(self, shortcut: str) -> str:
        """Format shortcut text for badge display.

        Args:
            shortcut: Shortcut value.

        Returns:
            str: Badge string.
        """
        if not shortcut.strip():
            return "None"

        parts = []
        for token in shortcut.split("+"):
            clean = token.strip().lower()
            if clean == "ctrl":
                parts.append("Ctrl")
            elif clean == "alt":
                parts.append("Alt")
            elif clean == "shift":
                parts.append("Shift")
            elif clean == "space":
                parts.append("Space")
            elif clean == "enter":
                parts.append("Enter")
            else:
                parts.append(clean.capitalize())
        return " + ".join(parts)

    def _build_general_page(self) -> QScrollArea:
        """Create General settings page.

        Returns:
            QScrollArea: Wrapped page.
        """
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        layout.addWidget(self._section_header("Application"))

        self._startup_check = QCheckBox("Start with Windows", page)
        startup_subtext = QLabel(
            "Launch HinglishKey automatically when Windows starts.",
            page,
        )
        startup_subtext.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._show_on_start_check = QCheckBox("Show window on startup", page)
        show_subtext = QLabel(
            "Open the main window automatically on app startup.",
            page,
        )
        show_subtext.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        layout.addWidget(self._startup_check)
        layout.addWidget(startup_subtext)
        layout.addWidget(self._show_on_start_check)
        layout.addWidget(show_subtext)

        layout.addWidget(self._section_header("Appearance"))

        theme_row = QHBoxLayout()
        theme_label = QLabel("Theme", page)
        self._theme_combo = QComboBox(page)
        self._theme_combo.addItems(["Dark", "Light"])

        theme_row.addWidget(theme_label)
        theme_row.addWidget(self._theme_combo)
        theme_row.addStretch(1)

        layout.addLayout(theme_row)
        layout.addStretch(1)

        return self._wrap_scroll_page(page)

    def _build_translation_page(self) -> QScrollArea:
        """Create Translation settings page.

        Returns:
            QScrollArea: Wrapped page.
        """
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        layout.addWidget(self._section_header("Engine"))

        engine_row = QHBoxLayout()
        engine_label = QLabel("Translation Engine", page)
        self._engine_combo = QComboBox(page)
        self._engine_combo.addItems(list(self._engine_map.keys()))

        engine_row.addWidget(engine_label)
        engine_row.addWidget(self._engine_combo)
        engine_row.addStretch(1)

        self._bing_key_container = QWidget(page)
        bing_key_layout = QHBoxLayout(self._bing_key_container)
        bing_key_layout.setContentsMargins(0, 0, 0, 0)
        bing_key_layout.setSpacing(8)

        bing_label = QLabel("Bing API Key:", self._bing_key_container)
        self._bing_key_input = QLineEdit(self._bing_key_container)
        self._bing_key_input.setEchoMode(QLineEdit.EchoMode.Password)

        self._toggle_bing_key_btn = QPushButton("Show", self._bing_key_container)
        self._toggle_bing_key_btn.clicked.connect(self._toggle_bing_key_visibility)

        bing_key_layout.addWidget(bing_label)
        bing_key_layout.addWidget(self._bing_key_input, 1)
        bing_key_layout.addWidget(self._toggle_bing_key_btn)

        self._bing_key_error = QLabel("", page)
        self._bing_key_error.setVisible(False)
        self._bing_key_error.setStyleSheet("font-size: 11px; color: #E74C3C;")

        layout.addLayout(engine_row)
        layout.addWidget(self._bing_key_container)
        layout.addWidget(self._bing_key_error)

        layout.addWidget(self._section_header("Post Processing"))

        self._grammar_check = QCheckBox("Enable Grammar Correction", page)
        grammar_subtext = QLabel(
            "Applies English grammar correction after translation. Adds about 300ms "
            "latency and requires Java.",
            page,
        )
        grammar_subtext.setWordWrap(True)
        grammar_subtext.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        layout.addWidget(self._grammar_check)
        layout.addWidget(grammar_subtext)

        layout.addWidget(self._section_header("Translation Mode"))

        self._mode_toggle_settings = ModeToggle(page)
        self._mode_description_label = QLabel("", page)
        self._mode_description_label.setWordWrap(True)
        self._mode_description_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._auto_trigger_container = QWidget(page)
        auto_trigger_layout = QVBoxLayout(self._auto_trigger_container)
        auto_trigger_layout.setContentsMargins(0, 0, 0, 0)
        auto_trigger_layout.setSpacing(8)

        auto_trigger_label = QLabel("Trigger translation after typing:", self._auto_trigger_container)
        auto_trigger_label.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        trigger_row = QHBoxLayout()
        self._trigger_period = QCheckBox("Period (.)", self._auto_trigger_container)
        self._trigger_exclamation = QCheckBox("Exclamation (!)", self._auto_trigger_container)
        self._trigger_question = QCheckBox("Question Mark (?)", self._auto_trigger_container)
        self._trigger_enter = QCheckBox("Enter key", self._auto_trigger_container)

        trigger_row.addWidget(self._trigger_period)
        trigger_row.addWidget(self._trigger_exclamation)
        trigger_row.addWidget(self._trigger_question)
        trigger_row.addWidget(self._trigger_enter)
        trigger_row.addStretch(1)

        auto_trigger_layout.addWidget(auto_trigger_label)
        auto_trigger_layout.addLayout(trigger_row)

        layout.addWidget(self._mode_toggle_settings)
        layout.addWidget(self._mode_description_label)
        layout.addWidget(self._auto_trigger_container)
        layout.addStretch(1)

        return self._wrap_scroll_page(page)

    def _build_hotkey_page(self) -> QScrollArea:
        """Create Hotkey settings page.

        Returns:
            QScrollArea: Wrapped page.
        """
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        layout.addWidget(self._section_header("Primary Shortcut"))

        primary_row = QHBoxLayout()
        primary_row.addWidget(QLabel("Current shortcut:", page))

        self._primary_shortcut_label = QLabel("", page)
        self._primary_shortcut_label.setStyleSheet(
            "background: #1E3A6E; color: #4A9FFF; padding: 4px 12px;"
            "border-radius: 6px; font-weight: 500;"
        )

        self._change_primary_btn = QPushButton("Change Shortcut...", page)
        self._change_primary_btn.setProperty("role", "primary")

        primary_row.addWidget(self._primary_shortcut_label)
        primary_row.addWidget(self._change_primary_btn)
        primary_row.addStretch(1)

        self._primary_conflict_label = QLabel("", page)
        self._primary_conflict_label.setVisible(False)
        self._primary_conflict_label.setStyleSheet("font-size: 11px; color: #E74C3C;")

        layout.addLayout(primary_row)
        layout.addWidget(self._primary_conflict_label)

        layout.addWidget(self._section_header("Secondary / Fallback Shortcut"))

        secondary_row = QHBoxLayout()
        secondary_row.addWidget(QLabel("Current shortcut:", page))

        self._secondary_shortcut_label = QLabel("", page)
        self._secondary_shortcut_label.setStyleSheet(
            "background: #1E3A6E; color: #4A9FFF; padding: 4px 12px;"
            "border-radius: 6px; font-weight: 500;"
        )

        self._change_secondary_btn = QPushButton("Change Shortcut...", page)
        self._change_secondary_btn.setProperty("role", "primary")

        secondary_row.addWidget(self._secondary_shortcut_label)
        secondary_row.addWidget(self._change_secondary_btn)
        secondary_row.addStretch(1)

        secondary_subtext = QLabel(
            "Used automatically if the primary shortcut conflicts with another application.",
            page,
        )
        secondary_subtext.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._secondary_conflict_label = QLabel("", page)
        self._secondary_conflict_label.setVisible(False)
        self._secondary_conflict_label.setStyleSheet("font-size: 11px; color: #E74C3C;")

        layout.addLayout(secondary_row)
        layout.addWidget(secondary_subtext)
        layout.addWidget(self._secondary_conflict_label)

        layout.addWidget(self._section_header("Test Shortcut"))

        self._test_shortcut_btn = QPushButton("Test Current Shortcut", page)
        self._shortcut_test_result = QLabel("", page)
        self._shortcut_test_result.setStyleSheet("font-size: 12px;")

        layout.addWidget(self._test_shortcut_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._shortcut_test_result)
        layout.addStretch(1)

        return self._wrap_scroll_page(page)

    def _build_capture_page(self) -> QScrollArea:
        """Create Capture settings page.

        Returns:
            QScrollArea: Wrapped page.
        """
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        layout.addWidget(self._section_header("Text Capture Mode"))

        capture_row = QHBoxLayout()
        capture_row.addWidget(QLabel("Capture Mode", page))

        self._capture_mode_combo = QComboBox(page)
        self._capture_mode_combo.addItems(list(self._capture_mode_map.keys()))
        capture_row.addWidget(self._capture_mode_combo)
        capture_row.addStretch(1)

        self._capture_mode_description = QLabel("", page)
        self._capture_mode_description.setWordWrap(True)
        self._capture_mode_description.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._word_count_container = QWidget(page)
        word_count_layout = QHBoxLayout(self._word_count_container)
        word_count_layout.setContentsMargins(0, 0, 0, 0)
        word_count_layout.setSpacing(8)

        word_count_label = QLabel("Number of words to select:", self._word_count_container)
        self._word_count_spin = QSpinBox(self._word_count_container)
        self._word_count_spin.setRange(5, 200)

        word_count_layout.addWidget(word_count_label)
        word_count_layout.addWidget(self._word_count_spin)
        word_count_layout.addStretch(1)

        layout.addLayout(capture_row)
        layout.addWidget(self._capture_mode_description)
        layout.addWidget(self._word_count_container)

        layout.addWidget(self._section_header("Paste Settings"))

        paste_row = QHBoxLayout()
        paste_label = QLabel("Paste delay (milliseconds):", page)
        self._paste_delay_slider = QSlider(Qt.Orientation.Horizontal, page)
        self._paste_delay_slider.setRange(50, 500)

        self._paste_delay_label = QLabel("100ms", page)
        self._paste_delay_label.setMinimumWidth(50)

        paste_row.addWidget(paste_label)
        paste_row.addWidget(self._paste_delay_slider, 1)
        paste_row.addWidget(self._paste_delay_label)

        paste_subtext = QLabel(
            "Increase this value if translations paste incorrectly in apps like "
            "Discord or Slack.",
            page,
        )
        paste_subtext.setWordWrap(True)
        paste_subtext.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        layout.addLayout(paste_row)
        layout.addWidget(paste_subtext)

        layout.addWidget(self._section_header("Security"))

        self._password_check = QCheckBox("Ignore password fields", page)
        password_subtext = QLabel(
            "Prevents translation from activating in password input fields. Highly "
            "recommended.",
            page,
        )
        password_subtext.setWordWrap(True)
        password_subtext.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        layout.addWidget(self._password_check)
        layout.addWidget(password_subtext)
        layout.addStretch(1)

        return self._wrap_scroll_page(page)

    def _build_privacy_page(self) -> QScrollArea:
        """Create Privacy settings page.

        Returns:
            QScrollArea: Wrapped page.
        """
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        layout.addWidget(self._section_header("History"))

        self._store_history_check = QCheckBox("Store translation history", page)
        history_subtext = QLabel(
            "Saves all translations to a local database for review and reuse.",
            page,
        )
        history_subtext.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        retention_row = QHBoxLayout()
        retention_row.addWidget(QLabel("History retention period:", page))
        self._retention_combo = QComboBox(page)
        self._retention_combo.addItems(["7 days", "30 days", "90 days", "Forever"])

        retention_row.addWidget(self._retention_combo)
        retention_row.addStretch(1)

        layout.addWidget(self._store_history_check)
        layout.addWidget(history_subtext)
        layout.addLayout(retention_row)

        layout.addWidget(self._section_header("Data"))

        data_card = QFrame(page)
        data_card.setProperty("role", "stat-card")
        data_layout = QVBoxLayout(data_card)
        data_layout.setContentsMargins(16, 16, 16, 16)
        data_layout.setSpacing(8)

        data_title = QLabel("Your data stays on your device.", data_card)
        data_title.setStyleSheet("font-size: 13px; font-weight: 500;")

        data_text = QLabel(
            "HinglishKey does not collect, store, or transmit personal data to external "
            "servers. Typed text is sent only to the selected translation engine for "
            "translation.",
            data_card,
        )
        data_text.setWordWrap(True)
        data_text.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        data_layout.addWidget(data_title)
        data_layout.addWidget(data_text)

        self._clear_history_btn = QPushButton("Clear All History Now", page)
        self._clear_history_btn.setProperty("role", "destructive")

        layout.addWidget(data_card)
        layout.addWidget(self._clear_history_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)

        return self._wrap_scroll_page(page)

    def _build_advanced_page(self) -> QScrollArea:
        """Create Advanced settings page.

        Returns:
            QScrollArea: Wrapped page.
        """
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        layout.addWidget(self._section_header("Debugging"))

        self._debug_check = QCheckBox("Enable debug logging", page)
        debug_subtext = QLabel(
            "Writes verbose logs to the log file. May impact performance.",
            page,
        )
        debug_subtext.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        log_row = QHBoxLayout()
        log_label = QLabel("Log file location:", page)
        self._log_path_label = QLabel(str(LOG_DIR), page)
        self._log_path_label.setStyleSheet(
            "font-family: Consolas, 'Courier New', monospace;"
            "background: #1A2433; border-radius: 4px; padding: 4px 8px;"
        )
        self._log_path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self._open_log_folder_btn = QPushButton("Open Folder", page)

        log_row.addWidget(log_label)
        log_row.addWidget(self._log_path_label, 1)
        log_row.addWidget(self._open_log_folder_btn)

        layout.addWidget(self._debug_check)
        layout.addWidget(debug_subtext)
        layout.addLayout(log_row)

        layout.addWidget(self._section_header("Reset"))

        reset_text = QLabel(
            "Reset all settings to their default values. This cannot be undone.",
            page,
        )
        reset_text.setWordWrap(True)
        reset_text.setStyleSheet("font-size: 12px; color: #8B9BB4;")

        self._reset_btn = QPushButton("Reset All Settings to Defaults", page)
        self._reset_btn.setProperty("role", "destructive")

        layout.addWidget(reset_text)
        layout.addWidget(self._reset_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)

        return self._wrap_scroll_page(page)

    def _section_header(self, text: str) -> QWidget:
        """Create section header label with divider.

        Args:
            text: Header text.

        Returns:
            QWidget: Header widget.
        """
        container = QWidget(self)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        label = QLabel(text, container)
        label.setProperty("role", "section-header")

        separator = QFrame(container)
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("background-color: #2A3A50; border: none; min-height: 1px;")

        layout.addWidget(label)
        layout.addWidget(separator)
        return container

    def _wrap_scroll_page(self, page: QWidget) -> QScrollArea:
        """Wrap a page widget in a scroll area with no frame.

        Args:
            page: Page widget.

        Returns:
            QScrollArea: Scroll wrapper.
        """
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(page)
        return scroll

    def _toggle_bing_key_visibility(self) -> None:
        """Toggle Bing API key field password visibility."""
        if self._bing_key_input.echoMode() == QLineEdit.EchoMode.Password:
            self._bing_key_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self._toggle_bing_key_btn.setText("Hide")
        else:
            self._bing_key_input.setEchoMode(QLineEdit.EchoMode.Password)
            self._toggle_bing_key_btn.setText("Show")
