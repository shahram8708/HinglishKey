# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('assets', 'assets'), ('data', 'data'), ('ui/styles', 'ui/styles'), ('config', 'config'), ('.env', '.')],
    hiddenimports=['PyQt6.QtSvg', 'PyQt6.QtPrintSupport', 'PyQt6.QtXml', 'deep_translator', 'deep_translator.google', 'deep_translator.microsoft', 'keyboard', 'pyperclip', 'pyautogui', 'pywin32', 'pywintypes', 'win32gui', 'win32process', 'win32con', 'pywinauto', 'comtypes', 'language_tool_python'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'numpy', 'pandas'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='HinglishKey',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='HinglishKey',
)
