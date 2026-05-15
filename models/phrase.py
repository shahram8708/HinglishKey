"""Phrase book model for custom user saved phrase pairs."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


@dataclass
class Phrase:
    """Represents one phrase book row."""

    id: int | None = None
    hinglish_phrase: str = ""
    english_phrase: str = ""
    category: str = "general"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_db_row(cls, row: tuple[object, ...]) -> "Phrase":
        """Build a phrase model from a SQLite row tuple.

        Args:
            row: Raw phrase table row tuple.

        Returns:
            Phrase: Parsed phrase instance.
        """
        created_at_raw: object = row[4] if len(row) > 4 else datetime.now(timezone.utc)
        if isinstance(created_at_raw, datetime):
            created_at = created_at_raw
        elif isinstance(created_at_raw, str):
            try:
                created_at = datetime.fromisoformat(created_at_raw)
            except ValueError:
                created_at = datetime.now(timezone.utc)
        else:
            created_at = datetime.now(timezone.utc)

        return cls(
            id=int(row[0]) if row[0] is not None else None,
            hinglish_phrase=str(row[1] or ""),
            english_phrase=str(row[2] or ""),
            category=str(row[3] or "general"),
            created_at=created_at,
        )

    def to_dict(self) -> dict[str, object]:
        """Serialize phrase model to dictionary.

        Returns:
            dict[str, object]: Serializable phrase dictionary.
        """
        return {
            "id": self.id,
            "hinglish_phrase": self.hinglish_phrase,
            "english_phrase": self.english_phrase,
            "category": self.category,
            "created_at": self.created_at.isoformat(),
        }
