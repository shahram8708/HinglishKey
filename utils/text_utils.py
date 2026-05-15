"""Text helper functions for normalization, formatting, and truncation."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


def normalize_for_cache(text: str) -> str:
    """Normalize text for stable cache key lookup.

    Args:
        text: Input text.

    Returns:
        str: Lowercased and whitespace normalized text.
    """
    return " ".join(text.strip().lower().split())


def truncate_text(text: str, max_length: int = 50, suffix: str = "...") -> str:
    """Truncate text to max length without splitting words.

    Args:
        text: Input text.
        max_length: Maximum output character length.
        suffix: Suffix appended when truncation occurs.

    Returns:
        str: Truncated text.
    """
    if max_length <= 0:
        return ""
    if len(text) <= max_length:
        return text
    if len(suffix) >= max_length:
        return suffix[:max_length]

    allowed_length: int = max_length - len(suffix)
    words: list[str] = text.split()

    selected_words: list[str] = []
    current_length: int = 0
    for word in words:
        projected_length: int = current_length + len(word)
        if selected_words:
            projected_length += 1
        if projected_length > allowed_length:
            break
        selected_words.append(word)
        current_length = projected_length

    if not selected_words:
        return suffix[:max_length]

    return f"{' '.join(selected_words)}{suffix}"


def count_words(text: str) -> int:
    """Count whitespace separated word tokens.

    Args:
        text: Input text.

    Returns:
        int: Number of tokens.
    """
    return len(text.split())


def is_ascii_only(text: str) -> bool:
    """Check whether all characters are ASCII.

    Args:
        text: Input text.

    Returns:
        bool: True when every character ordinal is within ASCII range.
    """
    return all(ord(character) <= 127 for character in text)


def clean_translation_output(text: str) -> str:
    """Clean translation output by trimming quotes and blank lines.

    Args:
        text: Raw translated text.

    Returns:
        str: Cleaned text.
    """
    cleaned_text: str = text.strip()
    quote_chars: set[str] = {'"', "'", "“", "”", "‘", "’"}

    while (
        len(cleaned_text) >= 2
        and cleaned_text[0] in quote_chars
        and cleaned_text[-1] in quote_chars
    ):
        cleaned_text = cleaned_text[1:-1].strip()

    lines: list[str] = [line.strip() for line in cleaned_text.splitlines() if line.strip()]
    return "\n".join(lines)


def format_time_ago(dt: datetime) -> str:
    """Format datetime as human readable relative time from current UTC time.

    Args:
        dt: Reference datetime.

    Returns:
        str: Relative time description.
    """
    reference_time: datetime = datetime.now(timezone.utc)
    aware_dt: datetime = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    delta_seconds: int = int((reference_time - aware_dt.astimezone(timezone.utc)).total_seconds())

    if delta_seconds < 60:
        return "just now"

    minutes: int = delta_seconds // 60
    if minutes < 60:
        unit: str = "minute" if minutes == 1 else "minutes"
        return f"{minutes} {unit} ago"

    hours: int = delta_seconds // 3600
    if hours < 24:
        unit = "hour" if hours == 1 else "hours"
        return f"{hours} {unit} ago"

    days: int = delta_seconds // 86400
    if days < 7:
        unit = "day" if days == 1 else "days"
        return f"{days} {unit} ago"

    weeks: int = days // 7
    unit = "week" if weeks == 1 else "weeks"
    return f"{weeks} {unit} ago"


def safe_truncate(text: str, max_bytes: int = 4096) -> str:
    """Truncate text so UTF 8 encoded size does not exceed max bytes.

    Args:
        text: Input text.
        max_bytes: Maximum UTF 8 byte size.

    Returns:
        str: Truncated UTF 8 safe string.
    """
    if max_bytes <= 0:
        return ""

    encoded: bytes = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return text

    truncated: bytes = encoded[:max_bytes]
    while truncated:
        try:
            return truncated.decode("utf-8")
        except UnicodeDecodeError:
            truncated = truncated[:-1]

    return ""
