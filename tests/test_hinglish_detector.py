"""Tests for the HinglishDetector.

Verifies Hinglish detection accuracy across pure Hinglish, pure English, mixed content,
edge cases, and confidence scoring behavior.
"""

from __future__ import annotations

from core.hinglish_detector import HinglishDetector


def test_pure_hinglish_common_phrase() -> None:
    detector = HinglishDetector()
    is_hinglish, confidence = detector.detect("kal milte hain office mein")
    assert is_hinglish is True, "Common Hinglish phrase should be detected as Hinglish"
    assert confidence > 0.6, "Confidence for pure Hinglish should exceed 0.6"


def test_pure_hinglish_verb_forms() -> None:
    detector = HinglishDetector()
    is_hinglish, confidence = detector.detect("aaj kaam nahi karunga deadline hai")
    assert is_hinglish is True, "Hinglish verb forms should be detected as Hinglish"
    assert confidence > 0.5, "Confidence should exceed 0.5 for this Hinglish phrase"


def test_pure_english_should_not_detect() -> None:
    detector = HinglishDetector()
    is_hinglish, confidence = detector.detect("I will meet you at the office tomorrow")
    assert is_hinglish is False, "Pure English should not be detected as Hinglish"
    assert confidence < 0.35, "Confidence should remain below Hinglish threshold"


def test_pure_english_formal() -> None:
    detector = HinglishDetector()
    is_hinglish, confidence = detector.detect(
        "Please find the attached report for your review and approval"
    )
    assert is_hinglish is False, "Formal English text should not be Hinglish"
    assert confidence < 0.2, "Formal English confidence should remain low"


def test_mixed_content_with_hinglish_words() -> None:
    detector = HinglishDetector()
    is_hinglish, _ = detector.detect("Please kal office aao meeting hai")
    assert is_hinglish is True, (
        "Mixed content containing Hinglish words should be classified as Hinglish"
    )


def test_mixed_content_minimal_hinglish() -> None:
    detector = HinglishDetector()
    is_hinglish, _ = detector.detect("I will send the report by kal")
    assert is_hinglish is True, (
        "Even minimal Hinglish presence in a short sentence should trigger translation"
    )


def test_devanagari_script_not_hinglish() -> None:
    detector = HinglishDetector()
    is_hinglish, confidence = detector.detect("कल मिलते हैं")
    assert is_hinglish is False, "Devanagari script is not Hinglish romanized text"
    assert confidence == 0.0, "Confidence should be zero for non ASCII Devanagari text"


def test_empty_string() -> None:
    detector = HinglishDetector()
    is_hinglish, confidence = detector.detect("")
    assert is_hinglish is False, "Empty string should not be detected as Hinglish"
    assert confidence == 0.0, "Confidence for empty string should be 0.0"


def test_whitespace_only() -> None:
    detector = HinglishDetector()
    is_hinglish, _ = detector.detect("   ")
    assert is_hinglish is False, "Whitespace only input should not be Hinglish"


def test_single_hinglish_word() -> None:
    detector = HinglishDetector()
    is_hinglish, _ = detector.detect("hai")
    assert is_hinglish is True, "Single strong Hindi word should cross threshold"


def test_single_english_word() -> None:
    detector = HinglishDetector()
    is_hinglish, _ = detector.detect("hello")
    assert is_hinglish is False, "Single English word should not be Hinglish"


def test_confidence_score_range() -> None:
    detector = HinglishDetector()
    samples = [
        "kal milte hain office mein",
        "aaj kaam bahut zyada hai",
        "meeting postpone kar do",
        "kya tum ready ho",
        "2 din mein deliver kar dunga",
        "I will send the report tomorrow",
        "Please review this proposal",
        "We can schedule the meeting next week",
        "The dashboard has been updated",
        "Your request has been processed successfully",
    ]

    for sample in samples:
        _, confidence = detector.detect(sample)
        assert 0.0 <= confidence <= 1.0, "Confidence must always be in [0.0, 1.0] range"


def test_verb_pattern_detection() -> None:
    detector = HinglishDetector()
    is_hinglish, _ = detector.detect("karna padega yaar")
    assert is_hinglish is True, "Verb pattern scoring should detect this as Hinglish"


def test_question_words() -> None:
    detector = HinglishDetector()
    is_hinglish, confidence = detector.detect("kya tum aaj aoge office mein")
    assert is_hinglish is True, "Question words in Hinglish should be detected"
    assert confidence > 0.55, "Confidence should exceed 0.55 for this sentence"


def test_professional_hinglish() -> None:
    detector = HinglishDetector()
    is_hinglish, _ = detector.detect("meeting postpone kar do deadline extend karo")
    assert is_hinglish is True, "Professional Hinglish sentence should be detected"


def test_long_hinglish_paragraph() -> None:
    detector = HinglishDetector()
    paragraph = (
        "kal subah team ke saath meeting hai aur client ko update dena hai phir office mein "
        "presentation revise karenge aur shaam tak final report bhej denge agar koi issue "
        "aaya toh turant call karke discuss kar lenge"
    )
    is_hinglish, confidence = detector.detect(paragraph)
    assert is_hinglish is True, "Long Hinglish paragraph should be detected"
    assert confidence > 0.5, "Long Hinglish paragraph confidence should exceed 0.5"


def test_numbers_and_hinglish() -> None:
    detector = HinglishDetector()
    is_hinglish, _ = detector.detect("2 din mein deliver kar dunga")
    assert is_hinglish is True, "Numbers should not break Hinglish detection"


def test_punctuation_does_not_break_detection() -> None:
    detector = HinglishDetector()
    is_hinglish, _ = detector.detect("kal milte hain, theek hai?")
    assert is_hinglish is True, "Punctuation should not break token normalization"


def test_mixed_case_input() -> None:
    detector = HinglishDetector()
    is_hinglish, _ = detector.detect("Kal Milte Hain OFFICE Mein")
    assert is_hinglish is True, "Detection must be case insensitive"


def test_detector_loads_lexicon_on_init() -> None:
    detector = HinglishDetector()
    assert len(detector._lexicon) >= 2000, "Lexicon must contain at least 2,000 words"
    assert isinstance(detector._lexicon, set), "Lexicon must be a Python set for O(1) lookup"
