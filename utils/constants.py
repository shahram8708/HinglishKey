"""Application wide constants for HinglishKey."""

from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)


def _safe_int_from_env(name: str, default: int) -> int:
    """Read an integer value from environment with fallback.

    Args:
        name: Environment variable name.
        default: Default integer value.

    Returns:
        int: Parsed integer value.
    """
    raw_value: str = os.environ.get(name, "").strip()
    if not raw_value:
        return default
    try:
        return int(raw_value)
    except ValueError:
        logger.warning(
            "Invalid integer for environment variable %s=%s. Using default %s.",
            name,
            raw_value,
            default,
        )
        return default


APP_NAME: str = os.environ.get("APP_NAME", "HinglishKey")
APP_VERSION: str = os.environ.get("APP_VERSION", "1.0.0")
APP_AUTHOR: str = "HinglishKey Team"

_raw_appdata: str = os.environ.get("APPDATA", "").strip()
_fallback_appdata: Path = Path.home() / "AppData" / "Roaming"
_appdata_root: Path = Path(_raw_appdata) if _raw_appdata else _fallback_appdata

APP_DATA_DIR: Path = _appdata_root / APP_NAME

_db_path_raw: str = os.environ.get("DB_PATH", "").strip()
if _db_path_raw:
    _expanded_db_path: str = os.path.expanduser(os.path.expandvars(_db_path_raw))
    DB_PATH: Path = Path(_expanded_db_path)
    if not DB_PATH.is_absolute():
        DB_PATH = (APP_DATA_DIR / DB_PATH).resolve()
else:
    DB_PATH = APP_DATA_DIR / "hinglishkey.db"

LOG_DIR: Path = APP_DATA_DIR / "logs"
CRASH_REPORT_PATH: Path = APP_DATA_DIR / "crash_report.txt"
CONFIG_PATH: Path = APP_DATA_DIR / "settings.ini"

_project_root: Path = Path(__file__).resolve().parents[1]
ASSETS_DIR: Path = _project_root / "assets"
DATA_DIR: Path = _project_root / "data"
LEXICON_PATH: Path = DATA_DIR / "hinglish_lexicon.json"
APP_OVERRIDES_PATH: Path = DATA_DIR / "app_overrides.json"
MIGRATIONS_DIR: Path = _project_root / "database" / "migrations"

for _directory in (
    APP_DATA_DIR,
    LOG_DIR,
    ASSETS_DIR,
    ASSETS_DIR / "icons",
    DATA_DIR,
    MIGRATIONS_DIR,
):
    _directory.mkdir(parents=True, exist_ok=True)

DEFAULT_HOTKEY: str = "ctrl+space"
DEFAULT_SHOW_WINDOW_HOTKEY: str = "ctrl+shift+h"
DEFAULT_PASTE_DELAY_MS: int = 100
MAX_CACHE_SIZE: int = _safe_int_from_env("CACHE_MAX_SIZE", 500)
CACHE_TTL_SECONDS: int = _safe_int_from_env("CACHE_TTL_DAYS", 7) * 24 * 60 * 60
TRANSLATION_TIMEOUT_SECONDS: int = _safe_int_from_env("GOOGLE_TRANSLATE_TIMEOUT", 8)
HINGLISH_CONFIDENCE_THRESHOLD: float = 0.35
MAX_HISTORY_PAGE_SIZE: int = 50
ERROR_LOG_RETENTION_DAYS: int = 30
CONNECTIVITY_CHECK_URL: str = "https://translate.googleapis.com"
CONNECTIVITY_CHECK_URLS: tuple[str, ...] = (
    CONNECTIVITY_CHECK_URL,
    "https://www.google.com/generate_204",
    "https://www.gstatic.com/generate_204",
)
CONNECTIVITY_FAILURE_THRESHOLD: int = 2
CONNECTIVITY_PROBE_TIMEOUT_SECONDS: int = 3
CONNECTIVITY_CHECK_INTERVAL_MS: int = 30000
REGISTRY_RUN_KEY: str = r"Software\Microsoft\Windows\CurrentVersion\Run"
REGISTRY_APP_NAME: str = APP_NAME
TRAY_ICON_ACTIVE: str = str(ASSETS_DIR / "icons" / "tray_active.png")
TRAY_ICON_DISABLED: str = str(ASSETS_DIR / "icons" / "tray_disabled.png")
TRAY_ICON_ERROR: str = str(ASSETS_DIR / "icons" / "tray_error.png")
TRANSLATION_MODES: tuple[str, str, str] = ("manual", "auto", "paused")
CAPTURE_MODES: tuple[str, str, str, str] = (
    "sentence",
    "paragraph",
    "word_count",
    "full_field",
)
TRANSLATION_ENGINES: tuple[str, str] = ("google", "bing")
