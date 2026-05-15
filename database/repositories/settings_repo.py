"""Settings repository for database backed settings persistence."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from core.exceptions import DatabaseError
from database.db_manager import DatabaseManager

logger = logging.getLogger(__name__)


class SettingsRepository:
    """Provide CRUD operations for settings table."""

    def __init__(self, db: DatabaseManager) -> None:
        """Initialize repository with database manager.

        Args:
            db: Database manager singleton.
        """
        self.db: DatabaseManager = db

    def get(self, key: str) -> str | None:
        """Fetch setting value by key.

        Args:
            key: Setting key.

        Returns:
            str | None: Value if found.
        """
        try:
            row = self.db.fetchone("SELECT value FROM settings WHERE key = ?", (key,))
            return str(row["value"]) if row is not None else None
        except DatabaseError as exc:
            raise DatabaseError("Failed to fetch setting value.", str(exc)) from exc

    def get_all(self) -> dict[str, str]:
        """Fetch all settings as key value mapping.

        Returns:
            dict[str, str]: Settings dictionary.
        """
        try:
            rows = self.db.fetchall("SELECT key, value FROM settings")
            return {str(row["key"]): str(row["value"]) for row in rows}
        except DatabaseError as exc:
            raise DatabaseError("Failed to fetch all settings.", str(exc)) from exc

    def set(self, key: str, value: str) -> None:
        """Insert or replace one setting value.

        Args:
            key: Setting key.
            value: Setting value.
        """
        now_iso: str = datetime.now(timezone.utc).isoformat()
        try:
            self.db.execute(
                """
                INSERT OR REPLACE INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                """,
                (key, value, now_iso),
            )
        except DatabaseError as exc:
            raise DatabaseError("Failed to set setting value.", str(exc)) from exc

    def set_many(self, settings: dict[str, str]) -> None:
        """Insert or replace many settings in batch.

        Args:
            settings: Settings dictionary.
        """
        now_iso: str = datetime.now(timezone.utc).isoformat()
        rows: list[tuple[object, ...]] = [
            (key, value, now_iso) for key, value in settings.items()
        ]
        try:
            self.db.executemany(
                """
                INSERT OR REPLACE INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                """,
                rows,
            )
        except DatabaseError as exc:
            raise DatabaseError("Failed to set many settings.", str(exc)) from exc

    def delete(self, key: str) -> None:
        """Delete one setting by key.

        Args:
            key: Setting key.
        """
        try:
            self.db.execute("DELETE FROM settings WHERE key = ?", (key,))
        except DatabaseError as exc:
            raise DatabaseError("Failed to delete setting.", str(exc)) from exc

    def reset_to_defaults(self, defaults: dict[str, str]) -> None:
        """Reset settings table to provided defaults.

        Args:
            defaults: Default settings dictionary.
        """
        try:
            self.db.execute("DELETE FROM settings")
            self.set_many(defaults)
        except DatabaseError as exc:
            raise DatabaseError("Failed to reset settings to defaults.", str(exc)) from exc
