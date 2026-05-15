"""Windows platform specific utility helpers."""

from __future__ import annotations

import logging
import os
import sys
import winreg
from pathlib import Path

import pywintypes
import win32api
import win32con
import win32gui
import win32process

logger = logging.getLogger(__name__)


def get_active_window_process_name() -> str:
    """Get lowercase executable name for the active foreground window process.

    Returns:
        str: Process executable name, or empty string on failure.
    """
    try:
        hwnd: int = win32gui.GetForegroundWindow()
        if hwnd == 0:
            return ""

        _, process_id = win32process.GetWindowThreadProcessId(hwnd)
        access_mask: int = win32con.PROCESS_QUERY_INFORMATION | win32con.PROCESS_VM_READ
        process_handle = win32api.OpenProcess(access_mask, False, process_id)
        try:
            executable_path: str = win32process.GetModuleFileNameEx(process_handle, 0)
        finally:
            win32api.CloseHandle(process_handle)

        return Path(executable_path).name.lower()
    except (pywintypes.error, OSError, ValueError) as exc:
        logger.exception("Failed to get active window process name.")
        return ""


def get_active_window_title() -> str:
    """Get title text for the current foreground window.

    Returns:
        str: Active window title, or empty string on failure.
    """
    try:
        hwnd: int = win32gui.GetForegroundWindow()
        if hwnd == 0:
            return ""
        return win32gui.GetWindowText(hwnd).strip()
    except (pywintypes.error, OSError, ValueError) as exc:
        logger.exception("Failed to get active window title.")
        return ""


def add_to_startup(app_name: str, executable_path: str) -> bool:
    """Register application to run at user login.

    Args:
        app_name: Registry value name.
        executable_path: Full path to executable.

    Returns:
        bool: True when registration succeeds.
    """
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        ) as run_key:
            normalized_path: str = str(Path(executable_path))
            winreg.SetValueEx(run_key, app_name, 0, winreg.REG_SZ, normalized_path)
        return True
    except OSError as exc:
        logger.exception("Failed to add %s to startup.", app_name)
        return False


def remove_from_startup(app_name: str) -> bool:
    """Remove application startup registration.

    Args:
        app_name: Registry value name.

    Returns:
        bool: True if removed, False if not found or operation fails.
    """
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        ) as run_key:
            winreg.DeleteValue(run_key, app_name)
        return True
    except FileNotFoundError:
        return False
    except OSError as exc:
        logger.exception("Failed to remove %s from startup.", app_name)
        return False


def is_in_startup(app_name: str) -> bool:
    """Check whether application is registered in startup entries.

    Args:
        app_name: Registry value name.

    Returns:
        bool: True if startup registration exists.
    """
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_READ,
        ) as run_key:
            winreg.QueryValueEx(run_key, app_name)
        return True
    except FileNotFoundError:
        return False
    except OSError as exc:
        logger.exception("Failed to check startup status for %s.", app_name)
        return False


def get_appdata_path() -> Path:
    """Return APPDATA directory path.

    Returns:
        Path: APPDATA path object.
    """
    try:
        return Path(os.environ.get("APPDATA", ""))
    except (OSError, ValueError) as exc:
        logger.exception("Failed to resolve APPDATA path.")
        return Path("")


def is_windows_10_or_later() -> bool:
    """Check whether the current OS is Windows 10 or newer.

    Returns:
        bool: True if current Windows major version is 10 or newer.
    """
    try:
        version_info = sys.getwindowsversion()
        return version_info.major >= 10
    except AttributeError as exc:
        logger.exception("Windows version check is unavailable on this platform.")
        return False
