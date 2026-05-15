"""Translation model for persisted translation records."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


@dataclass
class Translation:
    """Represents one translated text event."""

    id: int | None = None
    hinglish_text: str = ""
    english_text: str = ""
    source_app: str = ""
    source_window_title: str = ""
    confidence_score: float = 0.0
    engine_used: str = "google"
    latency_ms: int = 0
    is_starred: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_db_row(cls, row: tuple[object, ...]) -> "Translation":
        """Build a Translation instance from a SQLite row tuple.

        Args:
            row: Raw row tuple with translations table column order.

        Returns:
            Translation: Parsed translation instance.
        """
        created_at_raw: object = row[9] if len(row) > 9 else datetime.now(timezone.utc)
        created_at: datetime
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
            hinglish_text=str(row[1] or ""),
            english_text=str(row[2] or ""),
            source_app=str(row[3] or ""),
            source_window_title=str(row[4] or ""),
            confidence_score=float(row[5] or 0.0),
            engine_used=str(row[6] or "google"),
            latency_ms=int(row[7] or 0),
            is_starred=bool(row[8]),
            created_at=created_at,
        )

    def to_dict(self) -> dict[str, object]:
        """Serialize translation to dictionary.

        Returns:
            dict[str, object]: Serializable dictionary.
        """
        return {
            "id": self.id,
            "hinglish_text": self.hinglish_text,
            "english_text": self.english_text,
            "source_app": self.source_app,
            "source_window_title": self.source_window_title,
            "confidence_score": self.confidence_score,
            "engine_used": self.engine_used,
            "latency_ms": self.latency_ms,
            "is_starred": self.is_starred,
            "created_at": self.created_at.isoformat(),
        }
