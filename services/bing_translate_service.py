"""Bing translation service adapter built on deep_translator."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from deep_translator import MicrosoftTranslator

from core.exceptions import ConfigurationError, TranslationError
from core.translator import BaseTranslationService
from utils.constants import TRANSLATION_TIMEOUT_SECONDS
from utils.text_utils import clean_translation_output

logger = logging.getLogger(__name__)


class BingTranslationService(BaseTranslationService):
    """Translate Hinglish text to English using Microsoft Translator."""

    name: str = "bing"

    def __init__(self, api_key: str) -> None:
        """Initialize Bing translation service.

        Args:
            api_key: Microsoft translator API key.

        Raises:
            ConfigurationError: If API key is empty.
        """
        self._api_key: str = api_key.strip() if api_key else ""
        self.name = "bing"
        if not self._api_key:
            raise ConfigurationError(
                "Bing API key is required but was not provided."
            )

    def translate(self, text: str) -> str:
        """Translate text using Bing translator with timeout handling.

        Args:
            text: Hinglish source text.

        Returns:
            str: Cleaned English translation.

        Raises:
            TranslationError: On timeout, network failures, empty result, or unknown errors.
        """
        if not text or not text.strip():
            raise TranslationError("Cannot translate empty text.")

        attempt_timeouts: tuple[int, int] = (
            max(4, int(TRANSLATION_TIMEOUT_SECONDS)),
            max(6, int(TRANSLATION_TIMEOUT_SECONDS) * 2),
        )

        result: str | None = None
        last_error: Exception | None = None
        for timeout_seconds in attempt_timeouts:
            def _translate_call() -> str | None:
                translator = MicrosoftTranslator(
                    api_key=self._api_key,
                    source="auto",
                    target="en",
                )
                return translator.translate(text)

            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(_translate_call)
                try:
                    result = future.result(timeout=timeout_seconds)
                    if result is not None and str(result).strip():
                        break
                except FuturesTimeoutError as exc:
                    future.cancel()
                    last_error = exc
                    logger.warning(
                        "Bing translation timed out at %ss, retrying once.",
                        timeout_seconds,
                    )
                    continue
                except Exception as exc:
                    last_error = exc
                    if self._is_network_error(exc):
                        raise TranslationError(
                            f"Network error during translation: {str(exc)}"
                        ) from exc
                    logger.exception("Unexpected error from Bing translation service: %s", exc)
                    raise TranslationError(f"Unexpected translation error: {str(exc)}") from exc

        if result is None or not str(result).strip():
            if isinstance(last_error, FuturesTimeoutError):
                raise TranslationError("Translation request timed out.") from last_error
            raise TranslationError("Bing Translate returned an empty response.")

        return clean_translation_output(str(result))

    def is_available(self) -> bool:
        """Return whether Bing service appears reachable with configured key.

        Returns:
            bool: True when quick test translation succeeds.
        """
        if not self._api_key:
            return False

        def _availability_check() -> str | None:
            translator = MicrosoftTranslator(
                api_key=self._api_key,
                source="hi",
                target="en",
            )
            return translator.translate("namaste")

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_availability_check)
            try:
                translated = future.result(timeout=TRANSLATION_TIMEOUT_SECONDS)
                return translated is not None and bool(str(translated).strip())
            except (FuturesTimeoutError, Exception) as exc:
                logger.debug("Bing translation availability check failed: %s", exc)
                return False

    @staticmethod
    def _is_network_error(exc: Exception) -> bool:
        """Detect whether exception likely indicates a network connectivity issue.

        Args:
            exc: Raised exception.

        Returns:
            bool: True for probable network problems.
        """
        if isinstance(exc, (ConnectionError, OSError, TimeoutError)):
            return True

        message: str = str(exc).lower()
        network_tokens: tuple[str, ...] = (
            "network",
            "connection",
            "timed out",
            "timeout",
            "dns",
            "name resolution",
            "unreachable",
            "ssl",
            "proxy",
        )
        return any(token in message for token in network_tokens)
