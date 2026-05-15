"""Tests for text utility functions.

Verifies normalization, truncation, time formatting, ASCII detection, and output
cleaning behavior.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from utils.text_utils import (
    clean_translation_output,
    count_words,
    format_time_ago,
    is_ascii_only,
    normalize_for_cache,
    safe_truncate,
    truncate_text,
)


def test_normalize_for_cache_lowercase() -> None:
    result = normalize_for_cache("KAL MILTE HAIN")
    assert result == "kal milte hain", "normalize_for_cache should lowercase input"


def test_normalize_for_cache_strips_whitespace() -> None:
    result = normalize_for_cache("  kal milte hain  ")
    assert result == "kal milte hain", "normalize_for_cache should strip outer whitespace"


def test_normalize_for_cache_collapses_internal_spaces() -> None:
    result = normalize_for_cache("kal   milte    hain")
    assert result == "kal milte hain", "normalize_for_cache should collapse internal spaces"


def test_normalize_for_cache_empty_string() -> None:
    result = normalize_for_cache("")
    assert result == "", "normalize_for_cache should keep empty string unchanged"


def test_truncate_text_no_truncation_needed() -> None:
    result = truncate_text("hello", max_length=50)
    assert result == "hello", "truncate_text should not modify short strings"


def test_truncate_text_truncates_at_word_boundary() -> None:
    result = truncate_text("one two three four five", max_length=12)
    assert result.endswith("..."), "Truncated text should end with ellipsis"
    assert result == "one two...", "truncate_text should truncate without splitting words"


def test_truncate_text_exact_length() -> None:
    text = "exact-length"
    result = truncate_text(text, max_length=len(text))
    assert result == text, "Text exactly at max_length should not be truncated"


def test_truncate_text_custom_suffix() -> None:
    result = truncate_text("one two three four", max_length=12, suffix=" [more]")
    assert result.endswith(" [more]"), "truncate_text should use provided suffix"


def test_is_ascii_only_pure_ascii() -> None:
    result = is_ascii_only("hello world 123")
    assert result is True, "ASCII letters and digits should return True"


def test_is_ascii_only_hindi_devanagari() -> None:
    result = is_ascii_only("कल मिलते हैं")
    assert result is False, "Devanagari text should return False for ASCII check"


def test_is_ascii_only_mixed() -> None:
    result = is_ascii_only("hello दुनिया")
    assert result is False, "Mixed ASCII and non ASCII text should return False"


def test_is_ascii_only_empty_string() -> None:
    result = is_ascii_only("")
    assert result is True, "Empty string should be ASCII safe"


def test_clean_translation_output_strips_whitespace() -> None:
    result = clean_translation_output("  hello world  ")
    assert result == "hello world", "clean_translation_output should trim outer whitespace"


def test_clean_translation_output_removes_surrounding_quotes() -> None:
    result = clean_translation_output('"Let\'s meet tomorrow"')
    assert result == "Let's meet tomorrow", "clean_translation_output should remove quotes"


def test_clean_translation_output_removes_blank_lines() -> None:
    source = "\n\nhello world\n\nthis is line two\n\n"
    result = clean_translation_output(source)
    assert result == "hello world\nthis is line two", "Blank lines should be removed"


def test_count_words_basic() -> None:
    result = count_words("one two three")
    assert result == 3, "count_words should count three words"


def test_count_words_empty() -> None:
    result = count_words("")
    assert result == 0, "count_words should return zero for empty input"


def test_count_words_extra_spaces() -> None:
    result = count_words("  one   two  ")
    assert result == 2, "count_words should ignore extra spacing"


def test_format_time_ago_just_now() -> None:
    result = format_time_ago(datetime.utcnow() - timedelta(seconds=30))
    assert result == "just now", "Sub-minute delta should format as just now"


def test_format_time_ago_minutes() -> None:
    result = format_time_ago(datetime.utcnow() - timedelta(minutes=5))
    assert "minute" in result, "Five minute delta should include minute unit"


def test_format_time_ago_hours() -> None:
    result = format_time_ago(datetime.utcnow() - timedelta(hours=3))
    assert "hour" in result, "Three hour delta should include hour unit"


def test_format_time_ago_days() -> None:
    result = format_time_ago(datetime.utcnow() - timedelta(days=2))
    assert "day" in result, "Two day delta should include day unit"


def test_safe_truncate_within_limit() -> None:
    text = "short text"
    result = safe_truncate(text, max_bytes=100)
    assert result == text, "safe_truncate should keep text within byte budget unchanged"


def test_safe_truncate_at_byte_boundary() -> None:
    text = "hello दुनिया नमस्ते"
    result = safe_truncate(text, max_bytes=12)
    encoded = result.encode("utf-8")
    assert len(encoded) <= 12, "safe_truncate output must fit within max_bytes"
    assert isinstance(result, str), "safe_truncate should return a valid decoded string"
