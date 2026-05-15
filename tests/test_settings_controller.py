"""Tests for SettingsController.

Verifies settings read and write, validation, signal emission, and reset behavior.
"""

from __future__ import annotations

from controllers.settings_controller import SettingsController
from core.hotkey_manager import HotkeyManager
from models.settings_model import SettingsModel
from services.startup_service import StartupService


def _make_controller(settings_repo, settings_model):  # type: ignore[no-untyped-def]
    """Create a SettingsController wired to in-memory repositories.

    Args:
        settings_repo: In-memory settings repository fixture.
        settings_model: Fresh settings singleton fixture.

    Returns:
        SettingsController: Configured controller for tests.
    """
    hotkey_manager = HotkeyManager(
        settings_model.primary_shortcut,
        settings_model.secondary_shortcut,
    )
    controller = SettingsController(
        settings_repo.db,
        settings_model,
        hotkey_manager,
        StartupService,
    )
    return controller


def test_load_all_settings_returns_settings_model(
    settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)
    model = controller.load_all_settings()

    assert isinstance(model, SettingsModel), "load_all_settings should return SettingsModel"
    assert model.primary_shortcut == "ctrl+space", "Default shortcut should load from DB"


def test_save_single_persists_to_db(
    settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    controller.save_single("translation_mode", "auto")
    persisted = settings_repo.get("translation_mode")

    assert persisted == "auto", "save_single should persist value in database"


def test_save_dict_persists_multiple_settings(
    settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    payload = {
        "theme": "light",
        "translation_mode": "auto",
        "primary_shortcut": "ctrl+shift+t",
    }
    controller.save(payload)

    assert settings_repo.get("theme") == "light", "Theme should be persisted by save"
    assert settings_repo.get("translation_mode") == "auto", "Mode should be persisted by save"
    assert (
        settings_repo.get("primary_shortcut") == "ctrl+shift+t"
    ), "Shortcut should be persisted by save"


def test_save_emits_settings_saved_signal(
    qtbot, settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    with qtbot.waitSignal(controller.settings_saved, timeout=1000) as blocker:
        controller.save({"theme": "light"})

    assert blocker.args is not None, "settings_saved signal should be emitted"


def test_engine_changed_signal_emitted_on_engine_change(
    qtbot, settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    with qtbot.waitSignal(controller.engine_changed, timeout=1000) as blocker:
        controller.save({"translation_engine": "bing", "bing_api_key": "abc-key"})

    assert blocker.args[0] == "bing", "engine_changed signal should emit the new engine"


def test_mode_changed_signal_emitted(
    qtbot, settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    with qtbot.waitSignal(controller.mode_changed, timeout=1000) as blocker:
        controller.save({"translation_mode": "auto"})

    assert blocker.args[0] == "auto", "mode_changed signal should emit the new mode"


def test_validate_shortcut_emits_valid_signal(
    qtbot, settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    with qtbot.waitSignal(controller.shortcut_validation_result, timeout=1000) as blocker:
        controller.validate_shortcut("ctrl+shift+h")

    assert blocker.args[0] is True, "Valid shortcut should emit is_valid=True"
    assert isinstance(blocker.args[1], str), "Validation signal should include message text"


def test_validate_shortcut_emits_invalid_for_system_shortcut(
    qtbot, settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    with qtbot.waitSignal(controller.shortcut_validation_result, timeout=1000) as blocker:
        controller.validate_shortcut("ctrl+c")

    assert blocker.args[0] is False, "Reserved system shortcut should be invalid"


def test_reset_to_defaults_restores_primary_shortcut(
    settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    controller.save_single("primary_shortcut", "ctrl+shift+x")
    controller.reset_to_defaults()

    assert (
        settings_repo.get("primary_shortcut") == "ctrl+space"
    ), "reset_to_defaults should restore the default shortcut"


def test_reset_emits_settings_reset_signal(
    qtbot, settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    with qtbot.waitSignal(controller.settings_reset, timeout=1000) as blocker:
        controller.reset_to_defaults()

    assert blocker.signal_triggered, "settings_reset signal should be emitted on reset"


def test_get_current_returns_dict(
    settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    result = controller.get_current()

    assert isinstance(result, dict), "get_current should return a dictionary"
    assert "primary_shortcut" in result, "get_current should include primary_shortcut"


def test_settings_model_singleton_updated_after_save(
    settings_repo, settings_model, mock_keyboard
) -> None:  # type: ignore[no-untyped-def]
    _ = mock_keyboard
    controller = _make_controller(settings_repo, settings_model)

    controller.save({"translation_mode": "paused"})

    assert (
        SettingsModel.get_instance().translation_mode == "paused"
    ), "SettingsModel singleton should reflect persisted controller changes"
