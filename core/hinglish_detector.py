"""Hinglish language detection logic based on lexicon and linguistic patterns."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from core.exceptions import DetectionError
from utils.constants import HINGLISH_CONFIDENCE_THRESHOLD, LEXICON_PATH
from utils.text_utils import is_ascii_only

logger = logging.getLogger(__name__)


class HinglishDetector:
    """Detect whether a text segment is Hinglish."""

    def __init__(self) -> None:
        """Initialize detector resources and compile matching patterns."""
        self._lexicon: set[str] = self._load_lexicon(LEXICON_PATH)
        self._token_cleanup_pattern: re.Pattern[str] = re.compile(r"[^a-z0-9']+")
        self._english_stopwords: set[str] = {
            "a",
            "an",
            "and",
            "are",
            "as",
            "at",
            "be",
            "been",
            "being",
            "by",
            "can",
            "could",
            "for",
            "from",
            "has",
            "have",
            "i",
            "in",
            "is",
            "it",
            "may",
            "might",
            "of",
            "on",
            "or",
            "please",
            "should",
            "the",
            "this",
            "to",
            "was",
            "were",
            "will",
            "with",
            "would",
            "you",
            "your",
        }
        self._patterns: tuple[re.Pattern[str], ...] = (
            re.compile(r"\b(hai|hain|ho|tha|thi|hoga|hogi|honge)\b"),
            re.compile(r"\b(karo|karna|karenge|karunga|karega|karegi|karte|karta|karti|kiya)\b"),
            re.compile(r"\b(dunga|dungi|doge|denge|deta|deti|dega|degi)\b"),
            re.compile(
                r"\b(mujhe|tumhe|aapko|usse|inhe|unhe|mera|tera|meri|apna|apni|apne)\b"
            ),
            re.compile(
                r"\b(kal|aaj|yaar|bhai|nahi|nai|matlab|toh|bas|sirf|bilkul|theek|pakka|accha|achha)\b"
            ),
            re.compile(r"\b(kya|kyun|kaise|kab|kahaan|kaun|kitna|kitni|kitne)\b"),
        )
        logger.info("Loaded Hinglish lexicon with %d entries.", len(self._lexicon))

    def detect(self, text: str) -> tuple[bool, float]:
        """Detect whether text is Hinglish.

        Args:
            text: Raw input text.

        Returns:
            tuple[bool, float]: ``(is_hinglish, confidence)``.

        Raises:
            DetectionError: If detection fails unexpectedly.
        """
        try:
            if not text or not text.strip():
                return False, 0.0

            if not is_ascii_only(text):
                return False, 0.0

            lowered_text: str = text.lower()
            tokens: list[str] = []
            for raw_token in lowered_text.split():
                token: str = self._token_cleanup_pattern.sub("", raw_token).strip()
                if token:
                    tokens.append(token)

            if not tokens:
                return False, 0.0

            scorable_tokens: list[str] = [
                token
                for token in tokens
                if token not in self._english_stopwords and not token.isdigit()
            ]
            if not scorable_tokens:
                return False, 0.0

            matching_count: int = sum(
                1 for token in scorable_tokens if token in self._lexicon
            )
            vocab_score: float = min(1.0, matching_count / len(scorable_tokens))

            pattern_score: float = 0.0
            for pattern in self._patterns:
                if pattern.search(lowered_text):
                    pattern_score += 0.25
            pattern_score = min(1.0, pattern_score)

            confidence: float = (vocab_score * 0.6) + (pattern_score * 0.4)
            if pattern_score == 0.0:
                confidence *= 0.5
            threshold: float = 0.2 if len(tokens) < 2 else HINGLISH_CONFIDENCE_THRESHOLD

            return confidence > threshold, confidence
        except Exception as exc:
            raise DetectionError("Failed during Hinglish detection.", str(exc)) from exc

    def is_mixed_content(self, text: str) -> bool:
        """Check whether text mixes Hinglish and English tokens.

        Args:
            text: Input text.

        Returns:
            bool: True if both lexicon and non lexicon words are present.
        """
        if not text or not text.strip():
            return False

        tokens: list[str] = []
        for raw_token in text.lower().split():
            token: str = self._token_cleanup_pattern.sub("", raw_token).strip()
            if token:
                tokens.append(token)

        if not tokens:
            return False

        has_hinglish_word: bool = any(token in self._lexicon for token in tokens)
        has_english_word: bool = any(
            token not in self._lexicon and token.isalpha() for token in tokens
        )
        return has_hinglish_word and has_english_word

    @staticmethod
    def _load_lexicon(file_path: Path) -> set[str]:
        """Load lexicon JSON and return normalized token set.

        Args:
            file_path: Lexicon JSON path.

        Returns:
            set[str]: Lexicon token set for O(1) lookup.

        Raises:
            DetectionError: If lexicon cannot be loaded.
        """
        try:
            with file_path.open("r", encoding="utf-8-sig") as handle:
                payload: object = json.load(handle)

            raw_words: list[str]
            if isinstance(payload, dict) and isinstance(payload.get("words"), list):
                raw_words = [str(item) for item in payload["words"]]
            elif isinstance(payload, list):
                raw_words = [str(item) for item in payload]
            else:
                raw_words = []

            lexicon: set[str] = set()
            for item in raw_words:
                cleaned_item: str = item.strip().lower()
                if not cleaned_item:
                    continue
                lexicon.add(cleaned_item)

                for part in cleaned_item.split():
                    token: str = re.sub(r"[^a-z0-9']+", "", part).strip()
                    if token:
                        lexicon.add(token)

            return lexicon
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            raise DetectionError("Failed to load Hinglish lexicon.", str(exc)) from exc
