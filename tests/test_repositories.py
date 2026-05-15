"""Tests for all database repositories.

Verifies CRUD operations, pagination, search, and data integrity using an in-memory
SQLite database.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone

from models.settings_model import SettingsModel


def _translation_copy(sample_translation, **changes):  # type: ignore[no-untyped-def]
    """Return a modified copy of the sample translation.

    Args:
        sample_translation: Base translation fixture.
        changes: Field changes for the copied object.

    Returns:
        object: Updated translation instance.
    """
    return replace(sample_translation, **changes)


def test_create_translation_returns_id(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    translation_id = translation_repo.create(sample_translation)
    assert isinstance(translation_id, int), "Repository create should return an integer id"
    assert translation_id > 0, "Repository create should return an id greater than zero"


def test_create_and_get_by_id(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    translation_id = translation_repo.create(sample_translation)
    result = translation_repo.get_by_id(translation_id)
    assert result is not None, "Created translation should be retrievable by id"
    assert (
        result.hinglish_text == sample_translation.hinglish_text
    ), "Fetched Hinglish text should match inserted value"
    assert (
        result.english_text == sample_translation.english_text
    ), "Fetched English text should match inserted value"


def test_get_by_id_not_found_returns_none(translation_repo) -> None:  # type: ignore[no-untyped-def]
    result = translation_repo.get_by_id(999999)
    assert result is None, "Unknown translation id should return None"


def test_update_starred_true(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    translation_id = translation_repo.create(sample_translation)
    translation_repo.update_starred(translation_id, True)
    result = translation_repo.get_by_id(translation_id)
    assert result is not None, "Updated translation should still exist"
    assert result.is_starred is True, "update_starred(True) should set is_starred to True"


def test_update_starred_false(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    starred_translation = _translation_copy(sample_translation, is_starred=True)
    translation_id = translation_repo.create(starred_translation)
    translation_repo.update_starred(translation_id, False)
    result = translation_repo.get_by_id(translation_id)
    assert result is not None, "Updated translation should still exist"
    assert result.is_starred is False, "update_starred(False) should set is_starred to False"


def test_delete_translation(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    translation_id = translation_repo.create(sample_translation)
    translation_repo.delete(translation_id)
    result = translation_repo.get_by_id(translation_id)
    assert result is None, "Deleted translation should not be retrievable"


def test_delete_all(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    for index in range(5):
        translation_repo.create(
            _translation_copy(sample_translation, hinglish_text=f"kal milte hain {index}")
        )
    translation_repo.delete_all()
    assert translation_repo.count_all() == 0, "delete_all should remove every translation row"


def test_count_all(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    for index in range(3):
        translation_repo.create(
            _translation_copy(sample_translation, hinglish_text=f"sample {index}")
        )
    assert translation_repo.count_all() == 3, "count_all should return the total row count"


def test_count_today(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    for index in range(3):
        translation_repo.create(
            _translation_copy(
                sample_translation,
                hinglish_text=f"today {index}",
                created_at=datetime.utcnow(),
            )
        )

    translation_repo.create(
        _translation_copy(
            sample_translation,
            hinglish_text="yesterday item",
            created_at=datetime.utcnow() - timedelta(days=1),
        )
    )

    assert translation_repo.count_today() == 3, "count_today should include only rows from today"


def test_get_recent_returns_correct_limit(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    for index in range(10):
        translation_repo.create(
            _translation_copy(sample_translation, hinglish_text=f"recent {index}")
        )
    recent = translation_repo.get_recent(limit=5)
    assert len(recent) == 5, "get_recent should honor the provided limit"


def test_get_recent_ordered_newest_first(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    base_time = datetime.utcnow()
    oldest = _translation_copy(
        sample_translation,
        hinglish_text="oldest",
        created_at=base_time - timedelta(seconds=10),
    )
    middle = _translation_copy(
        sample_translation,
        hinglish_text="middle",
        created_at=base_time - timedelta(seconds=5),
    )
    newest = _translation_copy(
        sample_translation,
        hinglish_text="newest",
        created_at=base_time,
    )

    translation_repo.create(oldest)
    translation_repo.create(middle)
    translation_repo.create(newest)

    recent = translation_repo.get_recent(limit=3)
    assert recent[0].hinglish_text == "newest", "Newest translation should appear first in results"


def test_search_by_hinglish_text(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    translation_repo.create(
        _translation_copy(sample_translation, hinglish_text="kal office mein milte hain")
    )
    translation_repo.create(
        _translation_copy(sample_translation, hinglish_text="aaj movie dekhte hain")
    )
    translation_repo.create(
        _translation_copy(sample_translation, hinglish_text="client call schedule karo")
    )

    results, total_count = translation_repo.search(query="movie")
    assert total_count == 1, "Search should report one total match for unique Hinglish term"
    assert len(results) == 1, "Search should return one matching Hinglish translation"
    assert results[0].hinglish_text == "aaj movie dekhte hain", "Search should return correct row"


def test_search_by_english_text(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    translation_repo.create(
        _translation_copy(sample_translation, english_text="Please join the team call now")
    )
    translation_repo.create(
        _translation_copy(sample_translation, english_text="I will send the file tomorrow")
    )
    translation_repo.create(
        _translation_copy(sample_translation, english_text="Lunch is ready in the kitchen")
    )

    results, total_count = translation_repo.search(query="kitchen")
    assert total_count == 1, "Search should report one total match for unique English term"
    assert len(results) == 1, "Search should return one matching English translation"
    assert (
        results[0].english_text == "Lunch is ready in the kitchen"
    ), "Search should return the correct English match"


def test_search_pagination(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    for index in range(15):
        translation_repo.create(
            _translation_copy(sample_translation, hinglish_text=f"pagination {index}")
        )

    first_page, first_total = translation_repo.search(query="", page=1, page_size=10)
    second_page, second_total = translation_repo.search(query="", page=2, page_size=10)

    assert len(first_page) == 10, "First page should contain ten results"
    assert first_total == 15, "First page total_count should include all matching rows"
    assert len(second_page) == 5, "Second page should contain remaining five results"
    assert second_total == 15, "Second page total_count should include all matching rows"


def test_search_returns_total_count(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    for index in range(7):
        translation_repo.create(
            _translation_copy(sample_translation, hinglish_text=f"count {index}")
        )

    _, total_count = translation_repo.search(query="")
    assert total_count == 7, "Search should return full total count for empty query"


def test_delete_older_than(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    old_timestamp = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()
    for index in range(3):
        translation_repo.db.execute(
            """
            INSERT INTO translations (
                hinglish_text,
                english_text,
                source_app,
                source_window_title,
                confidence_score,
                engine_used,
                latency_ms,
                is_starred,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"old {index}",
                f"old english {index}",
                "chrome.exe",
                "Window",
                0.5,
                "google",
                100,
                0,
                old_timestamp,
            ),
        )

    for index in range(2):
        translation_repo.create(_translation_copy(sample_translation, hinglish_text=f"new {index}"))

    deleted = translation_repo.delete_older_than(30)
    assert deleted == 3, "delete_older_than should remove rows older than cutoff"
    assert translation_repo.count_all() == 2, "Only recent rows should remain after cleanup"


