"""Tests for optional grammar correction service."""

from __future__ import annotations

from unittest.mock import patch

from services.grammar_service import GrammarCorrectionService


def test_grammar_service_returns_original_text_when_language_tool_missing() -> None:
    with patch(
        "services.grammar_service.language_tool_python.LanguageTool",
        side_effect=ModuleNotFoundError("No java install detected"),
    ):
        service = GrammarCorrectionService()
        result = service.correct("this are a test")

    assert result == "this are a test"
    assert service.is_available() is False