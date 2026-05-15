"""Application entry point for HinglishKey."""
from dotenv import load_dotenv

load_dotenv()

import logging
import os
import sys
import traceback
import warnings
from pathlib import Path
from types import TracebackType

from PyQt6.QtWidgets import QApplication, QMessageBox

from utils.constants import APP_NAME, CRASH_REPORT_PATH
from utils.logger import setup_logging

logger = logging.getLogger(__name__)
use_reloader: bool = False

warnings.filterwarnings(
    "ignore",
    message="Revert to STA COM threading mode",
    category=UserWarning,
)


def _ensure_crash_report_path() -> Path:
    """Ensure the crash report parent directory exists.

    Returns:
        Path: The crash report file path.
    """
    crash_path: Path = CRASH_REPORT_PATH
    crash_path.parent.mkdir(parents=True, exist_ok=True)
    return crash_path


def _write_crash_report(traceback_text: str) -> None:
    """Write traceback details to the crash report file.

    Args:
        traceback_text: Full traceback text to persist.
    """
    crash_path: Path = _ensure_crash_report_path()
    try:
        with crash_path.open("a", encoding="utf-8") as crash_file:
            crash_file.write(traceback_text)
            crash_file.write("\n\n")
    except OSError:
        logger.exception("Failed to write crash report at %s", crash_path)


def _global_exception_handler(
    exc_type: type[BaseException],
    exc_value: BaseException,
    exc_traceback: TracebackType | None,
) -> None:
    """Handle uncaught exceptions globally and exit safely.

    Args:
        exc_type: Exception class.
        exc_value: Exception instance.
        exc_traceback: Exception traceback object.
    """
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return

    formatted_traceback: str = "".join(
        traceback.format_exception(exc_type, exc_value, exc_traceback)
    )
    _write_crash_report(formatted_traceback)
    logger.critical(
        "Unhandled exception in HinglishKey.",
        exc_info=(exc_type, exc_value, exc_traceback),
    )

    app_instance: QApplication | None = QApplication.instance()
    if app_instance is not None:
        QMessageBox.critical(
            None,
            f"{APP_NAME} Error",
            "A fatal error occurred. Please check crash_report.txt for details.",
        )
        app_instance.quit()

    sys.exit(1)


def main() -> int:
    """Initialize and run the Qt event loop.

    Returns:
        int: Qt application exit code.
    """
    debug_mode: bool = os.environ.get("DEBUG_MODE", "False").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    log_level: str = os.environ.get("LOG_LEVEL", "INFO").strip().upper() or "INFO"

    setup_logging(log_level=log_level, debug_mode=debug_mode)
    sys.excepthook = _global_exception_handler

    qt_app = QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(False)

    try:
        # `HinglishKeyApp` is created in Step 2 and imported lazily here by design.
        from app.application import HinglishKeyApp
    except ImportError as exc:
        import_traceback: str = "".join(
            traceback.format_exception(type(exc), exc, exc.__traceback__)
        )
        _write_crash_report(import_traceback)
        logger.exception("Failed to import HinglishKeyApp.")
        raise

    try:
        _application = HinglishKeyApp(qt_app)
        _ = _application
    except Exception as exc:
        init_traceback: str = "".join(
            traceback.format_exception(type(exc), exc, exc.__traceback__)
        )
        _write_crash_report(init_traceback)
        logger.exception("Failed to initialize HinglishKeyApp.")
        raise

    return qt_app.exec()


if __name__ == "__main__":
    sys.exit(main())