def test_get_distinct_source_apps(translation_repo, sample_translation) -> None:  # type: ignore[no-untyped-def]
    apps = ["chrome.exe", "chrome.exe", "notepad.exe", "code.exe"]
    for index, app in enumerate(apps):
        translation_repo.create(
            _translation_copy(sample_translation, hinglish_text=f"app {index}", source_app=app)
        )

    distinct_apps = translation_repo.get_distinct_source_apps()
    assert len(distinct_apps) == 3, "Distinct source app list should contain exactly three apps"
    assert set(distinct_apps) == {"chrome.exe", "notepad.exe", "code.exe"}, (
        "Distinct source app names should match inserted unique values"
    )


def test_get_default_primary_shortcut(settings_repo) -> None:  # type: ignore[no-untyped-def]
    value = settings_repo.get("primary_shortcut")
    assert value == "ctrl+space", "Default primary_shortcut should be ctrl+space"


def test_set_and_get(settings_repo) -> None:  # type: ignore[no-untyped-def]
    settings_repo.set("primary_shortcut", "ctrl+shift+t")
    value = settings_repo.get("primary_shortcut")
    assert value == "ctrl+shift+t", "set should persist value retrievable via get"


def test_get_all_returns_dict(settings_repo) -> None:  # type: ignore[no-untyped-def]
    values = settings_repo.get_all()
    assert isinstance(values, dict), "get_all should return a dictionary"
    assert "primary_shortcut" in values, "get_all should include primary_shortcut key"
    assert len(values) >= 19, "get_all should include all default settings"


def test_set_many(settings_repo) -> None:  # type: ignore[no-untyped-def]
    settings_repo.set_many({"theme": "light", "translation_mode": "auto"})
    assert settings_repo.get("theme") == "light", "set_many should update theme"
    assert settings_repo.get("translation_mode") == "auto", "set_many should update mode"


def test_get_nonexistent_key_returns_none(settings_repo) -> None:  # type: ignore[no-untyped-def]
    value = settings_repo.get("this_key_does_not_exist")
    assert value is None, "Unknown settings key should return None"


