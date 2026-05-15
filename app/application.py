"""Root application composition and runtime orchestration."""

from __future__ import annotations

import logging
import sys
import threading
import urllib.error
import urllib.request
from typing import Any, ClassVar

from dotenv import load_dotenv
from PyQt6.QtCore import QObject, QT_VERSION_STR, QTimer, pyqtSlot
from PyQt6.QtWidgets import QApplication, QMessageBox

from controllers.history_controller import HistoryController
from controllers.phrasebook_controller import PhrasebookController
from controllers.settings_controller import SettingsController
from controllers.translation_controller import TranslationController
from core.exceptions import DatabaseError, HotkeyConflictError, StartupError
from core.hinglish_detector import HinglishDetector
from core.hotkey_manager import HotkeyManager
from core.text_capture import TextCapture
from core.translation_cache import TranslationCache
from core.translator import ActiveTranslator
from database.db_manager import DatabaseManager
from database.repositories.cache_repo import CacheRepository
from database.repositories.error_repo import ErrorRepository
from database.repositories.settings_repo import SettingsRepository
from database.repositories.translation_repo import TranslationRepository
from models.settings_model import SettingsModel
from services.clipboard_service import ClipboardService
from services.grammar_service import GrammarCorrectionService
from services.startup_service import StartupService
from ui.styles.theme_manager import get_theme_manager
from utils.constants import (
    APP_NAME,
    APP_VERSION,
    CONNECTIVITY_CHECK_INTERVAL_MS,
    CONNECTIVITY_CHECK_URLS,
    CONNECTIVITY_FAILURE_THRESHOLD,
    CONNECTIVITY_PROBE_TIMEOUT_SECONDS,
)
from utils.logger import setup_logging

logger = logging.getLogger(__name__)


