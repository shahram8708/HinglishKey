"""Central translation orchestration controller."""

from __future__ import annotations

import logging
import re
import threading
from datetime import datetime, timezone

from PyQt6.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from core.exceptions import CaptureError, DetectionError, PasswordFieldError
from core.hinglish_detector import HinglishDetector
from core.text_capture import TextCapture
from core.text_replacer import TextReplacer
from core.translation_cache import TranslationCache
from core.translator import ActiveTranslator
from core.worker import TranslationWorker
from database.db_manager import DatabaseManager
from database.repositories.error_repo import ErrorRepository
from database.repositories.translation_repo import TranslationRepository
from models.settings_model import SettingsModel
from models.translation import Translation
from services.clipboard_service import ClipboardService
from services.grammar_service import GrammarCorrectionService

logger = logging.getLogger(__name__)


class TranslationController(QObject):
    """Coordinate capture, detection, translation, replacement, and persistence."""

    translation_started = pyqtSignal()
    translation_complete = pyqtSignal(str, str, float)
    translation_failed = pyqtSignal(str)
    translation_skipped = pyqtSignal(str)

    def __init__(
        self,
        settings: SettingsModel,
        db: DatabaseManager,
        cache: TranslationCache,
        text_capture: TextCapture,
        detector: HinglishDetector,
        active_translator: ActiveTranslator,
        clipboard_service: ClipboardService,
        grammar_service: GrammarCorrectionService,
    ) -> None:
        """Initialize translation controller dependencies.

        Args:
            settings: Settings model.
            db: Database manager instance.
            cache: Translation cache.
            text_capture: Text capture component.
            detector: Hinglish detector.
            active_translator: Runtime translator wrapper.
            clipboard_service: Clipboard service.
            grammar_service: Grammar correction service.
        """
        super().__init__()
        self._settings: SettingsModel = settings
        self._db: DatabaseManager = db
        self._cache: TranslationCache = cache
        self._text_capture: TextCapture = text_capture
        self._detector: HinglishDetector = detector
        self._active_translator: ActiveTranslator = active_translator
        self._clipboard_service: ClipboardService = clipboard_service
        self._grammar_service: GrammarCorrectionService = grammar_service

        self._translation_repo: TranslationRepository = TranslationRepository(db)
        self._error_repo: ErrorRepository = ErrorRepository(db)

        self._is_processing: bool = False
        self._current_worker: TranslationWorker | None = None
        self._text_replacer: TextReplacer = TextReplacer(settings, clipboard_service)

        self._captured_text: str = ""
        self._source_app: str = ""
        self._source_window_title: str = ""
        self._confidence_score: float = 0.0
        self._pending_auto_trigger: bool = False

    @pyqtSlot()
    def on_shortcut_pressed(self) -> None:
        """Handle global shortcut and execute full translation pipeline."""
        try:
            from app.application import AppState

            app_state = AppState.get_instance()
        except (ImportError, AttributeError) as exc:
            logger.error("AppState unavailable during shortcut handling: %s", exc)
            self.translation_failed.emit("Application state unavailable.")
            return

        if not app_state.is_enabled:
            self.translation_skipped.emit("disabled")
            return

        if not getattr(app_state, "is_online", True):
            self.translation_skipped.emit("offline")
            return

        if self._is_processing:
            return

        self._set_processing_state(True)
        self.translation_started.emit()

        try:
            captured_text, source_app, source_window_title = self._text_capture.capture()
        except PasswordFieldError:
            self.translation_skipped.emit("password_field")
            self._set_processing_state(False)
            return
        except CaptureError as exc:
            logger.error("Text capture failed: %s", exc)
            self._record_error_async("CaptureError", str(exc))
            self.translation_failed.emit(str(exc))
            self._set_processing_state(False)
            return

        self._captured_text = captured_text
        self._source_app = source_app
        self._source_window_title = source_window_title
        self._confidence_score = 0.0

        if not self._captured_text.strip():
            self.translation_skipped.emit("empty_capture")
            self._set_processing_state(False)
            QTimer.singleShot(500, self._text_capture.restore_clipboard)
            return

        cached_translation: str | None = self._cache.get(self._captured_text)
        if cached_translation is not None:
            if self._is_meaningful_translation(self._captured_text, cached_translation):
                self._on_translation_result(cached_translation, 0.0)
                return
            logger.info("Ignoring stale cache entry and requesting fresh translation.")

        try:
            is_hinglish, confidence = self._detector.detect(self._captured_text)
            self._confidence_score = confidence
        except DetectionError as exc:
            logger.warning("Detection failed. Defaulting to translation path: %s", exc)
            self._record_error_async("DetectionError", str(exc))
            is_hinglish = True
            self._confidence_score = 0.0

        if not is_hinglish:
            logger.info(
                "Detector marked text as non-Hinglish (confidence=%.3f); continuing translation.",
                self._confidence_score,
            )

        grammar_service = self._grammar_service if self._settings.grammar_correction else None

        try:
            worker = TranslationWorker(
                self._captured_text,
                self._active_translator.current_service(),
                grammar_service,
            )
            worker.result_ready.connect(self._on_translation_result)
            worker.error_occurred.connect(self._on_translation_error)
            self._current_worker = worker
            worker.start()
        except Exception as exc:
            logger.exception("Failed to start translation worker: %s", exc)
            self._record_error_async("WorkerStartError", str(exc))
            self._set_processing_state(False)
            QTimer.singleShot(500, self._text_capture.restore_clipboard)
            self.translation_failed.emit(str(exc))

    @pyqtSlot()
    def on_auto_trigger_pressed(self) -> None:
        """Handle symbol and enter key triggers while auto mode is active."""
        try:
            from app.application import AppState

            app_state = AppState.get_instance()
        except (ImportError, AttributeError):
            return

        if app_state.current_mode != "auto":
            return

        if self._pending_auto_trigger:
            return

        self._pending_auto_trigger = True
        QTimer.singleShot(140, self._run_debounced_auto_trigger)

    @pyqtSlot()
    def _run_debounced_auto_trigger(self) -> None:
        """Execute one delayed auto trigger after text input has settled."""
        self._pending_auto_trigger = False
        self.on_shortcut_pressed()

    @pyqtSlot(str, float)
    def _on_translation_result(self, translated_text: str, latency_ms: float) -> None:
        """Handle successful translation result from worker thread.

        Args:
            translated_text: Translated English output.
            latency_ms: Translation latency in milliseconds.
        """
        try:
            self._cache.set(self._captured_text, translated_text)
            self._text_replacer.replace_text(translated_text, self._source_app)

            translation = Translation(
                hinglish_text=self._captured_text,
                english_text=translated_text,
                source_app=self._source_app,
                source_window_title=self._source_window_title,
                confidence_score=self._confidence_score,
                engine_used=self._active_translator.current_engine_name(),
                latency_ms=int(latency_ms),
                is_starred=False,
                created_at=datetime.now(timezone.utc),
            )
            self._persist_translation_async(translation)

            QTimer.singleShot(500, self._text_capture.restore_clipboard)
            self._set_processing_state(False)
            self._current_worker = None
            self.translation_complete.emit(self._captured_text, translated_text, latency_ms)
        except CaptureError as exc:
            self._on_translation_error("CaptureError", str(exc))
        except Exception as exc:
            logger.exception("Unexpected result handling error: %s", exc)
            self._on_translation_error("UnexpectedError", str(exc))

    @pyqtSlot(str, str)
    def _on_translation_error(self, error_type: str, error_message: str) -> None:
        """Handle translation worker error signal.

        Args:
            error_type: Error type label.
            error_message: Error message text.
        """
        logger.error("Translation failed with %s: %s", error_type, error_message)
        self._record_error_async(error_type, error_message)
        QTimer.singleShot(500, self._text_capture.restore_clipboard)
        self._set_processing_state(False)
        self._current_worker = None
        self.translation_failed.emit(error_message)

    def cancel_current(self) -> None:
        """Cancel currently running translation worker if present."""
        if self._current_worker is not None:
            self._current_worker.cancel()

    @staticmethod
    def _normalize_for_comparison(text: str) -> str:
        """Normalize text for safe semantic equality comparison."""
        return re.sub(r"\W+", "", text.strip().lower())

    @classmethod
    def _is_meaningful_translation(cls, source_text: str, translated_text: str) -> bool:
        """Return True when translation differs from source in a meaningful way."""
        normalized_source: str = cls._normalize_for_comparison(source_text)
        normalized_translated: str = cls._normalize_for_comparison(translated_text)
        if not normalized_translated:
            return False
        return normalized_source != normalized_translated

    def update_engine(self, engine: str) -> None:
        """Switch translation engine at runtime.

        Args:
            engine: Engine identifier.
        """
        self._active_translator.switch_engine(engine, self._settings)

    def _persist_translation_async(self, translation: Translation) -> None:
        """Persist translation in background thread.

        Args:
            translation: Translation model to persist.
        """

        def _task() -> None:
            if not self._settings.store_history:
                return
            try:
                self._translation_repo.create(translation)
            except Exception as exc:
                logger.error("Failed to persist translation record: %s", exc)
                self._record_error_sync("DatabaseError", str(exc))

        threading.Thread(target=_task, daemon=True).start()

    def _record_error_async(self, error_type: str, error_message: str) -> None:
        """Record error details asynchronously.

        Args:
            error_type: Error type label.
            error_message: Error message.
        """

        def _task() -> None:
            self._record_error_sync(error_type, error_message)

        threading.Thread(target=_task, daemon=True).start()

    def _record_error_sync(self, error_type: str, error_message: str) -> None:
        """Record error details synchronously.

        Args:
            error_type: Error type label.
            error_message: Error message.
        """
        try:
            self._error_repo.create(error_type, error_message)
        except Exception as exc:
            logger.error("Unable to persist error log entry: %s", exc)

    def _set_processing_state(self, is_processing: bool) -> None:
        """Update controller processing state and global app state.

        Args:
            is_processing: Processing flag.
        """
        self._is_processing = is_processing
        try:
            from app.application import AppState

            AppState.get_instance().is_processing = is_processing
        except (ImportError, AttributeError):
            logger.debug("AppState not available while updating processing state.")