def test_delete_key(settings_repo) -> None:  # type: ignore[no-untyped-def]
    settings_repo.set("temporary_key", "temporary_value")
    settings_repo.delete("temporary_key")
    assert settings_repo.get("temporary_key") is None, "Deleted key should not exist"


def test_reset_to_defaults(settings_repo) -> None:  # type: ignore[no-untyped-def]
    settings_repo.set_many(
        {
            "theme": "light",
            "translation_mode": "auto",
            "primary_shortcut": "ctrl+shift+x",
        }
    )

    defaults = SettingsModel().to_dict()
    settings_repo.reset_to_defaults(defaults)

    assert settings_repo.get("theme") == defaults["theme"], "Theme should be reset to default"
    assert (
        settings_repo.get("translation_mode") == defaults["translation_mode"]
    ), "Translation mode should be reset to default"
    assert (
        settings_repo.get("primary_shortcut") == defaults["primary_shortcut"]
    ), "Primary shortcut should be reset to default"


def test_create_and_get_by_key(cache_repo) -> None:  # type: ignore[no-untyped-def]
    key = "kal milte hain"
    value = "let us meet tomorrow"
    future_timestamp = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

    cache_repo.create_or_update(key, value, expires_at=future_timestamp)
    result = cache_repo.get_by_key(key)

    assert result is not None, "Created cache key should be retrievable"
    assert result["english_value"] == value, "Retrieved cache value should match inserted value"


def test_create_updates_hit_count_on_duplicate(cache_repo) -> None:  # type: ignore[no-untyped-def]
    key = "duplicate key"
    future_timestamp = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

    cache_repo.create_or_update(key, "value one", expires_at=future_timestamp)
    cache_repo.create_or_update(key, "value two", expires_at=future_timestamp)

    result = cache_repo.get_by_key(key)
    assert result is not None, "Duplicate key should still exist after updates"
    assert result["hit_count"] == 2, "Duplicate insert should increment hit_count to 2"


def test_get_all_valid_excludes_expired(cache_repo) -> None:  # type: ignore[no-untyped-def]
    future_timestamp = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    past_timestamp = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

    cache_repo.create_or_update("valid1", "value1", expires_at=future_timestamp)
    cache_repo.create_or_update("valid2", "value2", expires_at=future_timestamp)
    cache_repo.create_or_update("expired", "value3", expires_at=past_timestamp)

    valid_rows = cache_repo.get_all_valid()
    assert len(valid_rows) == 2, "get_all_valid should exclude expired cache entries"


def test_delete_expired(cache_repo) -> None:  # type: ignore[no-untyped-def]
    future_timestamp = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    past_timestamp = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

    cache_repo.create_or_update("valid", "value", expires_at=future_timestamp)
    cache_repo.create_or_update("expired1", "value", expires_at=past_timestamp)
    cache_repo.create_or_update("expired2", "value", expires_at=past_timestamp)

    deleted_count = cache_repo.delete_expired()
    assert deleted_count == 2, "delete_expired should return the number of deleted rows"


def test_delete_all_cache_rows(cache_repo) -> None:  # type: ignore[no-untyped-def]
    future_timestamp = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    cache_repo.create_or_update("key1", "value1", expires_at=future_timestamp)
    cache_repo.create_or_update("key2", "value2", expires_at=future_timestamp)
    cache_repo.create_or_update("key3", "value3", expires_at=future_timestamp)

    cache_repo.delete_all()
    assert cache_repo.count() == 0, "delete_all should remove every cache row"


def test_create_error_log(error_repo) -> None:  # type: ignore[no-untyped-def]
    error_repo.create("TranslationError", "API timeout", stack_trace="traceback...")
    assert error_repo.count() == 1, "Error repository should contain one inserted row"


def test_get_recent_errors(error_repo) -> None:  # type: ignore[no-untyped-def]
    error_repo.create("TranslationError", "timeout one", stack_trace="traceback")
    error_repo.create("DatabaseError", "db failed", stack_trace="traceback")
    error_repo.create("CaptureError", "capture failed", stack_trace="traceback")

    recent = error_repo.get_recent(limit=2)
    assert len(recent) == 2, "get_recent should honor limit for error log rows"


def test_delete_older_than_errors(error_repo) -> None:  # type: ignore[no-untyped-def]
    old_timestamp = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()
    error_repo.db.execute(
        """
        INSERT INTO error_log (error_type, error_message, stack_trace, context, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        ("OldError", "old entry", "traceback", "{}", old_timestamp),
    )
    error_repo.create("RecentError", "recent entry", stack_trace="traceback")

    deleted_count = error_repo.delete_older_than(30)
    assert deleted_count == 1, "delete_older_than should remove only old error rows"
    assert error_repo.count() == 1, "Only recent error rows should remain after cleanup"
