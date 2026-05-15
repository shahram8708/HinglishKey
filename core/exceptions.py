"""Custom exception hierarchy for HinglishKey."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class HinglishKeyError(Exception):
    """Base class for all HinglishKey application exceptions."""

    def __init__(self, message: str, details: str = "") -> None:
        """Initialize base application exception.

        Args:
            message: Primary error message.
            details: Additional details.
        """
        self.message: str = message
        self.details: str = details
        super().__init__(message)


class CaptureError(HinglishKeyError):
    """Raised when text capture from clipboard or active window fails."""

    def __init__(self, message: str, details: str = "") -> None:
        """Initialize capture exception.

        Args:
            message: Primary error message.
            details: Additional details.
        """
        self.message: str = message
        self.details: str = details
        super().__init__(message, details)


class TranslationError(HinglishKeyError):
    """Raised when translation API calls fail or return invalid data."""

    def __init__(self, message: str, details: str = "") -> None:
        """Initialize translation exception.

        Args:
            message: Primary error message.
            details: Additional details.
        """
        self.message: str = message
        self.details: str = details
        super().__init__(message, details)


class DetectionError(HinglishKeyError):
    """Raised when Hinglish detection logic encounters unexpected failures."""

    def __init__(self, message: str, details: str = "") -> None:
        """Initialize detection exception.

        Args:
            message: Primary error message.
            details: Additional details.
        """
        self.message: str = message
        self.details: str = details
        super().__init__(message, details)


class DatabaseError(HinglishKeyError):
    """Raised when SQLite operations fail."""

    def __init__(self, message: str, details: str = "") -> None:
        """Initialize database exception.

        Args:
            message: Primary error message.
            details: Additional details.
        """
        self.message: str = message
        self.details: str = details
        super().__init__(message, details)


class HotkeyConflictError(HinglishKeyError):
    """Raised when requested hotkey is already used by another application."""

    def __init__(self, message: str, details: str = "") -> None:
        """Initialize hotkey conflict exception.

        Args:
            message: Primary error message.
            details: Additional details.
        """
        self.message: str = message
        self.details: str = details
        super().__init__(message, details)


class PasswordFieldError(HinglishKeyError):
    """Raised when active input field is detected as a password field."""

    def __init__(self, message: str, details: str = "") -> None:
        """Initialize password field exception.

        Args:
            message: Primary error message.
            details: Additional details.
        """
        self.message: str = message
        self.details: str = details
        super().__init__(message, details)


class ConfigurationError(HinglishKeyError):
    """Raised when required configuration is missing or invalid."""

    def __init__(self, message: str, details: str = "") -> None:
        """Initialize configuration exception.

        Args:
            message: Primary error message.
            details: Additional details.
        """
        self.message: str = message
        self.details: str = details
        super().__init__(message, details)


class CacheError(HinglishKeyError):
    """Raised when cache operations fail in memory or persistent storage."""

    def __init__(self, message: str, details: str = "") -> None:
        """Initialize cache exception.

        Args:
            message: Primary error message.
            details: Additional details.
        """
        self.message: str = message
        self.details: str = details
        super().__init__(message, details)


class StartupError(HinglishKeyError):
    """Raised when critical startup initialization fails."""

    def __init__(self, message: str, details: str = "") -> None:
        """Initialize startup exception.

        Args:
            message: Primary error message.
            details: Additional details.
        """
        self.message: str = message
        self.details: str = details
        super().__init__(message, details)
