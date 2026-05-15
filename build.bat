@echo off
setlocal

echo Building HinglishKey v1.0.0...

echo Checking Python installation...
python --version
IF ERRORLEVEL 1 (
    echo ERROR: Python is not available in PATH.
    EXIT /B 1
)

echo Checking PyInstaller installation...
python -m PyInstaller --version
IF ERRORLEVEL 1 (
    echo ERROR: PyInstaller is not installed.
    EXIT /B 1
)

echo Running PyInstaller build...
python -m PyInstaller ^
  --name "HinglishKey" ^
  --windowed ^
  --onedir ^
  --add-data "assets;assets" ^
  --add-data "data;data" ^
  --add-data "ui/styles;ui/styles" ^
  --add-data "config;config" ^
  --add-data ".env;." ^
  --hidden-import "PyQt6.QtSvg" ^
  --hidden-import "PyQt6.QtPrintSupport" ^
  --hidden-import "PyQt6.QtXml" ^
  --hidden-import "deep_translator" ^
  --hidden-import "deep_translator.google" ^
  --hidden-import "deep_translator.microsoft" ^
  --hidden-import "keyboard" ^
  --hidden-import "pyperclip" ^
  --hidden-import "pyautogui" ^
  --hidden-import "pywin32" ^
  --hidden-import "pywintypes" ^
  --hidden-import "win32gui" ^
  --hidden-import "win32process" ^
  --hidden-import "win32con" ^
  --hidden-import "pywinauto" ^
  --hidden-import "comtypes" ^
  --hidden-import "language_tool_python" ^
  --exclude-module "tkinter" ^
  --exclude-module "matplotlib" ^
  --exclude-module "numpy" ^
  --exclude-module "pandas" ^
  --noconfirm ^
  main.py

IF ERRORLEVEL 1 (
    echo ERROR: PyInstaller build failed.
    EXIT /B 1
)

echo Build completed successfully.
echo Output is available at dist/HinglishKey/
EXIT /B 0
