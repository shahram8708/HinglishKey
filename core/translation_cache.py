"""In memory LRU translation cache with TTL and SQLite persistence support."""

from __future__ import annotations

import collections
import logging
import time
from datetime import datetime, timedelta, timezone

from database.repositories.cache_repo import CacheRepository
from utils.constants import CACHE_TTL_SECONDS, MAX_CACHE_SIZE
from utils.text_utils import normalize_for_cache

logger = logging.getLogger(__name__)


class TranslationCache:
    """Maintain an LRU cache for completed translations."""

    def __init__(
        self,
        max_size: int = MAX_CACHE_SIZE,
        ttl_seconds: int = CACHE_TTL_SECONDS,
    ) -> None:
        """Initialize cache store.

        Args:
            max_size: Maximum number of entries retained in memory.
            ttl_seconds: Entry time to live in seconds.
        """
        self._cache: collections.OrderedDict[str, tuple[str, float]] = collections.OrderedDict()
        self._max_size: int = max(1, int(max_size))
        self._ttl: int = max(1, int(ttl_seconds))
        self._hits: int = 0
        self._misses: int = 0

    def get(self, text: str) -> str | None:
        """Retrieve translation from cache if present and unexpired.

        Args:
            text: Source text.

        Returns:
            str | None: Cached translation when found and valid.
        """
        key: str = normalize_for_cache(text)
        entry: tuple[str, float] | None = self._cache.get(key)
        if entry is None:
            self._misses += 1
            return None

        translation, created_ts = entry
        age_seconds: float = time.time() - created_ts
        if age_seconds > self._ttl:
            del self._cache[key]
            self._misses += 1
            return None

        self._cache.move_to_end(key)
        self._hits += 1
        return translation

    def set(self, text: str, translation: str) -> None:
        """Store translation in cache and enforce LRU size policy.

        Args:
            text: Source text.
            translation: Translation output.
        """
        key: str = normalize_for_cache(text)
        if key in self._cache:
            self._cache.move_to_end(key)

        self._cache[key] = (translation, time.time())
        if len(self._cache) > self._max_size:
            self._cache.popitem(last=False)

    def load_from_db(self, cache_repo: CacheRepository) -> int:
        """Load all non expired cache rows from persistence layer.

        Args:
            cache_repo: Cache repository.

        Returns:
            int: Number of loaded entries.
        """
        loaded_count: int = 0
        rows: list[dict[str, object]] = cache_repo.get_all_valid()
        for row in rows:
            key: str = str(row.get("hinglish_key", "")).strip()
            value: str = str(row.get("english_value", ""))
            expires_at_raw: str = str(row.get("expires_at", ""))
            if not key:
                continue

            created_ts: float = time.time()
            try:
                expires_at_dt: datetime = datetime.fromisoformat(expires_at_raw)
                if expires_at_dt.tzinfo is None:
                    expires_at_dt = expires_at_dt.replace(tzinfo=timezone.utc)
                created_dt: datetime = expires_at_dt - timedelta(seconds=self._ttl)
                created_ts = created_dt.timestamp()
            except ValueError:
                logger.debug("Unable to parse expires_at for cache key %s", key)

            self._cache[key] = (value, created_ts)
            loaded_count += 1

        while len(self._cache) > self._max_size:
            self._cache.popitem(last=False)

        return loaded_count

    def persist_to_db(self, cache_repo: CacheRepository) -> int:
        """Persist in memory cache entries into SQLite repository.

        Args:
            cache_repo: Cache repository.

        Returns:
            int: Number of persisted entries.
        """
        persisted_count: int = 0
        now_ts: float = time.time()

        for key, (value, created_ts) in list(self._cache.items()):
            elapsed_seconds: float = max(0.0, now_ts - created_ts)
            remaining_ttl: float = max(0.0, self._ttl - elapsed_seconds)
            if remaining_ttl <= 0:
                continue

            expires_at: datetime = datetime.now(timezone.utc) + timedelta(
                seconds=remaining_ttl
            )
            cache_repo.create_or_update(key, value, expires_at.isoformat())
            persisted_count += 1

        return persisted_count

    def stats(self) -> dict[str, float | int]:
        """Return cache metrics snapshot.

        Returns:
            dict[str, float | int]: Hits, misses, current size, and hit rate.
        """
        total_requests: int = self._hits + self._misses
        hit_rate: float = self._hits / max(1, total_requests)
        return {
            "hits": self._hits,
            "misses": self._misses,
            "size": len(self._cache),
            "hit_rate": hit_rate,
        }

    def clear(self) -> None:
        """Clear cache entries and reset metrics."""
        self._cache.clear()
        self._hits = 0
        self._misses = 0
