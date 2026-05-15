"""System tray icon implementation for HinglishKey runtime controls."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QRectF, QTimer, Qt
from PyQt6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import QApplication, QDialog, QMenu, QSystemTrayIcon, QWidget

from controllers.history_controller import HistoryController
from models.settings_model import SettingsModel
from services.startup_service import StartupService
from utils.constants import (
    APP_NAME,
    APP_VERSION,
    TRAY_ICON_ACTIVE,
    TRAY_ICON_DISABLED,
    TRAY_ICON_ERROR,
)

logger = logging.getLogger(__name__)


class TrayIcon(QSystemTrayIcon):
    """Primary background UI entrypoint exposed through Windows system tray."""

    def __init__(
        self,
        app_state: object | None = None,
        history_controller: HistoryController | None = None,
        settings: SettingsModel | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize tray icon, menu actions, and runtime bindings.

        Args:
            app_state: App state object or app container.
            history_controller: History controller instance.
            settings: Settings model singleton.
            parent: Optional QObject parent.
        """
        super().__init__(parent)

        self._main_window: Any | None = None
        self._settings_controller: Any | None = None
        self._translation_controller: Any | None = None
        self._phrasebook_controller: Any | None = None
        self._app_runtime: Any | None = None
        self._is_online: bool = True

        self._app_state: Any = None
        self._history_controller: HistoryController | None = None
        self._settings: SettingsModel = settings or SettingsModel.get_instance()
        self._resolve_dependencies(app_state, history_controller, settings)

        self._active_icon: QIcon = self._load_icon(
            TRAY_ICON_ACTIVE,
            fallback_color="#4A9FFF",
        )
        self._disabled_icon: QIcon = self._load_icon(
            TRAY_ICON_DISABLED,
            fallback_color="#5A6A80",
        )
        self._error_icon: QIcon = self._load_icon(
            TRAY_ICON_ERROR,
            fallback_color="#E74C3C",
        )

        self._processing_frames: list[QIcon] = self._generate_processing_frames()
        self._animation_timer: QTimer = QTimer(self)
        self._animation_timer.setInterval(80)
        self._animation_timer.timeout.connect(self._advance_animation_frame)
        self._animation_frame: int = 0

        is_enabled: bool = bool(getattr(self._app_state, "is_enabled", True))
        self.setIcon(self._active_icon if is_enabled else self._disabled_icon)

        self._build_context_menu()
        self._connect_runtime_signals()
        self._update_tooltip()

        self.activated.connect(self._on_activated)
        self.show()

    def _load_icon(self, icon_path: str, fallback_color: str = "#4A9FFF") -> QIcon:
        """Load icon from file or render fallback icon dynamically.

        Args:
            icon_path: Candidate icon file path.
            fallback_color: Circle color for fallback drawing.

        Returns:
            QIcon: Loaded or fallback icon.
        """
        path = Path(icon_path)
        icon = QIcon(str(path))
        if path.exists() and not icon.isNull():
            return icon

        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(fallback_color))
        painter.drawEllipse(4, 4, 24, 24)

        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", 12, QFont.Weight.DemiBold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "H")
        painter.end()

        return QIcon(pixmap)

    def _generate_processing_frames(self) -> list[QIcon]:
        """Generate animated rotating arc frames for processing state.

        Returns:
            list[QIcon]: Eight frame icon sequence.
        """
        frames: list[QIcon] = []
        for index in range(8):
            pixmap = QPixmap(32, 32)
            pixmap.fill(Qt.GlobalColor.transparent)

            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            bg_pen = QPen(QColor("#2E4060"))
            bg_pen.setWidth(3)
            painter.setPen(bg_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(6, 6, 20, 20)

            arc_pen = QPen(QColor("#4A9FFF"))
            arc_pen.setWidth(3)
            arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(arc_pen)

            start_angle = index * 45 * 16
            span_angle = 90 * 16
            painter.drawArc(6, 6, 20, 20, start_angle, span_angle)
            painter.end()

            frames.append(QIcon(pixmap))

        return frames

    def _build_context_menu(self) -> None:
        """Create and wire tray context menu actions."""
        self._context_menu: QMenu = QMenu()

        title_action = QAction(f"{APP_NAME} v{APP_VERSION}", self._context_menu)
        title_action.setEnabled(False)
        self._context_menu.addAction(title_action)
        self._context_menu.addSeparator()

        self._toggle_action = QAction("Translation Enabled", self._context_menu)
        self._toggle_action.setCheckable(True)
        self._toggle_action.setChecked(bool(getattr(self._app_state, "is_enabled", True)))
        self._toggle_action.toggled.connect(self._on_toggle_translation)
        self._context_menu.addAction(self._toggle_action)

        mode_menu = QMenu("Mode", self._context_menu)
        self._mode_action_group = QActionGroup(mode_menu)
        self._mode_action_group.setExclusive(True)

        self._manual_mode_action = QAction("Manual", mode_menu)
        self._manual_mode_action.setCheckable(True)

        self._auto_mode_action = QAction("Auto", mode_menu)
        self._auto_mode_action.setCheckable(True)

        self._paused_mode_action = QAction("Paused", mode_menu)
        self._paused_mode_action.setCheckable(True)

        for action in (
            self._manual_mode_action,
            self._auto_mode_action,
            self._paused_mode_action,
        ):
            self._mode_action_group.addAction(action)
            mode_menu.addAction(action)

        current_mode: str = str(getattr(self._app_state, "current_mode", "manual"))
        self.update_mode_menu(current_mode)
        self._mode_action_group.triggered.connect(self._on_mode_changed)
        self._context_menu.addMenu(mode_menu)

        change_shortcut_action = QAction("Change Shortcut Key...", self._context_menu)
        change_shortcut_action.triggered.connect(self._on_change_shortcut)
        self._context_menu.addAction(change_shortcut_action)

        self._context_menu.addSeparator()

        open_dashboard_action = QAction("Open Dashboard", self._context_menu)
        open_dashboard_action.triggered.connect(self._on_open_dashboard)
        self._context_menu.addAction(open_dashboard_action)

        open_history_action = QAction("Translation History", self._context_menu)
        open_history_action.triggered.connect(self._on_open_history)
        self._context_menu.addAction(open_history_action)

        open_settings_action = QAction("Settings", self._context_menu)
        open_settings_action.triggered.connect(self._on_open_settings)
        self._context_menu.addAction(open_settings_action)

        self._context_menu.addSeparator()

        self._startup_action = QAction("Start with Windows", self._context_menu)
        self._startup_action.setCheckable(True)
        self._startup_action.setChecked(StartupService.is_in_startup())
        self._startup_action.toggled.connect(self._on_toggle_startup)
        self._context_menu.addAction(self._startup_action)

        self._context_menu.addSeparator()

        about_action = QAction("About", self._context_menu)
        about_action.triggered.connect(self._on_open_about)
        self._context_menu.addAction(about_action)

        quit_action = QAction("Quit HinglishKey", self._context_menu)
        quit_action.triggered.connect(self._on_quit)
        self._context_menu.addAction(quit_action)

        self.setContextMenu(self._context_menu)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        """Open dashboard on standard click activation events.

        Args:
            reason: Tray activation reason.
        """
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self._on_open_dashboard()

    def _on_toggle_translation(self, checked: bool) -> None:
        """Enable or disable translation runtime state.

        Args:
            checked: Enabled state.
        """
        setattr(self._app_state, "is_enabled", checked)
        self._toggle_action.setText(
            "Translation Enabled" if checked else "Translation Disabled"
        )

        if checked:
            self.stop_processing_animation()
            self.setIcon(self._active_icon)
        else:
            self.stop_processing_animation()
            self.setIcon(self._disabled_icon)

        self._update_tooltip()

    def _on_mode_changed(self, action: QAction) -> None:
        """Update runtime mode when a mode action is selected.

        Args:
            action: Triggered action.
        """
        mode: str = action.text().strip().lower()
        setattr(self._app_state, "current_mode", mode)

        if self._settings_controller is not None:
            try:
                self._settings_controller.save_single("translation_mode", mode)
            except (AttributeError, RuntimeError, ValueError) as exc:
                logger.error("Failed to persist mode change via SettingsController: %s", exc)
        else:
            try:
                self._settings.update("translation_mode", mode)
            except (KeyError, ValueError) as exc:
                logger.error("Failed to update mode in settings model: %s", exc)

        if mode == "paused":
            self._toggle_action.setChecked(False)
        elif not self._toggle_action.isChecked():
            self._toggle_action.setChecked(True)

        self._update_tooltip()

    def _on_change_shortcut(self) -> None:
        """Open shortcut dialog when available in Step 4."""
        try:
            from ui.dialogs.shortcut_dialog import ShortcutDialog
        except ImportError:
            self.show_message(
                APP_NAME,
                "Shortcut dialog coming in next build step.",
            )
            return

        parent = self._get_or_create_main_window()
        try:
            dialog = ShortcutDialog(parent)
        except TypeError:
            dialog = ShortcutDialog()

        if hasattr(dialog, "exec"):
            dialog.exec()
        elif hasattr(dialog, "show"):
            dialog.show()

    def _on_open_dashboard(self) -> None:
        """Open main window and switch to dashboard view."""
        main_window = self._get_or_create_main_window()
        main_window.switch_to_view(0)
        main_window.show()
        main_window.raise_()
        main_window.activateWindow()

    def _on_open_history(self) -> None:
        """Open main window and switch to history view."""
        main_window = self._get_or_create_main_window()
        main_window.switch_to_view(1)
        main_window.show()
        main_window.raise_()
        main_window.activateWindow()

    def _on_open_settings(self) -> None:
        """Open main window and switch to settings view."""
        main_window = self._get_or_create_main_window()
        main_window.switch_to_view(3)
        main_window.show()
        main_window.raise_()
        main_window.activateWindow()

    def _on_open_about(self) -> None:
        """Open main window and switch to about view."""
        main_window = self._get_or_create_main_window()
        main_window.switch_to_view(4)
        main_window.show()
        main_window.raise_()
        main_window.activateWindow()

    def _on_toggle_startup(self, checked: bool) -> None:
        """Enable or disable startup registration.

        Args:
            checked: Startup enabled state.
        """
        success: bool = (
            StartupService.add_to_startup()
            if checked
            else StartupService.remove_from_startup()
        )
        if success:
            msg = "HinglishKey will start with Windows." if checked else "Startup disabled."
            self.show_message(APP_NAME, msg)
        else:
            self.show_message(APP_NAME, "Unable to update startup setting.", error=True)

    def _on_quit(self) -> None:
        """Confirm and quit the application."""
        app = QApplication.instance()
        if app is None:
            return

        try:
            from ui.dialogs.confirm_dialog import ConfirmDialog
        except ImportError:
            app.quit()
            return

        parent = self._get_or_create_main_window()
        dialog: Any
        try:
            dialog = ConfirmDialog(
                "Quit HinglishKey",
                "Do you want to quit HinglishKey?",
                parent,
            )
        except TypeError:
            try:
                dialog = ConfirmDialog(parent)
            except TypeError:
                dialog = ConfirmDialog()

        confirmed: bool = False
        if hasattr(dialog, "exec"):
            result = dialog.exec()
            if result == QDialog.DialogCode.Accepted:
                confirmed = True

        if hasattr(dialog, "confirmed"):
            confirmed = bool(getattr(dialog, "confirmed"))
        if hasattr(dialog, "is_confirmed") and callable(getattr(dialog, "is_confirmed")):
            confirmed = bool(dialog.is_confirmed())

        if confirmed:
            app.quit()

    def start_processing_animation(self) -> None:
        """Start tray icon processing animation."""
        self._animation_frame = 0
        if not self._animation_timer.isActive():
            self._animation_timer.start()

    def stop_processing_animation(self) -> None:
        """Stop tray icon processing animation and restore current base icon."""
        self._animation_timer.stop()
        if bool(getattr(self._app_state, "is_enabled", True)):
            self.setIcon(self._active_icon)
        else:
            self.setIcon(self._disabled_icon)

    def show_success_indicator(self) -> None:
        """Show temporary success decorated tray icon."""
        self.stop_processing_animation()
        success_icon = self._build_success_icon(self._active_icon)
        self.setIcon(success_icon)
        QTimer.singleShot(1500, self._restore_icon_after_success)

    def show_message(self, title: str, message: str, error: bool = False) -> None:
        """Show tray balloon message.

        Args:
            title: Notification title.
            message: Notification message body.
            error: Whether to show critical icon.
        """
        icon = (
            QSystemTrayIcon.MessageIcon.Critical
            if error
            else QSystemTrayIcon.MessageIcon.Information
        )
        self.showMessage(title, message, icon, 3000)

    def set_error_state(self, message: str) -> None:
        """Set tray icon to error appearance and notify user.

        Args:
            message: Error message text.
        """
        self.stop_processing_animation()
        self.setIcon(self._error_icon)
        self.setToolTip(f"{APP_NAME} v{APP_VERSION} | Error: {message}")
        self.show_message(APP_NAME, message, error=True)

    def update_mode_menu(self, mode: str) -> None:
        """Check mode submenu action corresponding to mode key.

        Args:
            mode: Mode key.
        """
        normalized_mode: str = mode.strip().lower()
        if normalized_mode == "auto":
            self._auto_mode_action.setChecked(True)
        elif normalized_mode == "paused":
            self._paused_mode_action.setChecked(True)
        else:
            self._manual_mode_action.setChecked(True)

    def _advance_animation_frame(self) -> None:
        """Advance to the next processing frame icon."""
        self.setIcon(self._processing_frames[self._animation_frame % 8])
        self._animation_frame += 1

    def _get_or_create_main_window(self) -> Any:
        """Return existing main window or create it on demand.

        Returns:
            Any: Main window instance.
        """
        if self._main_window is not None:
            return self._main_window

        from ui.main_window import MainWindow

        self._main_window = MainWindow(
            history_controller=self._history_controller,
            settings_controller=self._settings_controller,
            translation_controller=self._translation_controller,
            phrasebook_controller=self._phrasebook_controller,
            app_state=self._app_state,
        )
        if hasattr(self._main_window, "set_tray_icon"):
            self._main_window.set_tray_icon(self)
        return self._main_window

    def _resolve_dependencies(
        self,
        app_state: object | None,
        history_controller: HistoryController | None,
        settings: SettingsModel | None,
    ) -> None:
        """Resolve runtime references from direct args or app container.

        Args:
            app_state: Direct app state or app container object.
            history_controller: History controller instance.
            settings: Settings model instance.
        """
        settings_model: SettingsModel = settings or SettingsModel.get_instance()

        if app_state is not None and hasattr(app_state, "_history_controller"):
            self._app_runtime = app_state
            self._history_controller = getattr(
                app_state,
                "_history_controller",
                history_controller,
            )
            self._settings_controller = getattr(app_state, "_settings_controller", None)
            self._translation_controller = getattr(
                app_state,
                "_translation_controller",
                None,
            )
            self._phrasebook_controller = getattr(app_state, "_phrasebook_controller", None)
            self._settings = getattr(app_state, "_settings", settings_model)
            try:
                from app.application import AppState

                self._app_state = AppState.get_instance()
            except (ImportError, AttributeError):
                self._app_state = app_state
            return

        self._history_controller = history_controller
        self._settings = settings_model
        if app_state is not None:
            self._app_state = app_state
        else:
            try:
                from app.application import AppState

                self._app_state = AppState.get_instance()
            except (ImportError, AttributeError):
                self._app_state = type("StateProxy", (), {})()
                setattr(self._app_state, "is_enabled", True)
                setattr(self._app_state, "is_processing", False)
                setattr(self._app_state, "is_online", True)
                setattr(self._app_state, "current_mode", "manual")

    def _connect_runtime_signals(self) -> None:
        """Bind translation controller signals to tray notifications if available."""
        if self._translation_controller is None:
            return

        try:
            self._translation_controller.translation_started.connect(
                self.start_processing_animation
            )
            self._translation_controller.translation_complete.connect(
                self._on_translation_complete_event
            )
            self._translation_controller.translation_failed.connect(
                self._on_translation_failed_event
            )
            self._translation_controller.translation_skipped.connect(
                self._on_translation_skipped_event
            )
        except (AttributeError, RuntimeError) as exc:
            logger.debug("Unable to connect tray runtime signals: %s", exc)

    def _on_translation_complete_event(
        self,
        hinglish: str,
        english: str,
        latency_ms: float,
    ) -> None:
        """Handle translation complete event with success icon and balloon.

        Args:
            hinglish: Source text.
            english: Target text.
            latency_ms: Translation latency.
        """
        _ = hinglish
        _ = latency_ms
        self.show_success_indicator()
        self.show_message(APP_NAME, f"Translated: {english[:72]}")

    def _on_translation_failed_event(self, error_message: str) -> None:
        """Handle translation failed event.

        Args:
            error_message: Error message.
        """
        self.set_error_state(error_message)

    def _on_translation_skipped_event(self, reason: str) -> None:
        """Handle translation skipped event.

        Args:
            reason: Skip reason label.
        """
        self.stop_processing_animation()
        self.show_message(APP_NAME, f"Translation skipped: {reason}")

    def _update_tooltip(self) -> None:
        """Refresh tray tooltip with mode, state, and connectivity text."""
        enabled_text = (
            "Active" if bool(getattr(self._app_state, "is_enabled", True)) else "Disabled"
        )
        mode = str(getattr(self._app_state, "current_mode", "manual")).capitalize()
        online = "Online" if self._is_online else "Offline"
        self.setToolTip(
            f"{APP_NAME} v{APP_VERSION} | {enabled_text} | {mode} | {online}"
        )

    def _restore_icon_after_success(self) -> None:
        """Restore tray icon after temporary success indicator."""
        if bool(getattr(self._app_state, "is_enabled", True)):
            self.setIcon(self._active_icon)
        else:
            self.setIcon(self._disabled_icon)

    def _build_success_icon(self, base_icon: QIcon) -> QIcon:
        """Overlay a green success dot on a base icon.

        Args:
            base_icon: Base tray icon.

        Returns:
            QIcon: Decorated success icon.
        """
        pixmap = base_icon.pixmap(32, 32)
        if pixmap.isNull():
            pixmap = self._active_icon.pixmap(32, 32)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#2ECC71"))
        painter.drawEllipse(QRectF(22, 22, 8, 8))
        painter.end()

        return QIcon(pixmap)

    def update_connectivity_status(self, is_online: bool) -> None:
        """Update connectivity flag used in tooltip and status.

        Args:
            is_online: Connectivity state.
        """
        self._is_online = is_online
        self._update_tooltip()

    def apply_theme(self, theme_name: str) -> None:
        """Handle external theme update requests.

        Args:
            theme_name: Theme identifier.
        """
        _ = theme_name
        self._update_tooltip()
