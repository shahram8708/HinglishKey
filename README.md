# 🔤 HinglishKey

**Type in Hinglish. Get English. Instantly, anywhere on Windows.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![PyQt6](https://img.shields.io/badge/UI-PyQt6-41CD52?logo=qt&logoColor=white)](https://pypi.org/project/PyQt6/)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![License](https://img.shields.io/badge/License-Not%20Specified-lightgrey)](./LICENSE)
[![Version](https://img.shields.io/badge/Version-1.0.0-orange)](./utils/constants.py)
[![Tests](https://img.shields.io/badge/Tests-pytest-green?logo=pytest)](./tests/)
[![SQLite](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

---

## 📋 Table of Contents

1. [About the Project](#about-the-project)
2. [Key Features](#key-features)
3. [Tech Stack](#tech-stack)
4. [Project Structure](#project-structure)
5. [Getting Started](#getting-started)
   - [Prerequisites](#prerequisites)
   - [Installation](#installation)
   - [Environment Variables](#environment-variables)
   - [Running the Project](#running-the-project)
6. [Usage](#usage)
7. [Configuration](#configuration)
8. [Testing](#testing)
9. [Building for Distribution](#building-for-distribution)
10. [Deployment](#deployment)
11. [Contributing](#contributing)
12. [Roadmap](#roadmap)
13. [License](#license)
14. [Acknowledgements](#acknowledgements)
15. [Contact / Author](#contact--author)

---

## 🧩 About the Project

If you have ever typed "kal meeting hai kya?" in a chat and then had to manually rephrase it to "Is there a meeting tomorrow?" — HinglishKey was built for you.

Hinglish (Hindi written using the Roman alphabet) is how hundreds of millions of people naturally type on computers and phones. But professional or formal contexts often demand clean English. HinglishKey bridges that gap silently, sitting in your system tray and converting your Hinglish text to English in whatever app you are typing in — just press a hotkey.

It is not a browser extension or an app you switch to. It hooks at the OS level, detects Hinglish in the currently focused text field, translates it using Google or Bing, and pastes the result back — all within a second or two, without you leaving your workflow.

The project is built for Windows power users, developers, students, and anyone who thinks in Hinglish but writes professionally in English.

---

## ✨ Key Features

- **Global hotkey translation** — press `Ctrl+Space` (or any custom combo you configure) in any Windows application to trigger a Hinglish to English translation of the text in the active input field.
- **Smart Hinglish detection** — a confidence scoring system combines a 3,000+ word Hinglish lexicon with six compiled regex pattern groups to decide whether text is actually Hinglish before wasting an API call.
- **Dual translation engines** — switch between Google Translate (free, no key needed) and Microsoft Bing Translator (requires API key) at runtime without restarting.
- **Auto mode** — configure trigger characters (`.`, `!`, `?`, `Enter`) so translations fire automatically when you finish a sentence, without pressing any shortcut.
- **LRU translation cache** — an in-memory OrderedDict cache with TTL support avoids repeated API calls for the same phrases and persists to SQLite across sessions.
- **Phrasebook** — save frequently used Hinglish/English pairs for instant reuse across sessions.
- **Full translation history** — every translation is logged to a local SQLite database with timestamps, confidence scores, latency, engine used, and the source application.
- **Optional grammar correction** — a LanguageTool integration polishes the translated English output before pasting.
- **Dark and light themes** — complete QSS stylesheets for both themes, switchable from the settings panel at runtime.
- **App-specific paste delays** — a JSON override file tunes clipboard-paste timing for each application (Discord, Slack, Teams, VS Code, Word, etc.) to avoid race conditions.
- **Password field protection** — automatically skips translation when focus is on a password input so credentials are never captured or sent.
- **Windows startup integration** — registers to the Windows Registry Run key so HinglishKey launches silently at login.
- **Connectivity monitoring** — probes Google and Bing endpoints on a 30-second timer and notifies you via tray balloon if internet is lost or restored.
- **Onboarding dialog** — a first-run walkthrough guides new users through hotkey configuration and a live translation preview.
- **Crash reporting** — any unhandled exception is written to `crash_report.txt` before the app exits gracefully.

---

## 🛠 Tech Stack

### Frontend / UI
| Tool | Purpose |
|---|---|
| PyQt6 | Desktop GUI framework, system tray, QSS theming |
| QSS (dark.qss / light.qss) | Full custom stylesheets for dark and light themes |

### Backend / Core Logic
| Tool | Purpose |
|---|---|
| Python 3.10+ | Application language |
| keyboard | Global hotkey registration via OS-level hooks |
| pyautogui | Simulating keyboard input (Ctrl+V, End key presses) |
| pyperclip | Clipboard read/write operations |
| pywin32 (win32gui, win32process, win32con) | Windows API access for window inspection |
| pywinauto | Detecting password fields in focused UI controls |
| deep-translator | Adapter for Google Translate and Microsoft Bing APIs |
| language-tool-python | Optional grammar correction on translated output |
| python-dotenv | Loading environment variables from `.env` files |

### Database
| Tool | Purpose |
|---|---|
| SQLite (via stdlib sqlite3) | Local embedded database |

### Testing
| Tool | Purpose |
|---|---|
| pytest | Test runner |
| pytest-qt | Qt widget testing support |

### Build / DevOps
| Tool | Purpose |
|---|---|
| PyInstaller | Packages the app into a standalone Windows `.exe` |
| build.bat | Windows batch build script wrapping PyInstaller |

---

## 📁 Project Structure

```
HinglishKey-main/
├── main.py                        # Entry point: Qt app setup, global exception handler
├── build.bat                      # PyInstaller build script for Windows
├── HinglishKey.spec               # PyInstaller spec file
├── requirements.txt               # Python dependencies
├── .gitignore                     # Git ignore rules
│
├── app/
│   ├── __init__.py
│   └── application.py             # HinglishKeyApp: wires all components at startup
│
├── config/
│   └── default_settings.ini       # Packaged default settings (copied to APPDATA on first run)
│
├── controllers/
│   ├── history_controller.py      # Read, filter, star/unstar, delete translation history
│   ├── phrasebook_controller.py   # CRUD for saved phrase pairs
│   ├── settings_controller.py     # Load/save settings, emit engine/mode/theme change signals
│   └── translation_controller.py  # Orchestrates capture → detect → translate → replace → persist
│
├── core/
│   ├── exceptions.py              # Custom exception hierarchy (TranslationError, CaptureError, etc.)
│   ├── hinglish_detector.py       # Lexicon + regex confidence scoring for Hinglish detection
│   ├── hotkey_manager.py          # Global hotkey registration and Qt signal bridging
│   ├── text_capture.py            # Reads text from active input field via clipboard
│   ├── text_replacer.py           # Pastes translated text back into active field
│   ├── translation_cache.py       # LRU in-memory cache with TTL + SQLite persistence
│   ├── translator.py              # BaseTranslationService, TranslatorFactory, ActiveTranslator
│   └── worker.py                  # QThread worker for async translation execution
│
├── data/
│   ├── app_overrides.json         # Per-app paste delay overrides (discord, slack, teams, etc.)
│   └── hinglish_lexicon.json      # ~3000+ Hinglish words used for detection scoring
│
├── database/
│   ├── db_manager.py              # Singleton SQLite manager: migrations, WAL mode, backups
│   ├── migrations/
│   │   ├── 001_initial.sql        # Creates translations, cache, settings, error_log tables
│   │   └── 002_add_phrase_book.sql # Adds phrase_book table
│   └── repositories/
│       ├── cache_repo.py          # CRUD for translation_cache table
│       ├── error_repo.py          # CRUD for error_log table
│       ├── settings_repo.py       # CRUD for settings table
│       └── translation_repo.py    # CRUD for translations table (history)
│
├── models/
│   ├── phrase.py                  # Phrase dataclass (phrasebook entries)
│   ├── settings_model.py          # Singleton dataclass holding all runtime settings
│   └── translation.py             # Translation dataclass (history entries)
│
├── services/
│   ├── bing_translate_service.py  # Microsoft Translator adapter with retry + timeout
│   ├── clipboard_service.py       # Safe clipboard read/write with backup/restore
│   ├── google_translate_service.py # Google Translate adapter with retry + timeout
│   ├── grammar_service.py         # LanguageTool grammar correction wrapper
│   └── startup_service.py         # Windows Registry startup registration
│
├── tests/
│   ├── conftest.py                # Shared fixtures: in-memory DB, Qt app, mock settings
│   ├── test_cache.py              # TranslationCache unit tests
│   ├── test_grammar_service.py    # GrammarCorrectionService tests
│   ├── test_hinglish_detector.py  # HinglishDetector unit tests
│   ├── test_repositories.py       # Repository layer tests against in-memory SQLite
│   ├── test_settings_controller.py # SettingsController tests
│   ├── test_text_utils.py         # Text utility function tests
│   └── test_translator.py         # Translator and engine tests
│
├── ui/
│   ├── main_window.py             # Main window with sidebar navigation
│   ├── tray_icon.py               # System tray icon, balloon messages, tray menu
│   ├── components/
│   │   ├── mode_toggle.py         # Manual / Auto / Paused mode toggle widget
│   │   ├── sidebar.py             # Left sidebar navigation component
│   │   ├── stat_card.py           # Stats display card (translations, cache hits, etc.)
│   │   ├── status_bar.py          # Status bar at the bottom of the main window
│   │   └── translation_row.py     # Single row in the history/dashboard list
│   ├── dialogs/
│   │   ├── confirm_dialog.py      # Reusable confirmation dialog
│   │   ├── error_dialog.py        # Error display dialog
│   │   ├── onboarding_dialog.py   # First-run welcome and setup walkthrough
│   │   └── shortcut_dialog.py     # Interactive hotkey recorder dialog
│   ├── styles/
│   │   ├── dark.qss               # Full dark theme stylesheet
│   │   ├── light.qss              # Full light theme stylesheet
│   │   └── theme_manager.py       # Loads and applies QSS globally on QApplication
│   └── views/
│       ├── about_view.py          # About panel with version and credits
│       ├── dashboard_view.py      # Home screen: stats, mode toggle, recent translations
│       ├── history_view.py        # Paginated translation history with search and filters
│       ├── phrasebook_view.py     # Saved phrases manager
│       └── settings_view.py       # Full settings panel (hotkeys, engine, theme, etc.)
│
└── utils/
    ├── config.py                  # INI config manager (reads/writes settings.ini)
    ├── constants.py               # App-wide constants and path configuration
    ├── logger.py                  # Logging setup with file rotation
    ├── platform_utils.py          # Windows API helpers (active window, process name, registry)
    └── text_utils.py              # Text cleaning, normalization, and cache key helpers
```

---

## 🚀 Getting Started

### Prerequisites

You need the following tools installed before you begin:

| Tool | Version | Install |
|---|---|---|
| Python | 3.10 or higher | [python.org](https://www.python.org/downloads/) |
| pip | Bundled with Python | Included |
| Git | Any recent version | [git-scm.com](https://git-scm.com/) |
| Windows | Windows 10 or 11 | Required (pywin32, registry, tray icon) |

> HinglishKey uses `pywin32`, `pywinauto`, and Windows Registry APIs. It is a **Windows-only** application.

---

### Installation

**Step 1: Clone the repository**

```bash
git clone https://github.com/shahram8708/HinglishKey.git
cd HinglishKey
```

**Step 2: Create and activate a virtual environment**

```bash
python -m venv .venv
.venv\Scripts\activate
```

**Step 3: Install dependencies**

```bash
pip install -r requirements.txt
```

**Step 4: Create your `.env` file**

```bash
copy .env.example .env
```

If no `.env.example` is provided, create a `.env` file in the project root manually (see the [Environment Variables](#environment-variables) section below for available options).

**Step 5: Run the application**

```bash
python main.py
```

The app launches silently to the system tray. Look for the HinglishKey icon near your clock.

---

### Environment Variables

All variables are optional. HinglishKey works out of the box with no `.env` file at all. These variables let you override runtime defaults.

| Variable | Description | Example |
|---|---|---|
| `APP_NAME` | Display name used in window titles and tray messages | `HinglishKey` |
| `APP_VERSION` | Application version string | `1.0.0` |
| `DB_PATH` | Custom path for the SQLite database file | `C:\MyData\hinglishkey.db` |
| `CACHE_MAX_SIZE` | Maximum number of in-memory cache entries | `500` |
| `CACHE_TTL_DAYS` | Cache entry time-to-live in days | `7` |
| `GOOGLE_TRANSLATE_TIMEOUT` | Network timeout in seconds for translation calls | `8` |
| `DEBUG_MODE` | Enable verbose debug logging (`1`, `true`, or `yes`) | `false` |
| `LOG_LEVEL` | Python logging level | `INFO` |

When running as a packaged `.exe` (via PyInstaller), place the `.env` file next to the executable.

---

### Running the Project

**Development mode**

```bash
python main.py
```

**Debug mode with verbose logging**

```bash
set DEBUG_MODE=true
set LOG_LEVEL=DEBUG
python main.py
```

**With a custom database path**

```bash
set DB_PATH=C:\Users\YourName\Desktop\hinglishkey.db
python main.py
```

Once running, you will see HinglishKey in the Windows system tray. The main window is hidden by default. Open it with `Ctrl+Shift+H` (or the shortcut you configure), or right-click the tray icon and select "Open HinglishKey".

---

## 📖 Usage

### Basic translation workflow

1. Open any application on Windows where you can type (Notepad, WhatsApp, Chrome, Teams, VS Code, Word — anything).
2. Type some Hinglish text. For example:

   ```
   kal office mein meeting hai kya?
   ```

3. Press your translation hotkey (`Ctrl+Space` by default).
4. HinglishKey captures the text, detects it as Hinglish, translates it, and pastes the result back:

   ```
   Is there a meeting at the office tomorrow?
   ```

The tray icon flashes during processing and shows a success or error balloon when done.

### Auto mode

Enable Auto Mode from the dashboard or tray menu. Once active, HinglishKey listens for trigger characters (`.`, `!`, `?`, `Enter` by default). Every time you type one of these characters, translation fires automatically without pressing any hotkey.

### Phrasebook

Navigate to the Phrasebook tab in the main window. Add frequently used Hinglish phrases paired with their preferred English translations. These saved pairs are stored in the local database and available immediately on the next launch.

### Starred history

In the History view, you can star any past translation to keep it pinned. The full paginated log shows the source app, window title, confidence score, translation engine, and latency for every entry.

### Switching translation engine

Go to Settings and select between Google and Bing under the Translation Engine section. Switching is instant — the app does not restart. If you select Bing, paste your Microsoft Translator API key in the field provided.

---

## ⚙️ Configuration

### Settings panel

All settings are accessible from the Settings view inside the main window. Changes take effect immediately and are persisted to both the local SQLite database and `settings.ini`.

| Setting | Default | Description |
|---|---|---|
| `primary_shortcut` | `ctrl+space` | Global hotkey to trigger translation |
| `secondary_shortcut` | (empty) | Optional second hotkey |
| `show_window_shortcut` | `ctrl+shift+h` | Hotkey to bring up the main window |
| `translation_mode` | `manual` | One of `manual`, `auto`, or `paused` |
| `translation_engine` | `google` | One of `google` or `bing` |
| `bing_api_key` | (empty) | Required only when using Bing engine |
| `start_with_windows` | `1` (enabled) | Add/remove from Windows Registry startup |
| `show_window_on_startup` | `0` | Show main window immediately on launch |
| `theme` | `dark` | One of `dark` or `light` |
| `capture_mode` | `sentence` | One of `sentence`, `paragraph`, `word_count`, `full_field` |
| `word_count_limit` | `30` | Max words to capture in `word_count` mode |
| `paste_delay_ms` | `100` | Default delay between clipboard write and Ctrl+V |
| `ignore_password_fields` | `1` | Skip translation on password input controls |
| `grammar_correction` | `0` | Enable LanguageTool grammar post-processing |
| `auto_mode_triggers` | `.,!,?,enter` | Comma-separated trigger characters for Auto mode |
| `store_history` | `1` | Whether to persist translations to the database |
| `history_retention_days` | `30` | Auto-delete history older than N days |
| `log_level` | `INFO` | Logging verbosity level |

### App-specific paste delays

`data/app_overrides.json` contains per-process paste delays in milliseconds. The defaults cover the most common apps:

```json
{
  "discord.exe": 150,
  "slack.exe": 120,
  "teams.exe": 130,
  "chrome.exe": 80,
  "code.exe": 80,
  "winword.exe": 150,
  "default": 100
}
```

Edit this file to add any application that misses translations due to timing issues.

### Config file location

At runtime, HinglishKey writes to `%APPDATA%\HinglishKey\settings.ini`. On first launch it copies `config/default_settings.ini` there. You can edit this file directly while the app is not running, or use the settings panel.

### Database location

The SQLite database lives at `%APPDATA%\HinglishKey\hinglishkey.db` by default. Override it with the `DB_PATH` environment variable. The database uses WAL journal mode for safe concurrent access and auto-creates a timestamped backup on each clean shutdown.

---

## 🧪 Testing

HinglishKey has a test suite covering the detection engine, repositories, cache, settings, translator, and text utilities.

**Run all tests**

```bash
pytest
```

**Run with verbose output**

```bash
pytest -v
```

**Run a specific test file**

```bash
pytest tests/test_hinglish_detector.py -v
```

**Run a specific test by name**

```bash
pytest tests/test_cache.py::test_cache_hit -v
```

### What is covered

| Test file | Coverage area |
|---|---|
| `test_hinglish_detector.py` | Lexicon loading, confidence scoring, mixed content detection |
| `test_cache.py` | LRU eviction, TTL expiry, DB load/persist round-trip |
| `test_repositories.py` | Translation, cache, settings, and error repositories against in-memory SQLite |
| `test_settings_controller.py` | Settings load, save, defaults, and engine switching |
| `test_translator.py` | Engine factory, fallback from Bing to Google, translation calls |
| `test_text_utils.py` | Text cleaning, normalization, and cache key generation |
| `test_grammar_service.py` | Grammar service initialization and correction path |

The test fixtures in `conftest.py` use a shared in-memory SQLite database (via a connection proxy that prevents premature closure) and a headless `QApplication` instance for Qt-dependent tests.

---

## 📦 Building for Distribution

HinglishKey ships a `build.bat` script that packages everything into a standalone Windows executable using PyInstaller.

**Step 1: Install PyInstaller**

```bash
pip install pyinstaller
```

**Step 2: Run the build**

```bat
build.bat
```

This runs PyInstaller with the `--onedir` flag (recommended for Qt apps), bundles the `assets/`, `data/`, `ui/styles/`, `config/`, and `.env` directories, and excludes unnecessary modules (tkinter, matplotlib, numpy, pandas) to keep the output lean.

**Output location**

```
dist/HinglishKey/
    HinglishKey.exe      ← launch this
    assets/
    data/
    ui/
    config/
    (all required DLLs and PyQt6 binaries)
```

You can also use the included `HinglishKey.spec` file directly:

```bash
python -m PyInstaller HinglishKey.spec
```

The `.spec` file includes `hiddenimports` for all the tricky PyQt6 submodules and `deep_translator` internals that PyInstaller does not detect automatically.

---

## 🚢 Deployment

HinglishKey is a local desktop application. There is no server, no cloud component, and no external infrastructure required beyond the translation API calls.

**To deploy to an end user machine:**

1. Run `build.bat` on a Windows machine with Python installed.
2. Distribute the entire `dist/HinglishKey/` folder (zip it up).
3. The end user unzips and runs `HinglishKey.exe` — no Python installation required.
4. On first launch, HinglishKey creates its data directory at `%APPDATA%\HinglishKey\` and walks the user through onboarding.

**Windows startup registration**

If "Start with Windows" is enabled in settings, HinglishKey writes a Registry key at:

```
HKCU\Software\Microsoft\Windows\CurrentVersion\Run\HinglishKey
```

This is done automatically via `StartupService`. No installer or elevated permissions needed.

**No Docker or CI/CD configuration is present in this repository.** If you want to run the test suite in CI, a basic GitHub Actions workflow would look like:

```yaml
jobs:
  test:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install -r requirements.txt
      - run: pytest
```

---

## 🤝 Contributing

Contributions are very welcome. Here is how to get involved:

**Step 1: Fork the repository**

Click "Fork" on GitHub to create your own copy.

**Step 2: Create a feature branch**

```bash
git checkout -b feature/your-feature-name
```

**Step 3: Make your changes**

Follow the existing code style:
- Type annotations on all function arguments and return values
- Docstrings on all classes and public methods
- Use `logging.getLogger(__name__)` in every module
- Keep Qt signals and slots clearly separated from business logic
- Run `pytest` before committing to make sure nothing is broken

**Step 4: Commit with a clear message**

```bash
git commit -m "Add support for XYZ"
```

**Step 5: Open a pull request**

Push your branch and open a PR against `main`. Describe what you changed and why.

**Reporting bugs**

Open an issue with:
- A short description of the problem
- Steps to reproduce
- The contents of `%APPDATA%\HinglishKey\crash_report.txt` if the app crashed
- Your Windows version and Python version

**Requesting features**

Open an issue with "Feature Request:" in the title and describe the use case. The more concrete and specific the better.

---

## 🗺 Roadmap

Based on the current codebase, here is what is done and what looks like natural next steps:

**Done**
- Global hotkey translation in any Windows app
- Manual and Auto translation modes with configurable triggers
- Paused mode with one-click resume from tray
- Google Translate and Bing Translate engine support
- LRU cache with TTL and SQLite persistence
- Full translation history with search and filters
- Phrasebook for saved phrase pairs
- Dark and light themes with runtime switching
- App-specific paste delay overrides
- Password field detection and skip
- Optional LanguageTool grammar correction
- Windows startup Registry integration
- Onboarding dialog for new users
- Crash reporting to file
- Connectivity monitoring

**Possible next steps**
- macOS and Linux support (currently blocked by pywin32 and registry dependencies)
- More translation engines (DeepL, LibreTranslate)
- Bulk translation from the phrasebook view
- Export history as CSV
- Spell-check suggestion before translation fires (ask user to confirm)
- Browser extension companion for web-based inputs
- Installer (NSIS or Inno Setup) for cleaner distribution

---

## 📄 License

No LICENSE file was found in this repository. The license terms are not specified. If you intend to use or distribute this code, contact the author directly for clarification.

---

## 🙏 Acknowledgements

- [deep-translator](https://github.com/nidhaloff/deep-translator) — the clean Python wrapper over Google Translate and Microsoft Translator that powers all API calls in this project
- [keyboard](https://github.com/boppreh/keyboard) — global hotkey hooks without needing admin rights
- [pywinauto](https://github.com/pywinauto/pywinauto) — Windows UI Automation that makes password field detection possible
- [language-tool-python](https://github.com/jxmorris12/language-tool-python) — the LanguageTool bridge that powers optional grammar correction
- [PyQt6](https://riverbankcomputing.com/software/pyqt/) — the Qt6 Python bindings that power the entire UI
- [PyInstaller](https://pyinstaller.org/) — makes it possible to ship a single folder to an end user without requiring Python

---

## 👤 Contact / Author

**Author:** HinglishKey Team

The project does not currently include author contact details in the codebase. If you have questions, open an issue on the GitHub repository.

If you made it this far — thank you for reading. HinglishKey was built because switching mental gears between Hinglish and English mid-sentence is a real friction point for real people. If it saves even a few keystrokes a day for someone typing in their native rhythm, it is doing its job.