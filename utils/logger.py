"""Centralized logging configuration for HinglishKey."""

from __future__ import annotations

import logging
import os
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

logger = logging.getLogger(__name__)

_app_name: str = os.environ.get("APP_NAME", "HinglishKey")
_appdata_root: str = os.environ.get("APPDATA", "")
_default_appdata: Path = Path.home() / "AppData" / "Roaming"
_resolved_appdata: Path = Path(_appdata_root) if _appdata_root else _default_appdata
LOG_DIR: Path = _resolved_appdata / _app_name / "logs"


def _resolve_log_level(log_level: str) -> int:
    """Resolve string log level to logging constant.

    Args:
        log_level: Log level name.

    Returns:
        int: Logging module level constant.
    """
    level_value: int | str = logging.getLevelName(log_level.upper())
    if isinstance(level_value, int):
        return level_value
    return logging.INFO


def setup_logging(log_level: str = "INFO", debug_mode: bool = False) -> logging.Logger:
    """Configure root logger with file rotation and console output.

    Args:
        log_level: Requested log level when debug mode is disabled.
        debug_mode: Whether debug mode is enabled.

    Returns:
        logging.Logger: Configured root logger.
    """
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    root_logger: logging.Logger = logging.getLogger()
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)

    resolved_level: int = logging.DEBUG if debug_mode else _resolve_log_level(log_level)
    root_logger.setLevel(resolved_level)

    formatter = logging.Formatter(
        fmt="%(asctime)s.%(msecs)03d [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    date_string: str = datetime.now().strftime("%Y-%m-%d")
    log_file = LOG_DIR / f"hinglishkey_{date_string}.log"

    file_handler = TimedRotatingFileHandler(
        filename=str(log_file),
        when="midnight",
        backupCount=7,
        encoding="utf-8",
    )
    file_handler.setLevel(resolved_level)
    file_handler.setFormatter(formatter)

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(resolved_level)
    stream_handler.setFormatter(formatter)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(stream_handler)

    logger.debug("Logging initialized at level %s", resolved_level)
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Return a named logger instance.

    Args:
        name: Logger name.

    Returns:
        logging.Logger: Named logger.
    """
    return logging.getLogger(name)
