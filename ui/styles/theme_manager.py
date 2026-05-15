"""Application theme loading and global stylesheet management."""

from __future__ import annotations

import logging
from pathlib import Path

from PyQt6.QtWidgets import QApplication

logger = logging.getLogger(__name__)


class ThemeManager:
    """Load and apply application stylesheets globally."""

    def __init__(self) -> None:
        """Initialize stylesheet paths and default theme selection."""
        self._styles_dir: Path = Path(__file__).resolve().parent
        self._current_theme: str = "dark"
        self._dark_qss_path: Path = self._styles_dir / "dark.qss"
        self._light_qss_path: Path = self._styles_dir / "light.qss"

    def load(self, theme_name: str) -> str:
        """Load a theme stylesheet.

        Args:
            theme_name: Theme identifier, expected ``dark`` or ``light``.

        Returns:
            str: Full QSS stylesheet content.
        """
        normalized_theme: str = (theme_name or "dark").strip().lower()
        qss_path: Path = (
            self._light_qss_path
            if normalized_theme == "light"
            else self._dark_qss_path
        )

        try:
            if not qss_path.exists():
                logger.error("Theme file not found: %s", qss_path)
                return self._fallback_stylesheet(normalized_theme)
            return qss_path.read_text(encoding="utf-8")
        except OSError as exc:
            logger.error("Unable to read stylesheet %s: %s", qss_path, exc)
            return self._fallback_stylesheet(normalized_theme)

    def apply(self, theme_name: str, app: QApplication | None = None) -> None:
        """Apply the requested theme globally on the QApplication.

        Args:
            theme_name: Theme identifier.
            app: Optional QApplication instance. Uses current instance when omitted.
        """
        stylesheet: str = self.load(theme_name)
        target_app: QApplication | None = app if app is not None else QApplication.instance()
        if target_app is None:
            logger.error("Cannot apply theme because QApplication instance is unavailable.")
            return

        target_app.setStyleSheet(stylesheet)
        self._current_theme = (theme_name or "dark").strip().lower()
        logger.info("Applied theme: %s", self._current_theme)

    def current_theme(self) -> str:
        """Return the currently applied theme name.

        Returns:
            str: Current theme identifier.
        """
        return self._current_theme

    def toggle(self, app: QApplication | None = None) -> str:
        """Toggle between dark and light themes and apply immediately.

        Args:
            app: Optional QApplication instance.

        Returns:
            str: Newly applied theme name.
        """
        new_theme: str = "light" if self._current_theme == "dark" else "dark"
        self.apply(new_theme, app=app)
        return new_theme

    def _fallback_stylesheet(self, theme_name: str) -> str:
        """Build a minimal fallback stylesheet for usability.

        Args:
            theme_name: Theme identifier.

        Returns:
            str: Minimal stylesheet string.
        """
        is_light: bool = theme_name == "light"
        background: str = "#F5F7FA" if is_light else "#1E2A3A"
        text_color: str = "#1A2433" if is_light else "#F0F4FF"
        return (
            "QMainWindow, QWidget {"
            f"background-color: {background};"
            f"color: {text_color};"
            "font-family: 'Segoe UI', 'Arial', sans-serif;"
            "font-size: 13px;"
            "}"
        )


_theme_manager_instance: ThemeManager | None = None


def get_theme_manager() -> ThemeManager:
    """Return a singleton instance of ThemeManager.

    Returns:
        ThemeManager: Shared theme manager.
    """
    global _theme_manager_instance
    if _theme_manager_instance is None:
        _theme_manager_instance = ThemeManager()
    return _theme_manager_instance
