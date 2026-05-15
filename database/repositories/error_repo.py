"""Error repository for application error log records."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone

from core.exceptions import DatabaseError
from database.db_manager import DatabaseManager

logger = logging.getLogger(__name__)


class ErrorRepository:
    """Provide CRUD operations for error_log table."""

    def __init__(self, db: DatabaseManager) -> None:
        """Initialize repository with database manager.

        Args:
            db: Database manager singleton.
        """
        self.db: DatabaseManager = db

    def create(
        self,
        error_type: str,
        error_message: str,
        stack_trace: str = "",
        context: str = "",
    ) -> None:
        """Insert a new error log entry.

        Args:
            error_type: Error type label.
            error_message: Error message text.
            stack_trace: Full traceback string.
            context: JSON context string.
        """
        now_iso: str = datetime.now(timezone.utc).isoformat()

        if context.strip():
            try:
                json.loads(context)
                context_payload: str = context
            except json.JSONDecodeError:
                context_payload = json.dumps({"context": context}, ensure_ascii=False)
        else:
            context_payload = "{}"

        try:
            self.db.execute(
                """
                INSERT INTO error_log (error_type, error_message, stack_trace, context, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (error_type, error_message, stack_trace, context_payload, now_iso),
            )
        except DatabaseError as exc:
            raise DatabaseError("Failed to insert error log entry.", str(exc)) from exc

    def get_recent(self, limit: int = 50) -> list[dict[str, object]]:
        """Fetch recent error logs ordered by newest first.

        Args:
            limit: Maximum number of rows.

        Returns:
            list[dict[str, object]]: Recent error rows.
        """
        safe_limit: int = max(1, limit)
        try:
            rows = self.db.fetchall(
                """
                SELECT id, error_type, error_message, stack_trace, context, created_at
                FROM error_log
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (safe_limit,),
            )
            return [dict(row) for row in rows]
        except DatabaseError as exc:
            raise DatabaseError("Failed to fetch recent error logs.", str(exc)) from exc

    def delete_older_than(self, days: int) -> int:
        """Delete error logs older than threshold days.

        Args:
            days: Threshold in days.

        Returns:
            int: Number of rows deleted.
        """
        cutoff: str = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        try:
            cursor = self.db.execute(
                "DELETE FROM error_log WHERE created_at < ?",
                (cutoff,),
            )
            return int(cursor.rowcount if cursor.rowcount is not None else 0)
        except DatabaseError as exc:
            raise DatabaseError("Failed deleting old error logs.", str(exc)) from exc

    def delete_all(self) -> None:
        """Delete all error log rows."""
        try:
            self.db.execute("DELETE FROM error_log")
        except DatabaseError as exc:
            raise DatabaseError("Failed clearing error logs.", str(exc)) from exc

    def count(self) -> int:
        """Count total error log rows.

        Returns:
            int: Row count.
        """
        try:
            row = self.db.fetchone("SELECT COUNT(*) AS count FROM error_log")
            return int(row["count"]) if row is not None else 0
        except DatabaseError as exc:
            raise DatabaseError("Failed counting error log rows.", str(exc)) from exc
