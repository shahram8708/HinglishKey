"""Optional grammar correction service for translated English text."""

from __future__ import annotations

import logging

from typing import Any

try:
    import language_tool_python
except Exception:  # pragma: no cover - runtime fallback for packaged builds
    language_tool_python = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


class GrammarCorrectionService:
    """Apply optional grammar correction using LanguageTool."""

    def __init__(self) -> None:
        """Initialize service state without starting LanguageTool yet."""
        self._tool: Any | None = None
        self._initialized: bool = False
        self._available: bool = language_tool_python is not None

    def _ensure_initialized(self) -> None:
        """Initialize LanguageTool lazily on first correction request."""
        if self._initialized:
            return

        if language_tool_python is None:
            self._available = False
            self._initialized = True
            logger.warning(
                "Grammar service unavailable. language_tool_python could not be imported."
            )
            return

        try:
            self._tool = language_tool_python.LanguageTool("en-US")
            self._initialized = True
        except (ImportError, OSError, RuntimeError, ValueError, FileNotFoundError) as exc:
            self._available = False
            self._initialized = True
            logger.warning("Grammar service unavailable. LanguageTool failed to start: %s", exc)

    def correct(self, text: str) -> str:
        """Apply grammar correction to translated text.

        Args:
            text: English text.

        Returns:
            str: Corrected text, or original text when correction is unavailable.
        """
        self._ensure_initialized()
        if not self._available or self._tool is None:
            return text

        try:
            matches = self._tool.check(text)
            return language_tool_python.utils.correct(text, matches)
        except Exception as exc:
            logger.error("Grammar correction failed. Returning original text: %s", exc)
            return text

    def is_available(self) -> bool:
        """Return whether grammar correction service can process requests.

        Returns:
            bool: Availability state.
        """
        return self._available

    def cleanup(self) -> None:
        """Release LanguageTool resources if initialized."""
        if self._tool is None:
            return

        try:
            self._tool.close()
        except (OSError, RuntimeError, ValueError) as exc:
            logger.warning("Failed to cleanup grammar service cleanly: %s", exc)
