"""Tests for translation services and TranslationWorker.

Verifies API abstraction, error handling, timeout behavior, cache integration, and
worker thread signal emission.
"""

from __future__ import annotations

import time
from unittest.mock import patch

import pytest
from PyQt6.QtTest import QSignalSpy

from core.exceptions import ConfigurationError, TranslationError
from core.translator import ActiveTranslator, TranslatorFactory
from core.worker import TranslationWorker
from models.settings_model import SettingsModel
from services.bing_translate_service import BingTranslationService
from services.google_translate_service import GoogleTranslationService


def test_google_service_translate_success(mock_google_translator) -> None:  # type: ignore[no-untyped-def]
    service = GoogleTranslationService()
    result = service.translate("kal milte hain")

    assert (
        result == "Let's meet at the office tomorrow"
    ), "Google service should return mocked translated text"
    assert mock_google_translator.called is True, "GoogleTranslator.translate should be called"


def test_google_service_returns_cleaned_output(mock_google_translator) -> None:  # type: ignore[no-untyped-def]
    mock_google_translator.return_value = '  "Let\'s meet tomorrow."  '
    service = GoogleTranslationService()

    result = service.translate("kal")

    assert result == "Let's meet tomorrow.", "Translation output should be cleaned and unquoted"


def test_google_service_raises_translation_error_on_empty_response(
    mock_google_translator,
) -> None:  # type: ignore[no-untyped-def]
    mock_google_translator.return_value = None
    service = GoogleTranslationService()

    with pytest.raises(TranslationError) as exc_info:
        service.translate("kal")

    assert "empty response" in str(exc_info.value).lower(), "Error should mention empty response"


def test_google_service_raises_translation_error_on_network_failure() -> None:
    with patch(
        "deep_translator.GoogleTranslator.translate",
        side_effect=Exception("Connection refused"),
    ):
        service = GoogleTranslationService()
        with pytest.raises(TranslationError) as exc_info:
            service.translate("kal milte hain")

    assert "network error" in str(exc_info.value).lower(), "Network failures should be wrapped"


def test_google_service_raises_on_timeout() -> None:
    def slow_translate(_text: str) -> str:
        time.sleep(0.25)
        return "late result"

    with patch("deep_translator.GoogleTranslator.translate", side_effect=slow_translate):
        with patch("services.google_translate_service.TRANSLATION_TIMEOUT_SECONDS", 0.1):
            service = GoogleTranslationService()
            with pytest.raises(TranslationError) as exc_info:
                service.translate("kal milte hain")

    assert "timed out" in str(exc_info.value).lower(), "Timeout errors should include timed out"


def test_bing_service_raises_config_error_without_api_key() -> None:
    with pytest.raises(ConfigurationError):
        BingTranslationService("")

    with pytest.raises(ConfigurationError):
        BingTranslationService(None)  # type: ignore[arg-type]


def test_bing_service_translate_success() -> None:
    with patch(
        "deep_translator.MicrosoftTranslator.translate",
        return_value="Let's meet tomorrow",
    ):
        service = BingTranslationService("fake-api-key-12345")
        result = service.translate("kal milte hain")

    assert result == "Let's meet tomorrow", "Bing service should return mocked translated value"


def test_translator_factory_returns_google_by_default() -> None:
    settings = SettingsModel()
    settings.translation_engine = "google"

    translator = TranslatorFactory.create("google", settings)

    assert isinstance(translator, GoogleTranslationService), "Factory should return Google service"


def test_translator_factory_returns_bing_when_key_set() -> None:
    settings = SettingsModel()
    settings.translation_engine = "bing"
    settings.bing_api_key = "key-123"

    with patch("services.bing_translate_service.BingTranslationService.__init__", return_value=None):
        translator = TranslatorFactory.create("bing", settings)

    assert isinstance(translator, BingTranslationService), "Factory should return Bing service"


def test_translator_factory_falls_back_to_google_when_bing_no_key() -> None:
    settings = SettingsModel()
    settings.translation_engine = "bing"
    settings.bing_api_key = ""

    translator = TranslatorFactory.create("bing", settings)

    assert isinstance(translator, GoogleTranslationService), "Factory should fallback to Google"


def test_translation_worker_emits_result_ready(
    qtbot, mock_google_translator
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_google_translator
    service = GoogleTranslationService()
    worker = TranslationWorker("kal milte hain", service)

    with qtbot.waitSignal(worker.result_ready, timeout=3000) as blocker:
        worker.start()

    worker.wait(2000)
    assert blocker.args[0].strip(), "Worker should emit a non empty translated string"
    assert blocker.args[1] >= 0.0, "Worker latency should be a non negative number"


def test_translation_worker_emits_error_on_failure(qtbot) -> None:  # type: ignore[no-untyped-def]
    service = GoogleTranslationService()
    with patch.object(service, "translate", side_effect=TranslationError("API failure")):
        worker = TranslationWorker("kal milte hain", service)
        with qtbot.waitSignal(worker.error_occurred, timeout=3000) as blocker:
            worker.start()
        worker.wait(2000)

    assert blocker.args[0] == "TranslationError", "Error signal should include TranslationError"
    assert "API failure" in blocker.args[1], "Error signal should include the failure message"


def test_translation_worker_cancel_before_start(
    qtbot, mock_google_translator
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_google_translator
    service = GoogleTranslationService()
    worker = TranslationWorker("kal milte hain", service)
    worker.cancel()

    result_spy = QSignalSpy(worker.result_ready)
    worker.start()
    qtbot.wait(200)
    worker.wait(1000)

    assert len(result_spy) == 0, "Cancelled worker should not emit result_ready"


def test_active_translator_switch_engine() -> None:
    settings_with_key = SettingsModel()
    settings_with_key.translation_engine = "bing"
    settings_with_key.bing_api_key = "key-abc"

    active_translator = ActiveTranslator()
    active_translator.switch_engine("google", settings_with_key)

    with patch("services.bing_translate_service.BingTranslationService.__init__", return_value=None):
        active_translator.switch_engine("bing", settings_with_key)

    assert (
        active_translator.current_engine_name() == "bing"
    ), "Active translator should report bing after engine switch"
