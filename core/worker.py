"""Background worker thread for translation requests."""

from __future__ import annotations

import logging
import time

from PyQt6.QtCore import QThread, pyqtSignal

from core.exceptions import TranslationError
from core.translator import BaseTranslationService
from services.grammar_service import GrammarCorrectionService

logger = logging.getLogger(__name__)


class TranslationWorker(QThread):
    """Execute translation in a background thread and emit completion signals."""

    result_ready = pyqtSignal(str, float)
    error_occurred = pyqtSignal(str, str)

    def __init__(
        self,
        text: str,
        translation_service: BaseTranslationService,
        grammar_service: GrammarCorrectionService | None = None,
    ) -> None:
        """Initialize worker state.

        Args:
            text: Text to translate.
            translation_service: Active translation service.
            grammar_service: Optional grammar correction service.
        """
        super().__init__()
        self._text: str = text
        self._service: BaseTranslationService = translation_service
        self._grammar_service: GrammarCorrectionService | None = grammar_service
        self._is_cancelled: bool = False

    def run(self) -> None:
        """Run translation task in worker thread."""
        start_time: float = time.perf_counter()

        if self._is_cancelled:
            return

        try:
            translated_text: str = self._service.translate(self._text)
            if self._is_cancelled:
                return

            if self._grammar_service is not None and self._grammar_service.is_available():
                translated_text = self._grammar_service.correct(translated_text)

            if self._is_cancelled:
                return

            latency_ms: float = (time.perf_counter() - start_time) * 1000.0
            self.result_ready.emit(translated_text, latency_ms)
        except TranslationError as exc:
            self.error_occurred.emit("TranslationError", str(exc))
        except Exception as exc:
            logger.exception("Unexpected error in translation worker: %s", exc)
            self.error_occurred.emit("UnexpectedError", str(exc))

    def cancel(self) -> None:
        """Cancel the current worker execution."""
        self._is_cancelled = True
