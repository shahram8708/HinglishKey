"""SQLite database manager with migrations and maintenance tasks."""

from __future__ import annotations

import logging
import shutil
import sqlite3
import threading
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import ClassVar

from core.exceptions import DatabaseError
from utils.constants import DB_PATH, ERROR_LOG_RETENTION_DAYS, MIGRATIONS_DIR

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manage SQLite initialization, migrations, and query helpers."""

    _instance: ClassVar["DatabaseManager | None"] = None
    _instance_lock: ClassVar[threading.Lock] = threading.Lock()

    def __new__(cls, db_path: Path | str = DB_PATH) -> "DatabaseManager":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._is_initialized = False
        return cls._instance

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        """Initialize singleton database manager.

        Args:
            db_path: Path to SQLite database file.
        """
        if getattr(self, "_is_initialized", False):
            return

        self.db_path: Path = Path(db_path)
        if not self.db_path.is_absolute():
            self.db_path = (Path.cwd() / self.db_path).resolve()

        self._is_initialized = True
        self._initialize()

    @staticmethod
    def _utc_now_iso() -> str:
        """Return current UTC timestamp in ISO format.

        Returns:
            str: UTC ISO timestamp.
        """
        return datetime.now(timezone.utc).isoformat()

    def _initialize(self) -> None:
        """Create database, run migrations, seed defaults, and cleanup old records."""
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self.db_path.touch(exist_ok=True)

            with closing(self.get_connection()) as connection:
                with connection:
                    connection.execute("PRAGMA journal_mode=WAL")
                    connection.execute("PRAGMA synchronous=NORMAL")
                    connection.execute("PRAGMA foreign_keys=ON")
                    connection.execute(
                        """
                        CREATE TABLE IF NOT EXISTS schema_migrations (
                            migration_name TEXT PRIMARY KEY,
                            applied_at TEXT NOT NULL
                        )
                        """
                    )

            self._apply_migrations()
            self._seed_default_settings()
            self._cleanup_expired_data()
        except (DatabaseError, OSError, sqlite3.Error) as exc:
            raise DatabaseError("Failed to initialize database.", str(exc)) from exc

    def _apply_migrations(self) -> None:
        """Apply pending SQL migration files in alphabetical order."""
        try:
            migration_files: list[Path] = sorted(MIGRATIONS_DIR.glob("*.sql"))

            with closing(self.get_connection()) as connection:
                with connection:
                    rows = connection.execute(
                        "SELECT migration_name FROM schema_migrations"
                    ).fetchall()
                    applied_migrations: set[str] = {
                        str(row["migration_name"]) for row in rows
                    }

                    for migration_file in migration_files:
                        migration_name: str = migration_file.name
                        if migration_name in applied_migrations:
                            continue

                        migration_sql: str = migration_file.read_text(encoding="utf-8")
                        connection.executescript(migration_sql)
                        connection.execute(
                            """
                            INSERT INTO schema_migrations (migration_name, applied_at)
                            VALUES (?, ?)
                            """,
                            (migration_name, self._utc_now_iso()),
                        )
                        logger.info("Applied migration %s", migration_name)
        except (OSError, sqlite3.Error) as exc:
            raise DatabaseError("Failed applying database migrations.", str(exc)) from exc

    def get_connection(self) -> sqlite3.Connection:
        """Create and return a configured SQLite connection.

        Returns:
            sqlite3.Connection: New SQLite connection with row factory enabled.
        """
        try:
            connection: sqlite3.Connection = sqlite3.connect(str(self.db_path))
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys=ON")
            return connection
        except sqlite3.Error as exc:
            raise DatabaseError("Failed to open database connection.", str(exc)) from exc

    def execute(
        self,
        sql: str,
        params: tuple[object, ...] = (),
    ) -> sqlite3.Cursor:
        """Execute a single SQL statement and commit.

        Args:
            sql: SQL statement.
            params: Query parameters.

        Returns:
            sqlite3.Cursor: Cursor after execution.
        """
        try:
            with closing(self.get_connection()) as connection:
                with connection:
                    cursor: sqlite3.Cursor = connection.execute(sql, params)
                    return cursor
        except sqlite3.Error as exc:
            raise DatabaseError("Failed executing SQL statement.", str(exc)) from exc

    def executemany(
        self,
        sql: str,
        params_list: list[tuple[object, ...]],
    ) -> None:
        """Execute many SQL statements in a single transaction.

        Args:
            sql: SQL statement.
            params_list: Parameter sequence for batch execution.
        """
        try:
            with closing(self.get_connection()) as connection:
                with connection:
                    connection.executemany(sql, params_list)
        except sqlite3.Error as exc:
            raise DatabaseError("Failed executing SQL batch.", str(exc)) from exc

    def fetchone(
        self,
        sql: str,
        params: tuple[object, ...] = (),
    ) -> sqlite3.Row | None:
        """Execute SQL and fetch one row.

        Args:
            sql: SQL statement.
            params: Query parameters.

        Returns:
            sqlite3.Row | None: Single row or None.
        """
        try:
            with closing(self.get_connection()) as connection:
                with connection:
                    cursor: sqlite3.Cursor = connection.execute(sql, params)
                    return cursor.fetchone()
        except sqlite3.Error as exc:
            raise DatabaseError("Failed fetching one row.", str(exc)) from exc

    def fetchall(
        self,
        sql: str,
        params: tuple[object, ...] = (),
    ) -> list[sqlite3.Row]:
        """Execute SQL and fetch all rows.

        Args:
            sql: SQL statement.
            params: Query parameters.

        Returns:
            list[sqlite3.Row]: Result rows.
        """
        try:
            with closing(self.get_connection()) as connection:
                with connection:
                    cursor: sqlite3.Cursor = connection.execute(sql, params)
                    return cursor.fetchall()
        except sqlite3.Error as exc:
            raise DatabaseError("Failed fetching rows.", str(exc)) from exc

    def _seed_default_settings(self) -> None:
        """Insert default settings when rows are missing."""
        defaults: dict[str, str] = {
            "primary_shortcut": "ctrl+space",
            "secondary_shortcut": "",
            "translation_mode": "manual",
            "translation_engine": "google",
            "bing_api_key": "",
            "start_with_windows": "1",
            "show_window_on_startup": "0",
            "theme": "dark",
            "capture_mode": "sentence",
            "word_count_limit": "30",
            "paste_delay_ms": "100",
            "ignore_password_fields": "1",
            "grammar_correction": "0",
            "auto_mode_triggers": ".,!,?,enter",
            "store_history": "1",
            "history_retention_days": "30",
            "debug_logging": "0",
            "onboarding_complete": "0",
            "log_level": "INFO",
        }

        try:
            timestamp: str = self._utc_now_iso()
            rows: list[tuple[object, ...]] = [
                (key, value, timestamp) for key, value in defaults.items()
            ]

            with closing(self.get_connection()) as connection:
                with connection:
                    connection.executemany(
                        """
                        INSERT OR IGNORE INTO settings (key, value, updated_at)
                        VALUES (?, ?, ?)
                        """,
                        rows,
                    )
        except sqlite3.Error as exc:
            raise DatabaseError("Failed seeding default settings.", str(exc)) from exc

    def _cleanup_expired_data(self) -> None:
        """Delete expired cache entries and old error logs."""
        try:
            now_utc: datetime = datetime.now(timezone.utc)
            error_cutoff: str = (
                now_utc - timedelta(days=ERROR_LOG_RETENTION_DAYS)
            ).isoformat()
            now_iso: str = now_utc.isoformat()

            with closing(self.get_connection()) as connection:
                with connection:
                    connection.execute(
                        "DELETE FROM error_log WHERE created_at < ?",
                        (error_cutoff,),
                    )
                    connection.execute(
                        "DELETE FROM translation_cache WHERE expires_at < ?",
                        (now_iso,),
                    )
        except sqlite3.Error as exc:
            raise DatabaseError("Failed cleaning expired database data.", str(exc)) from exc

    def backup(self) -> Path:
        """Create a backup copy of database file.

        Returns:
            Path: Backup file path.
        """
        try:
            if not self.db_path.exists():
                self.db_path.parent.mkdir(parents=True, exist_ok=True)
                self.db_path.touch(exist_ok=True)

            backup_path: Path = self.db_path.with_suffix(".db.bak")
            shutil.copy2(self.db_path, backup_path)
            return backup_path
        except (OSError, shutil.Error) as exc:
            raise DatabaseError("Failed creating database backup.", str(exc)) from exc
