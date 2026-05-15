# HinglishKey

A production grade Windows desktop app that translates Hinglish to English in real time
from any text field using a global shortcut.

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![PyQt6](https://img.shields.io/badge/UI-PyQt6-41CD52)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6)
![License](https://img.shields.io/badge/License-MIT-green)

## Screenshot

Screenshots are available in the docs/screenshots/ folder.

![HinglishKey Dashboard](docs/screenshots/dashboard.png)

## Features

* Global keyboard shortcut translation with default Ctrl+Space across Windows apps
* Hinglish detection engine with 2,000 plus lexicon words and confidence scoring
* Google Translate integration with no API key required
* Microsoft Bing Translator support with optional API key
* Optional grammar correction via LanguageTool
* Translation history with full text search, filters, and pagination
* Phrase book for starred translations and custom phrase pairs
* System tray operation designed for always on background use
* Collapsible sidebar with dark and light themes
* Configurable capture modes: Sentence, Paragraph, Word Count, Full Field
* Password field detection to prevent sensitive text processing
* Clipboard backup and restore for safe replacement flow
* LRU translation cache with 7 day TTL for repeated phrases
* Windows autostart support through Registry integration
* Per application paste delay configuration
* Full settings panel with 6 configuration tabs
* 3 step onboarding for first time users
* Detailed error reporting with stack trace storage
* Custom keyboard shortcut with conflict detection
* Local SQLite storage with no cloud sync and no external data sharing

## Installation

### Prerequisites

* Python 3.11 or newer
* Windows 10 or Windows 11
* pip

### Clone the repository

```bash
git clone https://github.com/HinglishKey/HinglishKey.git
cd HinglishKey
```

### Create and activate virtual environment

```bat
python -m venv venv
venv\Scripts\activate.bat
```

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Run the application

```bash
python main.py
```

## Building a Distributable

Requirements:

```bash
pip install pyinstaller
```

Run build script:

```bat
build.bat
```

Build output location:

`dist/HinglishKey/`

Packaged executable:

`dist/HinglishKey/HinglishKey.exe`

## Configuration

HinglishKey reads runtime defaults from `.env`.

| Variable | Default | Description |
| --- | --- | --- |
| `BING_API_KEY` | empty | API key for Microsoft Translator |
| `DEBUG_MODE` | `False` | Enables debug mode logging when true |
| `APP_VERSION` | `1.0.0` | Application version shown in UI and logs |
| `APP_NAME` | `HinglishKey` | Application name for paths and branding |
| `DB_PATH` | `%APPDATA%\HinglishKey\hinglishkey.db` | SQLite database path |
| `LOG_LEVEL` | `INFO` | Root log level when debug mode is disabled |
| `GOOGLE_TRANSLATE_TIMEOUT` | `3` | Translation request timeout in seconds |
| `CACHE_MAX_SIZE` | `500` | In memory cache max entries |
| `CACHE_TTL_DAYS` | `7` | Cache retention in days |

Settings are persisted in SQLite under `%APPDATA%\HinglishKey\` and loaded on startup.

## Usage

1. Launch HinglishKey and keep it running in the system tray.
2. Type Hinglish in any Windows application.
3. Press Ctrl+Space.
4. HinglishKey replaces the selected text with English.
5. Right click the tray icon for dashboard, history, settings, and quit actions.

## Translation Engines

Google Translate:

Works immediately with no extra setup and no API key requirement.

Microsoft Bing Translator:

Requires an Azure Cognitive Services key. Set it in Settings > Translation or in `.env`
with `BING_API_KEY`.

## Architecture

HinglishKey follows a five layer architecture.

1. Foundation layer: database, models, configuration, constants, and utilities
2. Core engine layer: detector, translator wrapper, capture, replacer, cache, worker
3. Services layer: translation adapters, clipboard, grammar, startup integration
4. Controller layer: translation pipeline orchestration and persistence workflows
5. UI layer: PyQt6 tray UI, main window, reusable components, views, and dialogs

Signal and slot threading model:

UI widgets run on the main thread. Translation API requests run in `QThread` workers.
Global keyboard hooks run in daemon threads and bridge to Qt safely through
`QMetaObject.invokeMethod` with queued connections.

## Testing

Run all tests:

```bash
pytest tests/ -v
```

Run one test file:

```bash
pytest tests/test_hinglish_detector.py -v
```

Run with coverage:

```bash
pytest tests/ --cov=. --cov-report=html
```

## Project Structure

```text
HinglishKey/
├── main.py                          # Application entry point
├── build.bat                        # PyInstaller build script for Windows
├── README.md                        # Project documentation
├── requirements.txt                 # Python dependencies
├── app/
│   ├── __init__.py
│   └── application.py               # Runtime composition and signal wiring
├── config/
│   └── default_settings.ini         # Default application settings
├── controllers/
│   ├── __init__.py
│   ├── history_controller.py        # Translation history workflows
│   ├── phrasebook_controller.py     # Phrase book workflows
│   ├── settings_controller.py       # Settings validation and persistence
│   └── translation_controller.py    # End to end translation orchestration
├── core/
│   ├── __init__.py
│   ├── exceptions.py                # Custom app exception hierarchy
│   ├── hinglish_detector.py         # Hinglish detection engine
│   ├── hotkey_manager.py            # Global shortcut management
│   ├── text_capture.py              # Text capture strategies
│   ├── text_replacer.py             # Text replacement logic
│   ├── translation_cache.py         # In memory LRU cache and persistence
│   ├── translator.py                # Translator factory and active translator
│   └── worker.py                    # Background translation worker thread
├── data/
│   ├── app_overrides.json           # Per application paste delay overrides
│   └── hinglish_lexicon.json        # Hinglish lexicon dataset
├── database/
│   ├── __init__.py
│   ├── db_manager.py                # Database setup, migrations, backup
│   ├── migrations/
│   │   ├── 001_initial.sql          # Base schema
│   │   └── 002_add_phrase_book.sql  # Phrase book schema extension
│   └── repositories/
│       ├── __init__.py
│       ├── cache_repo.py            # Cache table repository
│       ├── error_repo.py            # Error log repository
│       ├── settings_repo.py         # Settings table repository
│       └── translation_repo.py      # Translation table repository
├── models/
│   ├── __init__.py
│   ├── phrase.py                    # Phrase dataclass
│   ├── settings_model.py            # Settings singleton dataclass
│   └── translation.py               # Translation dataclass
├── services/
│   ├── __init__.py
│   ├── bing_translate_service.py    # Microsoft translator adapter
│   ├── clipboard_service.py         # Clipboard read write helpers
│   ├── google_translate_service.py  # Google translator adapter
│   ├── grammar_service.py           # LanguageTool integration
│   └── startup_service.py           # Windows startup integration
├── tests/
│   ├── __init__.py
│   ├── conftest.py                  # Shared test fixtures
│   ├── test_cache.py                # Cache behavior tests
│   ├── test_hinglish_detector.py    # Detector behavior tests
│   ├── test_repositories.py         # Repository integration tests
│   ├── test_settings_controller.py  # Settings controller tests
│   ├── test_text_utils.py           # Utility function tests
│   └── test_translator.py           # Translator and worker tests
├── ui/
│   ├── __init__.py
│   ├── main_window.py               # Main desktop window container
│   ├── tray_icon.py                 # System tray controls and notifications
│   ├── components/
│   │   ├── __init__.py
│   │   ├── mode_toggle.py           # Mode switch widget
│   │   ├── sidebar.py               # Navigation sidebar
│   │   ├── stat_card.py             # Dashboard stat widget
│   │   ├── status_bar.py            # Main window status bar
│   │   └── translation_row.py       # Translation list item widget
│   ├── dialogs/
│   │   ├── __init__.py
│   │   ├── confirm_dialog.py        # Confirmation dialog
│   │   ├── error_dialog.py          # Error detail dialog
│   │   ├── onboarding_dialog.py     # First run onboarding flow
│   │   └── shortcut_dialog.py       # Shortcut capture dialog
│   ├── styles/
│   │   ├── __init__.py
│   │   ├── dark.qss                 # Dark theme stylesheet
│   │   ├── light.qss                # Light theme stylesheet
│   │   └── theme_manager.py         # Theme loader and applier
│   └── views/
│       ├── __init__.py
│       ├── about_view.py            # About screen
│       ├── dashboard_view.py        # Dashboard screen
│       ├── history_view.py          # History screen
│       ├── phrasebook_view.py       # Phrasebook screen
│       └── settings_view.py         # Settings screen
└── utils/
    ├── __init__.py
    ├── config.py                    # Config file helpers
    ├── constants.py                 # Shared app constants
    ├── logger.py                    # Logging setup
    ├── platform_utils.py            # Windows platform integration helpers
    └── text_utils.py                # Text utility helpers
```

## Contributing

1. Fork the repository.
2. Create a feature branch.
3. Add or update tests for your changes.
4. Run the full test suite and ensure all tests pass.
5. Submit a pull request with a clear change summary.

## License

MIT License

Copyright 2025 HinglishKey
