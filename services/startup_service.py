"""Windows startup registration service."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from models.settings_model import SettingsModel
from utils import platform_utils
from utils.constants import REGISTRY_APP_NAME

logger = logging.getLogger(__name__)


class StartupService:
    """Manage startup registration for HinglishKey."""

    @classmethod
    def add_to_startup(cls) -> bool:
        """Add HinglishKey launch command to Windows startup.

        Returns:
            bool: True on success.
        """
        try:
            if bool(getattr(sys, "frozen", False)):
                executable_path: str = str(Path(sys.executable))
            else:
                script_path: Path = Path(sys.argv[0]).resolve()
                executable_path = f'pythonw.exe "{script_path}"'

            return platform_utils.add_to_startup(REGISTRY_APP_NAME, executable_path)
        except (OSError, RuntimeError, ValueError) as exc:
            logger.error("Failed to add startup entry: %s", exc)
            return False

    @classmethod
    def remove_from_startup(cls) -> bool:
        """Remove HinglishKey startup entry.

        Returns:
            bool: True on success.
        """
        try:
            return platform_utils.remove_from_startup(REGISTRY_APP_NAME)
        except (OSError, RuntimeError, ValueError) as exc:
            logger.error("Failed to remove startup entry: %s", exc)
            return False

    @classmethod
    def is_in_startup(cls) -> bool:
        """Return whether HinglishKey is currently in startup registry.

        Returns:
            bool: Startup registration state.
        """
        try:
            return platform_utils.is_in_startup(REGISTRY_APP_NAME)
        except (OSError, RuntimeError, ValueError) as exc:
            logger.error("Failed checking startup state: %s", exc)
            return False

    @classmethod
    def sync_with_settings(cls, settings: SettingsModel) -> None:
        """Apply startup registry state according to user settings.

        Args:
            settings: Current settings model.
        """
        if settings.start_with_windows and not cls.is_in_startup():
            cls.add_to_startup()

        if not settings.start_with_windows and cls.is_in_startup():
            cls.remove_from_startup()
