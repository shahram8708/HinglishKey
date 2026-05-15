"""Shared pytest fixtures for HinglishKey tests."""

from __future__ import annotations

import configparser
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from PyQt6.QtWidgets import QApplication

from database.db_manager import DatabaseManager
from database.repositories.cache_repo import CacheRepository
from database.repositories.error_repo import ErrorRepository
from database.repositories.settings_repo import SettingsRepository
from database.repositories.translation_repo import TranslationRepository
from models.phrase import Phrase
from models.settings_model import SettingsModel
from models.translation import Translation


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = PROJECT_ROOT / "database" / "migrations"
DEFAULT_SETTINGS_PATH = PROJECT_ROOT / "config" / "default_settings.ini"


class _ConnectionProxy:
    """Proxy around sqlite3.Connection that keeps a shared in-memory DB open."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        """Initialize proxy with a real sqlite connection.

        Args:
            connection: Shared sqlite connection.
        """
        self._connection = connection

    def __enter__(self) -> sqlite3.Connection:
        """Enter context manager on the underlying connection.

        Returns:
            sqlite3.Connection: Shared sqlite connection.
        """
        self._connection.__enter__()
        return self._connection

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> Any:
        """Exit context manager on the underlying connection.

        Args:
            exc_type: Exception type.
            exc: Exception value.
            tb: Traceback object.

        Returns:
            Any: Result of sqlite connection context exit.
        """
        return self._connection.__exit__(exc_type, exc, tb)

    def close(self) -> None:
        """Do not close the shared test connection."""

    def __getattr__(self, item: str) -> Any:
        """Delegate attribute access to the underlying sqlite connection.

        Args:
            item: Attribute name.

        Returns:
            Any: Attribute from wrapped sqlite connection.
        """
        return getattr(self._connection, item)


def _load_default_settings() -> dict[str, str]:
    """Load default settings from INI file.

    Returns:
        dict[str, str]: Default settings key value mapping.
    """
    parser = configparser.ConfigParser()
    parser.read(DEFAULT_SETTINGS_PATH, encoding="utf-8")
    return {key: value for key, value in parser.items("General")}


@pytest.fixture(scope="function")
def in_memory_db() -> sqlite3.Connection:
    """Create and seed an in-memory sqlite database for tests.

    Yields:
        sqlite3.Connection: Seeded in-memory connection.
    """
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")

    migration_files = [
        MIGRATIONS_DIR / "001_initial.sql",
        MIGRATIONS_DIR / "002_add_phrase_book.sql",
    ]
    for migration_file in migration_files:
        connection.executescript(migration_file.read_text(encoding="utf-8"))

    defaults = _load_default_settings()
    now_iso = datetime.utcnow().isoformat()
    rows = [(key, value, now_iso) for key, value in defaults.items()]
    connection.executemany(
        """
        INSERT OR REPLACE INTO settings (key, value, updated_at)
        VALUES (?, ?, ?)
        """,
        rows,
    )
    connection.commit()

    yield connection

    connection.close()


@pytest.fixture(scope="function")
def db_manager_in_memory(in_memory_db: sqlite3.Connection) -> DatabaseManager:
    """Provide a patched DatabaseManager that uses the in-memory DB.

    Args:
        in_memory_db: Shared sqlite in-memory connection.

    Yields:
        DatabaseManager: Database manager using in-memory sqlite connection.
    """
    DatabaseManager._instance = None
    proxy = _ConnectionProxy(in_memory_db)

    def _get_connection(_self: DatabaseManager) -> _ConnectionProxy:
        return proxy

    with patch.object(DatabaseManager, "get_connection", autospec=True, side_effect=_get_connection):
        db_manager = DatabaseManager.__new__(DatabaseManager, ":memory:")
        db_manager.db_path = Path(":memory:")
        db_manager._is_initialized = True
        yield db_manager

    DatabaseManager._instance = None


@pytest.fixture(scope="function")
def translation_repo(db_manager_in_memory: DatabaseManager) -> TranslationRepository:
    """Create a TranslationRepository backed by in-memory DB.

    Args:
        db_manager_in_memory: In-memory database manager.

    Returns:
        TranslationRepository: Translation repository.
    """
    return TranslationRepository(db_manager_in_memory)


@pytest.fixture(scope="function")
def cache_repo(db_manager_in_memory: DatabaseManager) -> CacheRepository:
    """Create a CacheRepository backed by in-memory DB.

    Args:
        db_manager_in_memory: In-memory database manager.

    Returns:
        CacheRepository: Cache repository.
    """
    return CacheRepository(db_manager_in_memory)


@pytest.fixture(scope="function")
def settings_repo(db_manager_in_memory: DatabaseManager) -> SettingsRepository:
    """Create a SettingsRepository backed by in-memory DB.

    Args:
        db_manager_in_memory: In-memory database manager.

    Returns:
        SettingsRepository: Settings repository.
    """
    return SettingsRepository(db_manager_in_memory)


@pytest.fixture(scope="function")
def error_repo(db_manager_in_memory: DatabaseManager) -> ErrorRepository:
    """Create an ErrorRepository backed by in-memory DB.

    Args:
        db_manager_in_memory: In-memory database manager.

    Returns:
        ErrorRepository: Error repository.
    """
    return ErrorRepository(db_manager_in_memory)


@pytest.fixture(scope="function")
def sample_translation() -> Translation:
    """Build a sample translation object used across repository tests.

    Returns:
        Translation: Translation sample.
    """
    return Translation(
        id=None,
        hinglish_text="kal milte hain office mein",
        english_text="Let's meet at the office tomorrow",
        source_app="chrome.exe",
        source_window_title="Gmail - Chrome",
        confidence_score=0.85,
        engine_used="google",
        latency_ms=312,
        is_starred=False,
        created_at=datetime.utcnow(),
    )


@pytest.fixture(scope="function")
def sample_phrase() -> Phrase:
    """Build a sample phrase object used across phrasebook tests.

    Returns:
        Phrase: Phrase sample.
    """
    return Phrase(
        id=None,
        hinglish_phrase="kal milte hain",
        english_phrase="Let's meet tomorrow",
        category="greetings",
        created_at=datetime.utcnow(),
    )


@pytest.fixture(scope="function")
def settings_model() -> SettingsModel:
    """Reset and return the SettingsModel singleton.

    Yields:
        SettingsModel: Fresh settings singleton.
    """
    SettingsModel._instance = None
    model = SettingsModel.get_instance()
    yield model
    SettingsModel._instance = None


@pytest.fixture(scope="function")
def mock_google_translator() -> Any:
    """Patch GoogleTranslator.translate to avoid external API calls.

    Yields:
        Any: Mocked translate function.
    """
    with patch("deep_translator.GoogleTranslator.translate") as mock_translate:
        mock_translate.return_value = "Let's meet at the office tomorrow"
        yield mock_translate


@pytest.fixture(scope="function")
def mock_keyboard() -> dict[str, Any]:
    """Patch global keyboard hook functions for hotkey tests.

    Yields:
        dict[str, Any]: Dict with add and remove hotkey mocks.
    """
    with patch("keyboard.add_hotkey") as mock_add, patch(
        "keyboard.remove_all_hotkeys"
    ) as mock_remove:
        yield {"add_hotkey": mock_add, "remove_hotkeys": mock_remove}


@pytest.fixture(scope="session")
def qt_app() -> QApplication:
    """Provide a session-wide QApplication instance for Qt tests.

    Yields:
        QApplication: Active Qt application instance.
    """
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    yield app
