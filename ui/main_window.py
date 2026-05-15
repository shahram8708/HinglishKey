"""Main application window container with sidebar and lazy loaded views."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QCloseEvent, QFont, QIcon, QKeyEvent, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QWidget,
)

from controllers.history_controller import HistoryController
from controllers.phrasebook_controller import PhrasebookController
from controllers.settings_controller import SettingsController
from controllers.translation_controller import TranslationController
from ui.components.sidebar import Sidebar
from ui.components.status_bar import AppStatusBar
from ui.styles.theme_manager import get_theme_manager
from utils.constants import APP_NAME, TRAY_ICON_ACTIVE

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Primary desktop window containing navigation and content stack."""

    def __init__(
        self,
        history_controller: HistoryController | TranslationController | None,
        settings_controller: SettingsController | HistoryController | None,
        translation_controller: TranslationController | SettingsController | None,
        phrasebook_controller: PhrasebookController | None = None,
        app_state: object | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize main window and defer heavy view loading.

        Args:
            history_controller: History controller or legacy first argument.
            settings_controller: Settings controller or legacy second argument.
            translation_controller: Translation controller or legacy third argument.
            phrasebook_controller: Phrasebook controller.
            app_state: Runtime app state object.
            parent: Optional parent widget.
        """
        super().__init__(parent)

        self._tray_icon: Any | None = None

        normalized = self._normalize_constructor_args(
            history_controller,
            settings_controller,
            translation_controller,
            phrasebook_controller,
            app_state,
        )
        self._history_controller = normalized[0]
        self._settings_controller = normalized[1]
        self._translation_controller = normalized[2]
        self._phrasebook_controller = normalized[3]
        self._app_state = normalized[4]

        self.setWindowTitle(f"{APP_NAME} - Hinglish to English Translator")
        self.setMinimumSize(960, 620)
        self.resize(1120, 700)
        self.setWindowIcon(self._load_window_icon(TRAY_ICON_ACTIVE, "#4A9FFF"))
        self._center_on_primary_screen()

        self._views_initialized: bool = False
        self._initialized_views: dict[int, bool] = {index: False for index in range(5)}

        self._init_ui()
        self._connect_signals()

        theme_name = "dark"
        if self._settings_controller is not None:
            try:
                current_settings = self._settings_controller.get_current()
                theme_name = str(current_settings.get("theme", "dark"))
            except (AttributeError, RuntimeError, ValueError):
                theme_name = "dark"
        get_theme_manager().apply(theme_name)

    def _init_ui(self) -> None:
        """Build static main window layout and placeholder stack pages."""
        central_widget = QWidget(self)
        central_widget.setAccessibleName("Main window content")
        self.setCentralWidget(central_widget)

        layout = QHBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._sidebar = Sidebar(self)
        layout.addWidget(self._sidebar)

        separator = QFrame(self)
        separator.setFrameShape(QFrame.Shape.VLine)
        separator.setStyleSheet("background-color: #2A3A50; border: none; min-width: 1px;")
        separator.setFixedWidth(1)
        layout.addWidget(separator)

        self._stack = QStackedWidget(self)
        self._stack.setAccessibleName("Main view stack")
        layout.addWidget(self._stack, 1)

        for index in range(5):
            placeholder = self._create_placeholder_view(index)
            self._stack.addWidget(placeholder)

        self._stack.setCurrentIndex(0)

        self._status_bar = AppStatusBar(self)
        self.setStatusBar(self._status_bar)

    def _connect_signals(self) -> None:
        """Connect window level signals to controllers and widgets."""
        self._sidebar.view_changed.connect(self.switch_to_view)

        if self._translation_controller is not None:
            try:
                self._translation_controller.translation_complete.connect(
                    self._on_translation_complete
                )
                self._translation_controller.translation_started.connect(
                    lambda: self._status_bar.set_processing(True)
                )
            except (AttributeError, RuntimeError) as exc:
                logger.debug("Failed wiring translation controller signals: %s", exc)

        if self._history_controller is not None:
            try:
                self._history_controller.history_updated.connect(self._on_history_updated)
            except (AttributeError, RuntimeError) as exc:
                logger.debug("Failed wiring history controller signal: %s", exc)

        if self._settings_controller is not None:
            try:
                self._settings_controller.theme_changed.connect(self._on_theme_changed)
                self._settings_controller.mode_changed.connect(self._status_bar.update_mode)
            except (AttributeError, RuntimeError) as exc:
                logger.debug("Failed wiring settings controller signals: %s", exc)

        mode = str(getattr(self._app_state, "current_mode", "manual"))
        self._status_bar.update_mode(mode)
        self._status_bar.update_online_status(bool(getattr(self._app_state, "is_online", True)))

    def switch_to_view(self, index: int) -> None:
        """Show selected view and initialize it lazily on first access.

        Args:
            index: Target stack index.
        """
        if index < 0 or index > 4:
            logger.warning("Attempted to switch to invalid view index: %s", index)
            return

        current_index = self._stack.currentIndex()
        if current_index == 3 and index != 3 and self._settings_has_unsaved_changes():
            if not self._confirm_settings_switch():
                return

        if not self._initialized_views.get(index, False):
            self._initialize_view(index)

        self._stack.setCurrentIndex(index)
        self._sidebar.set_active_view(index)
        self._status_bar.set_processing(False)
        logger.info("Switched main window view to index %s", index)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Hide window instead of closing and destroying runtime state.

        Args:
            event: Qt close event.
        """
        event.ignore()
        self.hide()

        message = (
            "HinglishKey is still running in the background. "
            "Right click the tray icon to open it again."
        )
        if self._tray_icon is not None and hasattr(self._tray_icon, "show_message"):
            self._tray_icon.show_message(APP_NAME, message)

    def show_and_raise(self) -> None:
        """Show window and ensure it is focused above other windows."""
        self.show()
        self.raise_()
        self.activateWindow()
        if self._stack.currentIndex() == -1:
            self.switch_to_view(0)

    def _on_translation_complete(self, hinglish: str, english: str, latency_ms: float) -> None:
        """Update status and dashboard widgets after translation completes.

        Args:
            hinglish: Source text.
            english: Translated text.
            latency_ms: Translation latency.
        """
        _ = hinglish
        _ = english
        _ = latency_ms

        self._status_bar.set_processing(False)
        self._status_bar.update_last_translation(datetime.now())

        today_count: int = 0
        if self._history_controller is not None:
            try:
                today_count = int(self._history_controller.get_stats().get("today", 0))
            except (AttributeError, TypeError, ValueError) as exc:
                logger.debug("Unable to refresh today count: %s", exc)
        self._status_bar.update_today_count(today_count)

        if self._initialized_views.get(0, False) and self._stack.currentIndex() == 0:
            dashboard_view = self._stack.widget(0)
            if hasattr(dashboard_view, "refresh_recent_translations"):
                dashboard_view.refresh_recent_translations()
            if hasattr(dashboard_view, "update_stats"):
                dashboard_view.update_stats()

    def _on_theme_changed(self, theme_name: str) -> None:
        """Apply a new global theme.

        Args:
            theme_name: Theme key.
        """
        get_theme_manager().apply(theme_name)

        style = self.style()
        if style is not None:
            style.unpolish(self)
            style.polish(self)
        self.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Handle keyboard shortcuts for window hide behavior.

        Args:
            event: Key event.
        """
        if event.key() == Qt.Key.Key_Escape and self.isVisible():
            self.hide()
            event.accept()
            return

        if (
            event.key() == Qt.Key.Key_W
            and bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        ):
            self.hide()
            event.accept()
            return

        super().keyPressEvent(event)

    def set_tray_icon(self, tray_icon: Any) -> None:
        """Attach tray icon reference for close notifications.

        Args:
            tray_icon: Tray icon instance.
        """
        self._tray_icon = tray_icon

    def _center_on_primary_screen(self) -> None:
        """Center the window on the primary screen work area."""
        app = QApplication.instance()
        if app is None:
            return

        screen = app.primaryScreen()
        if screen is None:
            return

        available = screen.availableGeometry()
        x_pos = available.x() + (available.width() - self.width()) // 2
        y_pos = available.y() + (available.height() - self.height()) // 2
        self.move(x_pos, y_pos)

    def _initialize_view(self, index: int) -> None:
        """Create and insert one real view widget at stack index.

        Args:
            index: View index to initialize.
        """
        fallback_widget = QLabel(
            "This view is being built and will be available in the next step.",
            self,
        )
        fallback_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        fallback_widget.setProperty("role", "muted")

        view_widget: QWidget = fallback_widget

        try:
            if index == 0:
                from ui.views.dashboard_view import DashboardView

                view_widget = self._instantiate_view(
                    DashboardView,
                    [
                        (
                            self._translation_controller,
                            self._history_controller,
                            self._settings_controller,
                            self,
                        ),
                        (
                            self._translation_controller,
                            self._history_controller,
                            self._settings_controller,
                        ),
                        (self,),
                        (),
                    ],
                    fallback_widget,
                )
            elif index == 1:
                from ui.views.history_view import HistoryView

                view_widget = self._instantiate_view(
                    HistoryView,
                    [(self._history_controller, self), (self._history_controller,), (self,), ()],
                    fallback_widget,
                )
            elif index == 2:
                from ui.views.phrasebook_view import PhrasebookView

                view_widget = self._instantiate_view(
                    PhrasebookView,
                    [
                        (
                            self._phrasebook_controller,
                            self._history_controller,
                            self,
                        ),
                        (self._phrasebook_controller, self._history_controller),
                        (self,),
                        (),
                    ],
                    fallback_widget,
                )
            elif index == 3:
                from ui.views.settings_view import SettingsView

                view_widget = self._instantiate_view(
                    SettingsView,
                    [
                        (self._settings_controller, self),
                        (self._settings_controller,),
                        (self,),
                        (),
                    ],
                    fallback_widget,
                )
            elif index == 4:
                from ui.views.about_view import AboutView

                view_widget = self._instantiate_view(
                    AboutView,
                    [(self,), ()],
                    fallback_widget,
                )
        except ImportError as exc:
            logger.info("Deferred view import unavailable for index %s: %s", index, exc)

        existing_widget = self._stack.widget(index)
        self._stack.removeWidget(existing_widget)
        existing_widget.deleteLater()
        self._stack.insertWidget(index, view_widget)
        self._initialized_views[index] = True

    def _on_history_updated(self) -> None:
        """Refresh history and dashboard views after history changes."""
        if self._initialized_views.get(1, False):
            history_view = self._stack.widget(1)
            if hasattr(history_view, "refresh"):
                history_view.refresh()
            elif hasattr(history_view, "refresh_data"):
                history_view.refresh_data()

        if self._initialized_views.get(0, False):
            dashboard_view = self._stack.widget(0)
            if hasattr(dashboard_view, "refresh_recent_translations"):
                dashboard_view.refresh_recent_translations()

    def _settings_has_unsaved_changes(self) -> bool:
        """Detect unsaved changes in settings view when leaving index 3.

        Returns:
            bool: True when pending settings differ from persisted settings.
        """
        if not self._initialized_views.get(3, False):
            return False
        if self._settings_controller is None:
            return False

        settings_view = self._stack.widget(3)
        if settings_view is None:
            return False

        if hasattr(settings_view, "has_unsaved_changes"):
            try:
                return bool(settings_view.has_unsaved_changes())
            except (RuntimeError, ValueError, TypeError):
                pass

        pending: dict[str, Any] | None = None
        if hasattr(settings_view, "get_pending_settings"):
            try:
                pending = settings_view.get_pending_settings()
            except (RuntimeError, ValueError, TypeError):
                pending = None
        elif hasattr(settings_view, "pending_settings"):
            candidate = getattr(settings_view, "pending_settings")
            if callable(candidate):
                try:
                    pending = candidate()
                except (RuntimeError, ValueError, TypeError):
                    pending = None
            elif isinstance(candidate, dict):
                pending = candidate

        if pending is None:
            return False

        try:
            current = self._settings_controller.get_current()
        except (AttributeError, RuntimeError, ValueError):
            return False

        normalized_current = {str(key): str(value) for key, value in current.items()}
        normalized_pending = {str(key): str(value) for key, value in pending.items()}
        return normalized_current != normalized_pending

    def _confirm_settings_switch(self) -> bool:
        """Ask the user whether to save, discard, or cancel pending settings.

        Returns:
            bool: True when navigation should proceed.
        """
        try:
            from ui.dialogs.confirm_dialog import ConfirmDialog
        except ImportError:
            return self._confirm_with_message_box()

        settings_view = self._stack.widget(3)
        try:
            dialog = ConfirmDialog(
                "Unsaved Changes",
                "You have unsaved settings. Save changes before leaving?",
                self,
            )
        except TypeError:
            try:
                dialog = ConfirmDialog(self)
            except TypeError:
                return self._confirm_with_message_box()

        if hasattr(dialog, "exec"):
            result = dialog.exec()
            if result == QDialog.DialogCode.Accepted:
                self._save_settings_view_if_available(settings_view)
                return True

        if hasattr(dialog, "selected_action"):
            action = str(getattr(dialog, "selected_action"))
            if action == "save":
                self._save_settings_view_if_available(settings_view)
                return True
            if action == "discard":
                return True
            return False

        return self._confirm_with_message_box()

    def _confirm_with_message_box(self) -> bool:
        """Fallback settings switch confirmation dialog using QMessageBox.

        Returns:
            bool: True when navigation should continue.
        """
        settings_view = self._stack.widget(3)

        box = QMessageBox(self)
        box.setWindowTitle("Unsaved Changes")
        box.setText("You have unsaved settings. Save changes before leaving?")
        box.setIcon(QMessageBox.Icon.Question)

        save_button = box.addButton("Save", QMessageBox.ButtonRole.AcceptRole)
        discard_button = box.addButton("Discard", QMessageBox.ButtonRole.DestructiveRole)
        cancel_button = box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)

        box.setDefaultButton(save_button)
        box.exec()

        clicked = box.clickedButton()
        if clicked == save_button:
            self._save_settings_view_if_available(settings_view)
            return True
        if clicked == discard_button:
            return True
        if clicked == cancel_button:
            return False
        return False

    def _save_settings_view_if_available(self, settings_view: QWidget | None) -> None:
        """Request save from settings view when method is available.

        Args:
            settings_view: Settings view widget.
        """
        if settings_view is None:
            return
        if hasattr(settings_view, "save_changes"):
            settings_view.save_changes()
        elif hasattr(settings_view, "save"):
            settings_view.save()

    def _create_placeholder_view(self, index: int) -> QWidget:
        """Create placeholder widget used before lazy view initialization.

        Args:
            index: Stack index.

        Returns:
            QWidget: Placeholder page.
        """
        placeholder = QWidget(self)
        layout = QHBoxLayout(placeholder)
        layout.setContentsMargins(24, 24, 24, 24)

        label = QLabel("", placeholder)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setProperty("role", "muted")
        label.setText(
            "Dashboard loading..."
            if index == 0
            else "View loading..."
        )
        layout.addWidget(label)
        return placeholder

    def _instantiate_view(
        self,
        view_cls: type,
        candidates: list[tuple[Any, ...]],
        fallback_widget: QWidget,
    ) -> QWidget:
        """Instantiate a view using candidate constructor signatures.

        Args:
            view_cls: Target view class.
            candidates: Candidate argument tuples.
            fallback_widget: Fallback widget if all attempts fail.

        Returns:
            QWidget: Instantiated view or fallback.
        """
        for args in candidates:
            try:
                instance = view_cls(*args)
                if isinstance(instance, QWidget):
                    return instance
            except TypeError:
                continue
            except RuntimeError as exc:
                logger.error("Failed to initialize %s view: %s", view_cls.__name__, exc)
                break
        return fallback_widget

    def _load_window_icon(self, icon_path: str, fallback_color: str) -> QIcon:
        """Load window icon from file or create painter based fallback.

        Args:
            icon_path: Preferred icon path.
            fallback_color: Fallback icon accent color.

        Returns:
            QIcon: Window icon.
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

    def _normalize_constructor_args(
        self,
        history_controller: HistoryController | TranslationController | None,
        settings_controller: SettingsController | HistoryController | None,
        translation_controller: TranslationController | SettingsController | None,
        phrasebook_controller: PhrasebookController | None,
        app_state: object | None,
    ) -> tuple[
        HistoryController | None,
        SettingsController | None,
        TranslationController | None,
        PhrasebookController | None,
        object,
    ]:
        """Normalize constructor arguments for backward compatibility.

        Args:
            history_controller: Provided first argument.
            settings_controller: Provided second argument.
            translation_controller: Provided third argument.
            phrasebook_controller: Phrasebook controller.
            app_state: Optional runtime state.

        Returns:
            tuple: Normalized controllers and app state object.
        """
        hist = history_controller
        sett = settings_controller
        trans = translation_controller

        if (
            hist is not None
            and hasattr(hist, "translation_started")
            and sett is not None
            and hasattr(sett, "get_recent")
            and trans is not None
            and hasattr(trans, "get_current")
        ):
            trans = history_controller
            hist = settings_controller
            sett = translation_controller

        normalized_history = hist if isinstance(hist, HistoryController) else None
        normalized_settings = sett if isinstance(sett, SettingsController) else None
        normalized_translation = (
            trans if isinstance(trans, TranslationController) else None
        )
        normalized_phrasebook = (
            phrasebook_controller
            if isinstance(phrasebook_controller, PhrasebookController)
            else None
        )

        if app_state is not None:
            normalized_state: object = app_state
        else:
            try:
                from app.application import AppState

                normalized_state = AppState.get_instance()
            except (ImportError, AttributeError):
                normalized_state = type("StateProxy", (), {})()
                setattr(normalized_state, "is_enabled", True)
                setattr(normalized_state, "is_processing", False)
                setattr(normalized_state, "is_online", True)
                setattr(normalized_state, "current_mode", "manual")

        return (
            normalized_history,
            normalized_settings,
            normalized_translation,
            normalized_phrasebook,
            normalized_state,
        )
