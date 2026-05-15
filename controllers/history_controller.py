"""Controller for translation history CRUD and analytics access."""

from __future__ import annotations

import logging

from PyQt6.QtCore import QObject, pyqtSignal

from core.exceptions import DatabaseError
from database.db_manager import DatabaseManager
from database.repositories.translation_repo import TranslationRepository
from models.translation import Translation

logger = logging.getLogger(__name__)


class HistoryController(QObject):
    """Expose history operations for UI and application workflows."""

    history_updated = pyqtSignal()

    def __init__(self, db: DatabaseManager) -> None:
        """Initialize history controller.

        Args:
            db: Database manager instance.
        """
        super().__init__()
        self._repo: TranslationRepository = TranslationRepository(db)

    def get_recent(self, limit: int = 5) -> list[Translation]:
        """Get recently translated entries.

        Args:
            limit: Maximum number of items.

        Returns:
            list[Translation]: Recent translations.
        """
        try:
            return self._repo.get_recent(limit)
        except DatabaseError as exc:
            logger.error("Failed to fetch recent history: %s", exc)
            return []

    def search(
        self,
        query: str,
        source_app: str = "",
        date_from: str = "",
        date_to: str = "",
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Translation], int]:
        """Search history entries with optional filters.

        Args:
            query: Free text query.
            source_app: Optional source app filter.
            date_from: Optional ISO date lower bound.
            date_to: Optional ISO date upper bound.
            page: Page number.
            page_size: Requested rows per page.

        Returns:
            tuple[list[Translation], int]: Matching entries and total count.
        """
        try:
            return self._repo.search(
                query=query,
                source_app=source_app,
                date_from=date_from,
                date_to=date_to,
                page=page,
                page_size=page_size,
            )
        except DatabaseError as exc:
            logger.error("Failed to search history: %s", exc)
            return [], 0

    def toggle_star(self, translation_id: int, current_starred: bool) -> None:
        """Flip starred state for a translation entry.

        Args:
            translation_id: Translation record id.
            current_starred: Current starred flag.
        """
        try:
            self._repo.update_starred(translation_id, not current_starred)
            self.history_updated.emit()
        except DatabaseError as exc:
            logger.error("Failed to toggle star state: %s", exc)

    def delete_entry(self, translation_id: int) -> None:
        """Delete one translation history entry.

        Args:
            translation_id: Translation record id.
        """
        try:
            self._repo.delete(translation_id)
            self.history_updated.emit()
        except DatabaseError as exc:
            logger.error("Failed to delete history entry: %s", exc)

    def delete_all(self, confirm: bool = False) -> None:
        """Delete all translation history entries.

        Args:
            confirm: Must be True to authorize full deletion.

        Raises:
            ValueError: If confirmation flag is not provided.
        """
        if not confirm:
            raise ValueError("delete_all requires confirm=True")

        try:
            self._repo.delete_all()
            self.history_updated.emit()
        except DatabaseError as exc:
            logger.error("Failed to delete all history entries: %s", exc)

    def get_starred(self) -> list[Translation]:
        """Get all starred history entries.

        Returns:
            list[Translation]: Starred translations.
        """
        try:
            return self._repo.get_starred()
        except DatabaseError as exc:
            logger.error("Failed to fetch starred entries: %s", exc)
            return []

    def get_distinct_source_apps(self) -> list[str]:
        """Get distinct source application names from history.

        Returns:
            list[str]: Source app names.
        """
        try:
            return self._repo.get_distinct_source_apps()
        except DatabaseError as exc:
            logger.error("Failed to fetch source app list: %s", exc)
            return []

    def get_stats(self) -> dict[str, int]:
        """Get history count statistics.

        Returns:
            dict[str, int]: Today, this week, and all time counts.
        """
        try:
            return {
                "today": self._repo.count_today(),
                "this_week": self._repo.count_this_week(),
                "all_time": self._repo.count_all(),
            }
        except DatabaseError as exc:
            logger.error("Failed to fetch history statistics: %s", exc)
            return {"today": 0, "this_week": 0, "all_time": 0}