class AppState:
    """Global runtime state singleton for app mode and availability flags."""

    _instance: ClassVar["AppState | None"] = None
    _lock: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self) -> None:
        """Initialize default runtime state flags."""
        self.is_enabled: bool = True
        self.is_processing: bool = False
        self.is_online: bool = True
        self.current_mode: str = "manual"

    @classmethod
    def get_instance(cls) -> "AppState":
        """Return singleton app state instance.

        Returns:
            AppState: Global state instance.
        """
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Reset singleton state instance for tests."""
        with cls._lock:
            cls._instance = None


class HinglishKeyApp(QObject):
    """Compose and wire all HinglishKey runtime components."""

    def __init__(self, qt_app: QApplication) -> None:
        """Initialize application services, controllers, and runtime wiring.

        Args:
            qt_app: Active QApplication instance.

        Raises:
            StartupError: If critical startup initialization fails.
        """
        load_dotenv()
        super().__init__()

        self._qt_app: QApplication = qt_app
        self._tray_icon: Any | None = None
        self._main_window: Any | None = None
        self._onboarding_dialog: Any | None = None
        self._started: bool = False
        self._shutting_down: bool = False
        self._cache_entries_loaded: int = 0
        self._lexicon_size: int = 0
        self._pending_hotkey_conflicts: list[str] = []
        self._connectivity_failure_streak: int = 0

        setup_logging()
        self._log = logging.getLogger(__name__)
        self._log.info(
            "Starting %s v%s on Python %s",
            APP_NAME,
            APP_VERSION,
            sys.version.split()[0],
        )

        try:
            self._db: DatabaseManager = DatabaseManager()
        except DatabaseError as exc:
            self._log.critical("Database initialization failed: %s", exc)
            QMessageBox.critical(
                None,
                f"{APP_NAME} Startup Error",
                "Failed to initialize the local database.",
            )
            raise StartupError("Failed to initialize database.", str(exc)) from exc

        settings_repo: SettingsRepository = SettingsRepository(self._db)
        settings_data: dict[str, str] = settings_repo.get_all()
        SettingsModel.get_instance().load_from_dict(settings_data)
        self._settings: SettingsModel = SettingsModel.get_instance()

        setup_logging(self._settings.log_level, self._settings.debug_logging)
        self._log = logging.getLogger(__name__)

        self._translation_cache: TranslationCache = TranslationCache()
        self._cache_entries_loaded = self._translation_cache.load_from_db(
            CacheRepository(self._db)
        )
        self._log.info("Loaded %d cached translations", self._cache_entries_loaded)

        self._hinglish_detector: HinglishDetector = HinglishDetector()
        self._lexicon_size = len(self._hinglish_detector._lexicon)
        self._log.info("Loaded Hinglish lexicon with %d words", self._lexicon_size)

        self._grammar_service: GrammarCorrectionService = GrammarCorrectionService()
        self._clipboard_service: ClipboardService = ClipboardService()

        self._active_translator: ActiveTranslator = ActiveTranslator()
        self._active_translator.switch_engine(
            self._settings.translation_engine,
            self._settings,
        )

        self._text_capture: TextCapture = TextCapture(self._settings)

        try:
            self._hotkey_manager: HotkeyManager = HotkeyManager(
                self._settings.primary_shortcut,
                self._settings.secondary_shortcut,
                self._settings.show_window_shortcut,
                self._settings.auto_mode_triggers,
            )
        except HotkeyConflictError as exc:
            self._log.warning("Hotkey conflict at startup: %s", exc)
            self._pending_hotkey_conflicts.append(self._settings.primary_shortcut)
            self._hotkey_manager = HotkeyManager()

        self._translation_repo: TranslationRepository = TranslationRepository(self._db)
        self._error_repo: ErrorRepository = ErrorRepository(self._db)

        self._translation_controller: TranslationController = TranslationController(
            self._settings,
            self._db,
            self._translation_cache,
            self._text_capture,
            self._hinglish_detector,
            self._active_translator,
            self._clipboard_service,
            self._grammar_service,
        )
        self._history_controller: HistoryController = HistoryController(self._db)
        self._settings_controller: SettingsController = SettingsController(
            self._db,
            self._settings,
            self._hotkey_manager,
            StartupService,
        )
        self._phrasebook_controller: PhrasebookController = PhrasebookController(self._db)

        self._app_state: AppState = AppState.get_instance()
        self._app_state.current_mode = self._settings.translation_mode
        self._app_state.is_enabled = self._settings.translation_mode != "paused"
        self._app_state.is_processing = False

        StartupService.sync_with_settings(self._settings)

        self._connectivity_timer: QTimer = QTimer(self)
        self._connectivity_timer.timeout.connect(self._check_connectivity)
        self._connectivity_timer.start(CONNECTIVITY_CHECK_INTERVAL_MS)

        self.start()

    def start(self) -> None:
        """Create tray and windows, then wire all runtime signals."""
        if self._started:
            return
        self._started = True

        from ui.tray_icon import TrayIcon

        self._tray_icon = TrayIcon(
            AppState.get_instance(),
            self._history_controller,
            self._settings,
        )

        self._hotkey_manager.shortcut_pressed.connect(
            self._translation_controller.on_shortcut_pressed
        )
        self._hotkey_manager.auto_trigger_pressed.connect(
            self._translation_controller.on_auto_trigger_pressed
        )
        self._hotkey_manager.show_window_pressed.connect(
            self._on_show_window_hotkey
        )
        self._hotkey_manager.shortcut_conflict_detected.connect(
            lambda shortcut: self._tray_icon.show_message(
                "Shortcut Conflict",
                f"Could not register {shortcut}. Using fallback.",
                error=True,
            )
        )
        self._hotkey_manager.hotkey_registered.connect(
            lambda shortcut: self._log.info("Hotkey registered: %s", shortcut)
        )

        self._translation_controller.translation_started.connect(
            self._tray_icon.start_processing_animation
        )
        self._translation_controller.translation_started.connect(
            lambda: setattr(AppState.get_instance(), "is_processing", True)
        )
        self._translation_controller.translation_complete.connect(
            self._on_translation_complete
        )
        self._translation_controller.translation_failed.connect(self._on_translation_failed)
        self._translation_controller.translation_skipped.connect(
            lambda reason: self._log.debug("Translation skipped: %s", reason)
        )

        self._settings_controller.settings_saved.connect(
            lambda payload: self._log.info("Settings saved (%d keys)", len(payload))
        )
        self._settings_controller.settings_saved.connect(self._on_settings_saved)
        self._settings_controller.engine_changed.connect(
            self._translation_controller.update_engine
        )
        self._settings_controller.mode_changed.connect(self._on_mode_changed)
        self._settings_controller.theme_changed.connect(
            lambda theme: get_theme_manager().apply(theme)
        )
        self._history_controller.history_updated.connect(
            lambda: self._log.debug("History updated")
        )
        self._phrasebook_controller.phrasebook_updated.connect(
            lambda: self._log.debug("Phrasebook updated")
        )

        from ui.main_window import MainWindow

        self._main_window = MainWindow(
            self._history_controller,
            self._settings_controller,
            self._translation_controller,
            self._phrasebook_controller,
        )
        self._tray_icon._main_window = self._main_window
        if hasattr(self._main_window, "set_tray_icon"):
            self._main_window.set_tray_icon(self._tray_icon)

        get_theme_manager().apply(self._settings.theme, QApplication.instance())

        if not self._settings.onboarding_complete:
            from ui.dialogs.onboarding_dialog import OnboardingDialog

            self._onboarding_dialog = OnboardingDialog(
                self._translation_controller,
                self._settings_controller,
                self._main_window,
            )
            self._onboarding_dialog.show()

        if self._settings.show_window_on_startup:
            self._main_window.show_and_raise()

        self._hotkey_manager.set_auto_mode_enabled(
            AppState.get_instance().current_mode == "auto"
        )

        if self._pending_hotkey_conflicts:
            for shortcut in self._pending_hotkey_conflicts:
                self._tray_icon.show_message(
                    "Shortcut Conflict",
                    f"Could not register {shortcut}. Using fallback.",
                    error=True,
                )

        app_instance: QApplication | None = QApplication.instance()
        if app_instance is not None:
            app_instance.aboutToQuit.connect(self.shutdown)

        self._check_connectivity()

        self._log.info(
            "Startup complete: version=%s qt=%s db=%s cache=%d lexicon=%d",
            APP_VERSION,
            QT_VERSION_STR,
            self._db.db_path,
            self._cache_entries_loaded,
            self._lexicon_size,
        )

    @pyqtSlot()
    def _check_connectivity(self) -> None:
        """Check internet connectivity and update shared app state."""
        app_state: AppState = AppState.get_instance()
        was_online: bool = app_state.is_online
        is_online: bool = any(self._probe_connectivity_url(url) for url in CONNECTIVITY_CHECK_URLS)

        if is_online:
            self._connectivity_failure_streak = 0
            effective_online: bool = True
        else:
            self._connectivity_failure_streak += 1
            effective_online = self._connectivity_failure_streak < CONNECTIVITY_FAILURE_THRESHOLD

        app_state.is_online = effective_online

        if self._tray_icon is not None and hasattr(self._tray_icon, "update_connectivity_status"):
            self._tray_icon.update_connectivity_status(effective_online)

        if was_online != effective_online:
            if effective_online:
                self._log.info("Connectivity restored")
                if self._tray_icon is not None:
                    self._tray_icon.show_message(
                        "Connection Restored",
                        "Internet connectivity restored.",
                    )
            else:
                self._log.warning("Connectivity lost")
                if self._tray_icon is not None:
                    self._tray_icon.show_message(
                        "Connection Lost",
                        "Internet connectivity lost. Translation may fail.",
                        error=True,
                    )

    def _probe_connectivity_url(self, url: str) -> bool:
        """Return True when a quick probe endpoint is reachable."""
        try:
            with urllib.request.urlopen(url, timeout=CONNECTIVITY_PROBE_TIMEOUT_SECONDS):
                return True
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            return False

    @pyqtSlot()
    def _on_show_window_hotkey(self) -> None:
        """Show and raise the main window when the show window hotkey is pressed."""
        if self._main_window is None:
            return
        if self._main_window.isMinimized():
            self._main_window.showNormal()
        else:
            self._main_window.show()
        self._main_window.raise_()
        self._main_window.activateWindow()

    @pyqtSlot(str, str, float)
    def _on_translation_complete(
        self,
        hinglish: str,
        english: str,
        latency_ms: float,
    ) -> None:
        """Handle successful translation completion.

        Args:
            hinglish: Source Hinglish text.
            english: Translated English text.
            latency_ms: Translation latency in milliseconds.
        """
        _ = hinglish
        _ = english

        AppState.get_instance().is_processing = False
        if self._tray_icon is not None:
            self._tray_icon.stop_processing_animation()
            self._tray_icon.show_success_indicator()

        self._log.info(
            "Translated in %.0fms via %s",
            latency_ms,
            self._active_translator.current_engine_name(),
        )

    @pyqtSlot(str)
    def _on_translation_failed(self, error_message: str) -> None:
        """Handle translation failure and notify user.

        Args:
            error_message: Failure reason text.
        """
        AppState.get_instance().is_processing = False
        if self._tray_icon is not None:
            self._tray_icon.stop_processing_animation()
            self._tray_icon.show_message("Translation Failed", error_message, error=True)

        self._log.error("Translation failed: %s", error_message)

    @pyqtSlot(str)
    def _on_mode_changed(self, new_mode: str) -> None:
        """Apply runtime behavior changes for selected translation mode.

        Args:
            new_mode: New mode identifier.
        """
        app_state: AppState = AppState.get_instance()
        app_state.current_mode = new_mode
        app_state.is_enabled = new_mode != "paused"

        if new_mode == "paused":
            self._hotkey_manager.pause()
        elif new_mode in ("manual", "auto"):
            self._hotkey_manager.resume()

        self._hotkey_manager.set_auto_mode_enabled(new_mode == "auto")

        self._log.info("Translation mode changed to %s", new_mode)

    @pyqtSlot(dict)
    def _on_settings_saved(self, payload: dict[str, str]) -> None:
        """Apply runtime-only updates after settings save events."""
        trigger_value: str = payload.get("auto_mode_triggers", "")
        if trigger_value:
            trigger_tokens: list[str] = [
                item.strip().lower() for item in trigger_value.split(",") if item.strip()
            ]
            self._hotkey_manager.update_auto_triggers(trigger_tokens)

    def shutdown(self) -> None:
        """Shutdown runtime services and persist final application state."""
        if self._shutting_down:
            return
        self._shutting_down = True

        try:
            self._translation_controller.cancel_current()
        except (RuntimeError, ValueError) as exc:
            self._log.error("Failed cancelling translation worker: %s", exc)

        try:
            self._hotkey_manager.cleanup()
        except (RuntimeError, ValueError) as exc:
            self._log.error("Failed cleaning up hotkeys: %s", exc)

        try:
            self._grammar_service.cleanup()
        except (RuntimeError, ValueError) as exc:
            self._log.error("Failed cleaning up grammar service: %s", exc)

        try:
            persisted_count = self._translation_cache.persist_to_db(CacheRepository(self._db))
            self._log.info("Persisted %d cache entries", persisted_count)
        except (RuntimeError, ValueError, DatabaseError) as exc:
            self._log.error("Failed persisting translation cache: %s", exc)

        try:
            self._settings_controller.save(self._settings.to_dict())
        except (RuntimeError, ValueError) as exc:
            self._log.error("Failed saving settings during shutdown: %s", exc)

        try:
            backup_path = self._db.backup()
            self._log.info("Database backup created at %s", backup_path)
        except DatabaseError as exc:
            self._log.error("Failed creating database backup: %s", exc)

        if self._connectivity_timer.isActive():
            self._connectivity_timer.stop()

        self._log.info("Shutdown complete")
