"""Translation repository for CRUD and analytics queries."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from core.exceptions import DatabaseError
from database.db_manager import DatabaseManager
from models.translation import Translation

logger = logging.getLogger(__name__)


class TranslationRepository:
    """Provide persistence and query operations for translations."""

    def __init__(self, db: DatabaseManager) -> None:
        """Initialize repository with database manager.

        Args:
            db: Database manager singleton.
        """
        self.db: DatabaseManager = db

    def create(self, translation: Translation) -> int:
        """Insert a translation row and return new row id.

        Args:
            translation: Translation model.

        Returns:
            int: Inserted row id.
        """
        sql: str = (
            "INSERT INTO translations (hinglish_text, english_text, source_app, "
            "source_window_title, confidence_score, engine_used, latency_ms, "
            "is_starred, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
        )
        params: tuple[object, ...] = (
            translation.hinglish_text,
            translation.english_text,
            translation.source_app,
            translation.source_window_title,
            translation.confidence_score,
            translation.engine_used,
            translation.latency_ms,
            1 if translation.is_starred else 0,
            translation.created_at.isoformat(),
        )

        try:
            cursor = self.db.execute(sql, params)
            translation_id: int = int(cursor.lastrowid or 0)
            if translation_id <= 0:
                raise DatabaseError("Failed to create translation.", "No row id returned.")
            return translation_id
        except DatabaseError:
            raise
        except (TypeError, ValueError) as exc:
            raise DatabaseError("Failed to create translation.", str(exc)) from exc

    def update_starred(self, translation_id: int, is_starred: bool) -> None:
        """Update translation starred flag.

        Args:
            translation_id: Translation row id.
            is_starred: Starred state.
        """
        try:
            self.db.execute(
                "UPDATE translations SET is_starred = ? WHERE id = ?",
                (1 if is_starred else 0, translation_id),
            )
        except DatabaseError as exc:
            raise DatabaseError("Failed to update starred flag.", str(exc)) from exc

    def delete(self, translation_id: int) -> None:
        """Delete translation row by id.

        Args:
            translation_id: Translation row id.
        """
        try:
            self.db.execute("DELETE FROM translations WHERE id = ?", (translation_id,))
        except DatabaseError as exc:
            raise DatabaseError("Failed to delete translation row.", str(exc)) from exc

    def delete_all(self) -> None:
        """Delete all translation rows."""
        try:
            self.db.execute("DELETE FROM translations")
        except DatabaseError as exc:
            raise DatabaseError("Failed to delete all translations.", str(exc)) from exc

    def delete_older_than(self, days: int) -> int:
        """Delete translations older than given days.

        Args:
            days: Age threshold in days.

        Returns:
            int: Number of rows deleted.
        """
        cutoff: str = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        try:
            cursor = self.db.execute(
                "DELETE FROM translations WHERE created_at < ?",
                (cutoff,),
            )
            return int(cursor.rowcount if cursor.rowcount is not None else 0)
        except DatabaseError as exc:
            raise DatabaseError("Failed to delete old translations.", str(exc)) from exc

    def get_by_id(self, translation_id: int) -> Translation | None:
        """Fetch translation by row id.

        Args:
            translation_id: Translation row id.

        Returns:
            Translation | None: Translation model when found.
        """
        try:
            row = self.db.fetchone(
                """
                SELECT id, hinglish_text, english_text, source_app, source_window_title,
                       confidence_score, engine_used, latency_ms, is_starred, created_at
                FROM translations
                WHERE id = ?
                """,
                (translation_id,),
            )
            return Translation.from_db_row(tuple(row)) if row is not None else None
        except DatabaseError as exc:
            raise DatabaseError("Failed to fetch translation by id.", str(exc)) from exc

    def get_recent(self, limit: int = 5) -> list[Translation]:
        """Fetch recent translations ordered by latest first.

        Args:
            limit: Number of rows to return.

        Returns:
            list[Translation]: Translation list.
        """
        safe_limit: int = max(1, limit)
        try:
            rows = self.db.fetchall(
                """
                SELECT id, hinglish_text, english_text, source_app, source_window_title,
                       confidence_score, engine_used, latency_ms, is_starred, created_at
                FROM translations
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (safe_limit,),
            )
            return [Translation.from_db_row(tuple(row)) for row in rows]
        except DatabaseError as exc:
            raise DatabaseError("Failed to fetch recent translations.", str(exc)) from exc

    def get_starred(self) -> list[Translation]:
        """Fetch all starred translations ordered by latest first.

        Returns:
            list[Translation]: Starred translation list.
        """
        try:
            rows = self.db.fetchall(
                """
                SELECT id, hinglish_text, english_text, source_app, source_window_title,
                       confidence_score, engine_used, latency_ms, is_starred, created_at
                FROM translations
                WHERE is_starred = 1
                ORDER BY created_at DESC
                """
            )
            return [Translation.from_db_row(tuple(row)) for row in rows]
        except DatabaseError as exc:
            raise DatabaseError("Failed to fetch starred translations.", str(exc)) from exc

    def count_today(self) -> int:
        """Count translations created today in UTC.

        Returns:
            int: Today row count.
        """
        today: str = datetime.now(timezone.utc).date().isoformat()
        try:
            row = self.db.fetchone(
                "SELECT COUNT(*) AS count FROM translations WHERE date(created_at) = date(?)",
                (today,),
            )
            return int(row["count"]) if row is not None else 0
        except DatabaseError as exc:
            raise DatabaseError("Failed to count today's translations.", str(exc)) from exc

    def count_this_week(self) -> int:
        """Count translations from current week start Monday until now.

        Returns:
            int: Week row count.
        """
        now_utc: datetime = datetime.now(timezone.utc)
        week_start: datetime = (now_utc - timedelta(days=now_utc.weekday())).replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        )

        try:
            row = self.db.fetchone(
                """
                SELECT COUNT(*) AS count
                FROM translations
                WHERE created_at >= ? AND created_at <= ?
                """,
                (week_start.isoformat(), now_utc.isoformat()),
            )
            return int(row["count"]) if row is not None else 0
        except DatabaseError as exc:
            raise DatabaseError("Failed to count weekly translations.", str(exc)) from exc

    def count_all(self) -> int:
        """Count all translations.

        Returns:
            int: Total row count.
        """
        try:
            row = self.db.fetchone("SELECT COUNT(*) AS count FROM translations")
            return int(row["count"]) if row is not None else 0
        except DatabaseError as exc:
            raise DatabaseError("Failed to count all translations.", str(exc)) from exc

    def search(
        self,
        query: str,
        source_app: str = "",
        date_from: str = "",
        date_to: str = "",
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Translation], int]:
        """Search translations with text and optional filters.

        Args:
            query: Search query for text fields.
            source_app: Optional source app filter.
            date_from: Optional lower date bound in ISO date form.
            date_to: Optional upper date bound in ISO date form.
            page: Page number starting at one.
            page_size: Rows per page.

        Returns:
            tuple[list[Translation], int]: Paged rows and total count.
        """
        try:
            conditions: list[str] = []
            params: list[object] = []

            stripped_query: str = query.strip()
            if stripped_query:
                like_value: str = f"%{stripped_query}%"
                conditions.append("(hinglish_text LIKE ? OR english_text LIKE ?)")
                params.extend([like_value, like_value])

            stripped_source_app: str = source_app.strip()
            if stripped_source_app:
                conditions.append("source_app = ?")
                params.append(stripped_source_app)

            stripped_date_from: str = date_from.strip()
            if stripped_date_from:
                conditions.append("date(created_at) >= date(?)")
                params.append(stripped_date_from)

            stripped_date_to: str = date_to.strip()
            if stripped_date_to:
                conditions.append("date(created_at) <= date(?)")
                params.append(stripped_date_to)

            where_clause: str = ""
            if conditions:
                where_clause = f" WHERE {' AND '.join(conditions)}"

            count_sql: str = f"SELECT COUNT(*) AS count FROM translations{where_clause}"
            count_row = self.db.fetchone(count_sql, tuple(params))
            total_count: int = int(count_row["count"]) if count_row is not None else 0

            safe_page: int = max(1, page)
            safe_page_size: int = max(1, min(page_size, 500))
            offset: int = (safe_page - 1) * safe_page_size

            search_sql: str = (
                "SELECT id, hinglish_text, english_text, source_app, source_window_title, "
                "confidence_score, engine_used, latency_ms, is_starred, created_at "
                f"FROM translations{where_clause} "
                "ORDER BY created_at DESC LIMIT ? OFFSET ?"
            )

            rows = self.db.fetchall(
                search_sql,
                tuple(params + [safe_page_size, offset]),
            )
            translations: list[Translation] = [
                Translation.from_db_row(tuple(row)) for row in rows
            ]
            return translations, total_count
        except DatabaseError as exc:
            raise DatabaseError("Failed searching translations.", str(exc)) from exc

    def get_distinct_source_apps(self) -> list[str]:
        """Return distinct source application names.

        Returns:
            list[str]: Distinct source app values.
        """
        try:
            rows = self.db.fetchall(
                """
                SELECT DISTINCT source_app
                FROM translations
                WHERE source_app IS NOT NULL AND TRIM(source_app) != ''
                ORDER BY source_app COLLATE NOCASE
                """
            )
            return [str(row["source_app"]) for row in rows]
        except DatabaseError as exc:
            raise DatabaseError("Failed fetching distinct source apps.", str(exc)) from exc
