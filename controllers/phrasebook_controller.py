"""Controller for phrase book persistence and import workflows."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from PyQt6.QtCore import QObject, pyqtSignal

from core.exceptions import DatabaseError
from database.db_manager import DatabaseManager
from models.phrase import Phrase

logger = logging.getLogger(__name__)


class PhrasebookController(QObject):
    """Manage phrase book entries and starred import operations."""

    phrasebook_updated = pyqtSignal()

    def __init__(self, db: DatabaseManager) -> None:
        """Initialize phrasebook controller.

        Args:
            db: Database manager instance.
        """
        super().__init__()
        self._db: DatabaseManager = db
        self._phrase_repo: DatabaseManager = db

    def get_all(self, category: str = "", search: str = "") -> list[Phrase]:
        """Fetch phrase book entries with optional category and search filters.

        Args:
            category: Optional category filter.
            search: Optional search text.

        Returns:
            list[Phrase]: Matching phrase entries.
        """
        sql: str = (
            "SELECT id, hinglish_phrase, english_phrase, category, created_at "
            "FROM phrase_book"
        )
        conditions: list[str] = []
        params: list[object] = []

        if category.strip():
            conditions.append("category = ?")
            params.append(category.strip())

        if search.strip():
            like_value: str = f"%{search.strip()}%"
            conditions.append(
                "(hinglish_phrase LIKE ? OR english_phrase LIKE ? OR category LIKE ?)"
            )
            params.extend([like_value, like_value, like_value])

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        sql += " ORDER BY created_at DESC"

        try:
            rows = self._phrase_repo.fetchall(sql, tuple(params))
            return [Phrase.from_db_row(tuple(row)) for row in rows]
        except DatabaseError as exc:
            logger.error("Failed to fetch phrasebook entries: %s", exc)
            return []

    def add(
        self,
        hinglish_phrase: str,
        english_phrase: str,
        category: str = "general",
    ) -> None:
        """Insert a phrase pair into phrase book.

        Args:
            hinglish_phrase: Source phrase.
            english_phrase: Target phrase.
            category: Phrase category.

        Raises:
            ValueError: If required text is empty.
        """
        clean_hinglish: str = hinglish_phrase.strip()
        clean_english: str = english_phrase.strip()
        clean_category: str = category.strip() or "general"

        if not clean_hinglish or not clean_english:
            raise ValueError("Both hinglish_phrase and english_phrase are required")

        created_at: str = datetime.now(timezone.utc).isoformat()
        try:
            self._phrase_repo.execute(
                """
                INSERT INTO phrase_book (hinglish_phrase, english_phrase, category, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (clean_hinglish, clean_english, clean_category, created_at),
            )
            self.phrasebook_updated.emit()
        except DatabaseError as exc:
            logger.error("Failed to add phrasebook entry: %s", exc)

    def delete(self, phrase_id: int) -> None:
        """Delete phrase entry by id.

        Args:
            phrase_id: Phrase id.
        """
        try:
            self._phrase_repo.execute("DELETE FROM phrase_book WHERE id = ?", (phrase_id,))
            self.phrasebook_updated.emit()
        except DatabaseError as exc:
            logger.error("Failed to delete phrasebook entry: %s", exc)

    def get_categories(self) -> list[str]:
        """Return distinct phrase categories.

        Returns:
            list[str]: Distinct category names.
        """
        try:
            rows = self._phrase_repo.fetchall(
                """
                SELECT DISTINCT category
                FROM phrase_book
                WHERE category IS NOT NULL AND TRIM(category) != ''
                ORDER BY category COLLATE NOCASE
                """
            )
            return [str(row["category"]) for row in rows]
        except DatabaseError as exc:
            logger.error("Failed to fetch phrase categories: %s", exc)
            return []

    def get_count(self) -> int:
        """Return total phrase book row count.

        Returns:
            int: Phrase count.
        """
        try:
            row = self._phrase_repo.fetchone("SELECT COUNT(*) AS count FROM phrase_book")
            return int(row["count"]) if row is not None else 0
        except DatabaseError as exc:
            logger.error("Failed to count phrasebook entries: %s", exc)
            return 0

    def import_from_starred(self, history_controller: object) -> int:
        """Import starred translations into phrase book if missing.

        Args:
            history_controller: History controller exposing ``get_starred``.

        Returns:
            int: Number of newly inserted phrase rows.
        """
        try:
            starred_entries = getattr(history_controller, "get_starred")()
        except (AttributeError, TypeError) as exc:
            logger.error("Invalid history_controller passed to import_from_starred: %s", exc)
            return 0

        inserted_count: int = 0
        for entry in starred_entries:
            hinglish_phrase: str = str(getattr(entry, "hinglish_text", "")).strip()
            english_phrase: str = str(getattr(entry, "english_text", "")).strip()
            if not hinglish_phrase or not english_phrase:
                continue

            try:
                existing = self._phrase_repo.fetchone(
                    """
                    SELECT id
                    FROM phrase_book
                    WHERE hinglish_phrase = ? AND english_phrase = ?
                    LIMIT 1
                    """,
                    (hinglish_phrase, english_phrase),
                )
                if existing is not None:
                    continue

                created_at: str = datetime.now(timezone.utc).isoformat()
                self._phrase_repo.execute(
                    """
                    INSERT INTO phrase_book (hinglish_phrase, english_phrase, category, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (hinglish_phrase, english_phrase, "starred", created_at),
                )
                inserted_count += 1
            except DatabaseError as exc:
                logger.error("Failed to import starred phrase: %s", exc)

        if inserted_count > 0:
            self.phrasebook_updated.emit()

        return inserted_count
