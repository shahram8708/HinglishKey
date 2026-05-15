"""Tests for TranslationCache.

Verifies LRU eviction, TTL expiry, normalization, persistence, and thread safety of
in-memory cache behavior.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

from core.translation_cache import TranslationCache


def test_set_and_get_basic() -> None:
    cache = TranslationCache()
    cache.set("kal milte hain", "let us meet tomorrow")
    value = cache.get("kal milte hain")
    assert value == "let us meet tomorrow", "Cache should return the value that was set"


def test_get_nonexistent_key_returns_none() -> None:
    cache = TranslationCache()
    value = cache.get("this key does not exist")
    assert value is None, "Missing cache key should return None"


def test_key_normalization() -> None:
    cache = TranslationCache()
    cache.set("  Kal Milte Hain  ", "lets meet tomorrow")
    value = cache.get("kal milte hain")
    assert value == "lets meet tomorrow", "Set and get should both normalize cache keys"


def test_lru_eviction_when_full() -> None:
    cache = TranslationCache(max_size=3)
    cache.set("key1", "value1")
    cache.set("key2", "value2")
    cache.set("key3", "value3")

    _ = cache.get("key1")
    cache.set("key4", "value4")

    assert cache.get("key2") is None, "Least recently used key should be evicted"
    assert cache.get("key1") is not None, "Recently used key should remain in cache"
    assert cache.get("key4") is not None, "Newly inserted key should exist in cache"


def test_lru_order_update_on_get() -> None:
    cache = TranslationCache(max_size=2)
    cache.set("key1", "value1")
    cache.set("key2", "value2")

    _ = cache.get("key1")
    cache.set("key3", "value3")

    assert cache.get("key1") is not None, "Accessing key1 should keep it in cache"
    assert cache.get("key2") is None, "key2 should be evicted after key3 insertion"


def test_ttl_expiry_evicts_stale_entries() -> None:
    cache = TranslationCache(ttl_seconds=1)
    cache.set("key", "value")
    assert cache.get("key") == "value", "Entry should be available immediately after set"
    time.sleep(1.1)
    assert cache.get("key") is None, "Expired cache entry should be evicted on access"


def test_cache_size_does_not_exceed_max() -> None:
    cache = TranslationCache(max_size=10)
    for index in range(20):
        cache.set(f"key{index}", f"value{index}")
    assert len(cache._cache) <= 10, "Cache size must never exceed max_size"


def test_stats_hit_count_increments() -> None:
    cache = TranslationCache()
    cache.set("key", "value")

    _ = cache.get("key")
    _ = cache.get("key")
    _ = cache.get("key")

    stats = cache.stats()
    assert stats["hits"] == 3, "Hit count should increase for each successful get"
    assert stats["misses"] == 0, "Miss count should remain zero with no misses"


def test_stats_miss_count_increments() -> None:
    cache = TranslationCache()
    _ = cache.get("missing1")
    _ = cache.get("missing2")

    stats = cache.stats()
    assert stats["misses"] == 2, "Miss count should increase for each failed get"
    assert stats["hits"] == 0, "Hit count should remain zero with no hits"


def test_stats_hit_rate_calculation() -> None:
    cache = TranslationCache()
    cache.set("key", "value")
    _ = cache.get("key")
    _ = cache.get("missing")

    stats = cache.stats()
    assert stats["hit_rate"] == 0.5, "Hit rate must be hits / (hits + misses)"


def test_clear_resets_cache_and_stats() -> None:
    cache = TranslationCache()
    for index in range(5):
        cache.set(f"key{index}", f"value{index}")

    _ = cache.get("key0")
    _ = cache.get("key1")
    _ = cache.get("key2")

    cache.clear()

    stats = cache.stats()
    assert len(cache._cache) == 0, "Cache entries should be empty after clear"
    assert stats["hits"] == 0, "Hit count should reset to zero after clear"
    assert stats["misses"] == 0, "Miss count should reset to zero after clear"


def test_persist_and_load_from_db(cache_repo) -> None:  # type: ignore[no-untyped-def]
    cache = TranslationCache(max_size=20)
    samples = {
        "key1": "value1",
        "key2": "value2",
        "key3": "value3",
        "key4": "value4",
        "key5": "value5",
    }
    for key, value in samples.items():
        cache.set(key, value)

    persisted_count = cache.persist_to_db(cache_repo)
    assert persisted_count == 5, "All cache entries should be persisted to database"

    new_cache = TranslationCache(max_size=20)
    loaded_count = new_cache.load_from_db(cache_repo)
    assert loaded_count == 5, "All persisted entries should be loaded into new cache"

    for key, expected_value in samples.items():
        value = new_cache.get(key)
        assert value == expected_value, "Loaded cache entry should match original value"


def test_load_from_db_skips_expired_entries(cache_repo) -> None:  # type: ignore[no-untyped-def]
    expired_key = "expired_key"
    expired_value = "expired_value"
    past_timestamp = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

    cache_repo.create_or_update(expired_key, expired_value, expires_at=past_timestamp)

    cache = TranslationCache()
    loaded_count = cache.load_from_db(cache_repo)

    assert loaded_count == 0, "Expired entries should not be loaded from database"
    assert cache.get(expired_key) is None, "Expired cache entry should not be retrievable"


def test_concurrent_set_and_get_thread_safety() -> None:
    cache = TranslationCache(max_size=200)
    errors: list[Exception] = []

    def writer(thread_index: int) -> None:
        try:
            for item_index in range(10):
                key = f"writer_{thread_index}_{item_index}"
                value = f"value_{thread_index}_{item_index}"
                cache.set(key, value)
        except Exception as exc:
            errors.append(exc)

    def reader(thread_index: int) -> None:
        try:
            for item_index in range(10):
                key = f"writer_{thread_index}_{item_index}"
                _ = cache.get(key)
        except Exception as exc:
            errors.append(exc)

    threads: list[threading.Thread] = []
    for index in range(10):
        threads.append(threading.Thread(target=writer, args=(index,)))
        threads.append(threading.Thread(target=reader, args=(index,)))

    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors, "Concurrent set and get operations should not raise exceptions"
    assert len(cache._cache) <= cache._max_size, "Cache size should not exceed max_size"
