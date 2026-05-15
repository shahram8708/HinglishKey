"""Translation cache repository for cache table operations."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from core.exceptions import DatabaseError
from database.db_manager import DatabaseManager

logger = logging.getLogger(__name__)


class CacheRepository:
    """Provide CRUD operations for translation cache table."""

    def __init__(self, db: DatabaseManager) -> None:
        """Initialize repository with database manager.

        Args:
            db: Database manager singleton.
        """
        self.db: DatabaseManager = db

    def create_or_update(self, hinglish_key: str, english_value: str, expires_at: str) -> None:
        """Insert new cache row or replace existing row with incremented hit count.

        Args:
            hinglish_key: Normalized Hinglish cache key.
            english_value: Cached English value.
            expires_at: Cache expiration timestamp in ISO format.
        """
        now_iso: str = datetime.now(timezone.utc).isoformat()
        try:
            self.db.execute(
                """
                INSERT OR REPLACE INTO translation_cache (
                    id,
                    hinglish_key,
                    english_value,
                    hit_count,
                    created_at,
                    last_used_at,
                    expires_at
                )
                VALUES (
                    (SELECT id FROM translation_cache WHERE hinglish_key = ?),
                    ?,
                    ?,
                    COALESCE(
                        (SELECT hit_count FROM translation_cache WHERE hinglish_key = ?),
                        0
                    ) + 1,
                    COALESCE(
                        (SELECT created_at FROM translation_cache WHERE hinglish_key = ?),
                        ?
                    ),
                    ?,
                    ?
                )
                """,
                (
                    hinglish_key,
                    hinglish_key,
                    english_value,
                    hinglish_key,
                    hinglish_key,
                    now_iso,
                    now_iso,
                    expires_at,
                ),
            )
        except DatabaseError as exc:
            raise DatabaseError("Failed to create or update cache row.", str(exc)) from exc

    def get_by_key(self, hinglish_key: str) -> dict[str, object] | None:
        """Fetch one cache row by key as dictionary.

        Args:
            hinglish_key: Cache key.

        Returns:
            dict[str, object] | None: Cache row dictionary when found.
        """
        try:
            row = self.db.fetchone(
                """
                SELECT id, hinglish_key, english_value, hit_count, created_at,
                       last_used_at, expires_at
                FROM translation_cache
                WHERE hinglish_key = ?
                """,
                (hinglish_key,),
            )
            return dict(row) if row is not None else None
        except DatabaseError as exc:
            raise DatabaseError("Failed to fetch cache row by key.", str(exc)) from exc

    def increment_hit_count(self, hinglish_key: str) -> None:
        """Increment hit count and update last used timestamp.

        Args:
            hinglish_key: Cache key.
        """
        now_iso: str = datetime.now(timezone.utc).isoformat()
        try:
            self.db.execute(
                """
                UPDATE translation_cache
                SET hit_count = hit_count + 1,
                    last_used_at = ?
                WHERE hinglish_key = ?
                """,
                (now_iso, hinglish_key),
            )
        except DatabaseError as exc:
            raise DatabaseError("Failed to increment cache hit count.", str(exc)) from exc

    def get_all_valid(self) -> list[dict[str, object]]:
        """Fetch all non expired cache rows.

        Returns:
            list[dict[str, object]]: Valid cache rows as plain dictionaries.
        """
        now_iso: str = datetime.now(timezone.utc).isoformat()
        try:
            rows = self.db.fetchall(
                """
                SELECT id, hinglish_key, english_value, hit_count, created_at,
                       last_used_at, expires_at
                FROM translation_cache
                WHERE expires_at > ?
                ORDER BY last_used_at DESC
                """,
                (now_iso,),
            )
            return [dict(row) for row in rows]
        except DatabaseError as exc:
            raise DatabaseError("Failed to fetch valid cache rows.", str(exc)) from exc

    def delete_expired(self) -> int:
        """Delete all expired cache rows.

        Returns:
            int: Number of rows deleted.
        """
        now_iso: str = datetime.now(timezone.utc).isoformat()
        try:
            cursor = self.db.execute(
                "DELETE FROM translation_cache WHERE expires_at < ?",
                (now_iso,),
            )
            return int(cursor.rowcount if cursor.rowcount is not None else 0)
        except DatabaseError as exc:
            raise DatabaseError("Failed to delete expired cache rows.", str(exc)) from exc

    def delete_all(self) -> None:
        """Delete all rows from translation cache table."""
        try:
            self.db.execute("DELETE FROM translation_cache")
        except DatabaseError as exc:
            raise DatabaseError("Failed to clear translation cache.", str(exc)) from exc

    def count(self) -> int:
        """Count all cache rows.

        Returns:
            int: Cache table row count.
        """
        try:
            row = self.db.fetchone("SELECT COUNT(*) AS count FROM translation_cache")
            return int(row["count"]) if row is not None else 0
        except DatabaseError as exc:
            raise DatabaseError("Failed to count cache rows.", str(exc)) from exc
