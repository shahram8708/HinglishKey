"""Translation service abstraction and runtime engine switching."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from PyQt6.QtCore import QObject

from core.exceptions import ConfigurationError
from models.settings_model import SettingsModel

logger = logging.getLogger(__name__)


class BaseTranslationService(ABC):
    """Abstract interface for translation services."""

    name: str = ""

    @abstractmethod
    def translate(self, text: str) -> str:
        """Translate input text to English.

        Args:
            text: Source text.

        Returns:
            str: Translated text.
        """

    @abstractmethod
    def is_available(self) -> bool:
        """Return whether the service can currently handle requests.

        Returns:
            bool: Availability state.
        """


class TranslatorFactory:
    """Factory for building configured translation service instances."""

    @staticmethod
    def create(engine: str, settings: SettingsModel) -> BaseTranslationService:
        """Create a translation service from engine name.

        Args:
            engine: Engine identifier.
            settings: Application settings.

        Returns:
            BaseTranslationService: Concrete translation service.

        Raises:
            ConfigurationError: If engine identifier is unknown.
        """
        normalized_engine: str = engine.strip().lower()

        if normalized_engine == "google":
            from services.google_translate_service import GoogleTranslationService

            return GoogleTranslationService()

        if normalized_engine == "bing":
            api_key: str = settings.bing_api_key.strip()
            if api_key:
                from services.bing_translate_service import BingTranslationService

                return BingTranslationService(api_key)

            logger.warning(
                "Bing translation selected but API key is empty. Falling back to Google."
            )
            from services.google_translate_service import GoogleTranslationService

            return GoogleTranslationService()

        raise ConfigurationError(f"Unsupported translation engine: {engine}")


class ActiveTranslator(QObject):
    """Runtime wrapper for current translation service instance."""

    def __init__(self) -> None:
        """Initialize translator wrapper."""
        super().__init__()
        self._service: BaseTranslationService | None = None

    def switch_engine(self, engine: str, settings: SettingsModel) -> None:
        """Switch active translation service without restarting app.

        Args:
            engine: Engine identifier.
            settings: Current settings model.
        """
        self._service = TranslatorFactory.create(engine, settings)
        logger.info("Active translation engine switched to %s", self._service.name)

    def translate(self, text: str) -> str:
        """Translate text using currently selected service.

        Args:
            text: Source text.

        Returns:
            str: Translated output.

        Raises:
            ConfigurationError: If no active service has been set yet.
        """
        return self.current_service().translate(text)

    def current_engine_name(self) -> str:
        """Get active translation engine name.

        Returns:
            str: Active engine name.

        Raises:
            ConfigurationError: If no active service has been set yet.
        """
        return self.current_service().name

    def current_service(self) -> BaseTranslationService:
        """Return the active translation service instance.

        Returns:
            BaseTranslationService: Current service.

        Raises:
            ConfigurationError: If no active service has been set yet.
        """
        if self._service is None:
            raise ConfigurationError("No active translation service is configured.")
        return self._service
