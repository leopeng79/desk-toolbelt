<div align="center">

<img src="docs/images/logo.png" alt="Desk Toolbelt logo" width="120" />

# Desk Toolbelt

**A Handy Toolkit for Your Desktop.**

A lightweight, portable Windows toolbox that hangs six everyday utilities on one leather belt — a live calc pad, a unit converter, a click-to-paste clipboard manager, a screenshot suite, a whiteboard and a magnifier. No install, no registry, no account, no telemetry. One exe, 14 languages, three UI styles.

[简体中文](README.zh-CN.md) · [Features](#features) · [Quick start](#quick-start) · [Usage](#usage) · [Building from source](#build-from-source) · [Changelog](CHANGELOG.md)

![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-2563EB)
![Python](https://img.shields.io/badge/python-3.14%2B-3776AB?logo=python&logoColor=white)
![UI](https://img.shields.io/badge/UI-Tkinter-3776AB)
![Portable](https://img.shields.io/badge/portable-no%20registry-6B7280)
![Languages](https://img.shields.io/badge/languages-14-8B5CF6)
![License](https://img.shields.io/badge/license-MIT-green)

</div>

![Desk Toolbelt demo — six tools, live calculation, unit conversion, clipboard, screenshot, whiteboard, magnifier, themes and languages](docs/images/desk-toolbelt-demo.gif)

## Why Desk Toolbelt

Small desktop chores usually mean five different apps, five tray icons and five different ways of remembering where things are. Desk Toolbelt puts the small stuff on **one belt**: pick the tool you need, do the thing, put it back. Everything stays on your machine, in one folder you can copy to a USB stick.

- **Quick sums without opening a calculator** — type `1299 + 249 + 89`, `1299 * 0.08` or `ans * 0.12` and every line evaluates as you type. Tick rows to sum only those, or lock a pad so a result you already used can't be edited by accident.
- **Unit conversions that update all at once** — type `100` in Celsius and read Fahrenheit, Kelvin and Rankine in the same glance; 12 categories, affine temperature conversion included.
- **Clipboard history you can actually use** — text, images and files are kept with search, pin and 7/30-day filters. Click an entry and it is pasted straight into the window you were typing in a moment ago.
- **Screenshots that do the follow-up** — region, full screen, scrolling long capture and pin-to-screen with `F1`–`F4`; annotate with shapes, arrows and text without opening an image editor.
- **A whiteboard for the whole screen** — draw over whatever is on screen, erase back to the real desktop pixels (not white paint), save the result.
- **A magnifier that follows the mouse** — a physical-looking lens that zooms whatever is under the cursor, with 2× / 4× / 8× on the wheel and no "mirror in mirror" effect.
- **No installation, no leftovers** — a single exe, settings and history in `data\` next to it, autostart as a shortcut in the Startup folder (no registry keys, no AppData). Copy the folder to another PC and it just runs.
- **Speaks your language** — 14 languages, follows the Windows display language on first launch, switchable live; three interface styles whose toolbar belts change with the theme.

## Why the name Desk Toolbelt?

A **toolbelt** is the thing you strap on when you want your tools within reach rather than in a drawer: each tool has its own loop, you grab the one you need, and it goes back when you're done. The top bar is drawn as a leather belt with six hanging tool cards — hover a card and it is *picked up* (lifted, tilted, shadow softened); move away and it is *put back down* with two small decaying swings.

## Features

| | |
| --- | --- |
| **Calc Pad** | Every line evaluates as you type: arithmetic, parentheses, variables, `ans`, percentages, date arithmetic. Total of all rows or only ticked rows. Lock, rename, export to `.txt`, multiple pads with history. |
| **Unit Converter** | 12 categories — length, weight, area, volume, pressure, power, temperature, time, angle, capacitance, speed, data storage. Type in any field, all others update; conversion history in the right panel. |
| **Clipboard** | Text, image and file history in a self-drawn virtual list that stays smooth with thousands of entries. Search, pin, reveal in Explorer, delete, 7/30-day range, cleanup helper, automatic monthly archive. Click an entry to paste it into the previous window. |
| **Screenshot** | `F1` region (double-click for the window), `F2` scrolling long capture, `F4` full screen, `F3` pin to screen. Annotation editor with pen, line, arrow, rectangle, ellipse, star, tick, cross, text, undo/redo, rotate, save / save as. |
| **Whiteboard** | Full-screen overlay for sketching on top of the desktop. Real eraser (reveals the pixels underneath), 8 colours, 5 stroke widths, 5 text sizes, unlimited undo/redo, saves to `Screenshots\`. |
| **Magnifier** | A lens that follows the mouse. Wheel cycles 2× / 4× / 8×, `Ctrl` + wheel resizes the lens; excluded from screen capture; drops to ~5 fps when idle. |
| **Leather-belt toolbar** | Six hanging tool cards with a pick-up / put-down animation, matching three interface styles: Light · White belt, Dark · Charcoal belt, Classic · Brown belt. |
| **14 languages** | 简体中文, 繁體中文, English, Deutsch, Français, Español, Português, 日本語, 한국어, ไทย, Bahasa Melayu, Filipino, Bahasa Indonesia, Tiếng Việt. Follows the system by default; sorted by native name. |
| **Menus that behave** | Custom-drawn menus that stay on the monitor where your mouse is, flip submenus to the other side near screen edges, and keep three-level cascades clear of the main menu. |
| **Global hotkeys** | `F1`–`F4` for screenshots, `F3` to pin, `Ctrl+Alt+M` for the magnifier, `Alt+1`–`Alt+6` to switch tools, `Ctrl+1`–`Ctrl+9` to paste clipboard entries. All editable, with conflict detection. |
| **Tray & single instance** | Lives in the notification area; closing can minimize to tray; launching again brings the existing window to the front. |
| **Portable & private** | No installer, no registry writes, no AppData. Data lives in `data\` beside the exe (falls back to `%LOCALAPPDATA%\Desk Toolbelt` only if the folder is read-only). |

<p align="center">
  <img src="docs/images/screenshot-calc.png" alt="Calc Pad — live line-by-line evaluation" width="49%" />
  <img src="docs/images/screenshot-clipboard.png" alt="Clipboard history — search, pin, click to paste" width="49%" />
</p>
<p align="center">
  <img src="docs/images/screenshot-converter.png" alt="Unit Converter — all units update at once" width="49%" />
  <img src="docs/images/screenshot-screenshot.png" alt="Screenshot — region, long capture, pin, full screen" width="49%" />
</p>
<p align="center">
  <img src="docs/images/screenshot-dark-languages.png" alt="Dark theme with the language menu" width="66%" />
</p>

## Platform support

| Platform | Status | Notes |
| --- | --- | --- |
| Windows 10 / 11 (x64) | Supported | Prebuilt portable zip on the [Releases](https://github.com/leopeng79/desk-toolbelt/releases) page; run from source with Python 3.14+. |
| Windows on ARM | Not tested | Should run under emulation; not officially tested. |
| macOS | Planned | The UI layer is Tkinter, but capture, clipboard, hotkeys and tray are Win32-specific today. |
| Linux | Not planned | Same reason as macOS. |

## Quick start

### Option A — Download a build

1. Open [Releases](https://github.com/leopeng79/desk-toolbelt/releases) and download `Desk-Toolbelt-v3.2-win64-portable.zip`.
2. Extract it anywhere — `D:\Tools\Desk Toolbelt`, a USB drive, a synced folder.
3. Run `Desk Toolbelt.exe`. On first launch it creates `data\` and `Screenshots\` beside itself.

> **Notes**
> - Nothing is written to the registry or AppData. To uninstall, delete the folder.
> - To carry your pads, clipboard history and settings to another PC, copy `data\` and `Screenshots\` along with the exe.
> - Upgrading from v3.1 or earlier: the old Chinese data folders (`data\剪贴板图片`, `data\大文本`, `data\剪贴板归档`, `截图\`) are renamed automatically on first launch; nothing is lost.
> - The release zip also contains `使用说明.txt`, a detailed Chinese user guide.

### Option B — Run from source

```bash
git clone https://github.com/leopeng79/desk-toolbelt.git
cd desk-toolbelt
pip install -r src/requirements.txt
python src/app.py
```

Requires Python 3.14+ on Windows with Tkinter (included in the python.org installer). Dependencies: `Pillow`, `pystray`, `pylnk3`.

## Usage

### Hotkeys

| Hotkey | Action |
| --- | --- |
| `F1` | Region screenshot (double-click inside the selection to capture the whole window) |
| `F2` | Scrolling long screenshot (select a region, scroll, press `Space` / `Enter` for each next screen) |
| `F3` | Pin an image to the screen (clipboard image first, then the latest screenshot) |
| `F4` | Full-screen screenshot (all monitors) |
| `Ctrl+Alt+M` | Toggle the magnifier lens (wheel = zoom, `Ctrl`+wheel = lens size, right-click / `Esc` = close) |
| `Alt+1` … `Alt+6` | Switch between Calc Pad, Unit Converter, Clipboard, Screenshot, Whiteboard, Magnifier |
| `Ctrl+N` | New pad |
| `Ctrl+Shift+C` | Copy the current pad's results |
| `Ctrl+1` … `Ctrl+9` | Paste clipboard entry 1–9 (most recent first) |
| `Ctrl+Q` | Quit |

All of them can be changed in the menu → **Shortcuts → Shortcut settings…**; conflicts with other apps are detected and shown.

### Calc Pad tips

- Start a line with `#` for a heading; the heading is skipped by the evaluator.
- `ans` refers to the result of the previous line; variables like `price = 1299` can be reused below.
- Tick the checkbox on the left of rows to make **Total** sum only those rows; leave all unticked to sum everything.
- The lock icon makes the current pad read-only; the pencil renames it; the floppy disk exports the pad and its results as `.txt`.

### Clipboard tips

- Click an entry to copy **and** paste it into the window that was active before Desk Toolbelt — no `Ctrl+V` needed. Turn this off in menu → **System → Paste on click**.
- Every row has its own pin (keep on top, never cleaned or archived), reveal-file and delete buttons.
- Clipboard entries marked "do not record" by password managers are skipped.
- Text larger than 64 KB is stored in `data\big-text\` and only referenced from the database; entries older than 30 days are archived to `data\clipboard-archive\clipboard-archive-YYYY-MM.txt`.
- Cleanup helper: the trash button on the filter row cleans entries older than 7 / 30 / 90 days, clears all non-pinned entries, or opens the clipboard folder.

### Menus

- **Menu → Appearance** — UI style (Light · White belt / Dark · Charcoal belt / Classic · Brown belt), always on top, minimize to tray on close.
- **Menu → Language** — Follow system (detected) or any of the 14 languages; takes effect immediately and is remembered.
- **Menu → Save Location** — choose a custom folder for screenshots, whiteboard and pinned images.
- **Menu → System** — launch at startup (Startup-folder shortcut), clipboard monitoring, paste on click, history size limit, automatic cleanup, open data folder, clear history.
- **Menu → Shortcuts** — shortcut settings and reset.

## Interface styles

Three complete themes; switching one changes both the UI palette and the belt style/colour of the toolbar.

| Style | Look |
| --- | --- |
| **Light · White belt** | Bright paper-like interface with a white stitched belt. |
| **Dark · Charcoal belt** | Dark charcoal interface with a dark belt. |
| **Classic · Brown belt** | Light interface with a brown leather belt. |

<p align="center">
  <img src="docs/images/screenshot-dark.png" alt="Dark · Charcoal belt with the Calc Pad" width="66%" />
</p>

## Portable data layout

Everything Desk Toolbelt creates lives beside the exe:

```text
Desk Toolbelt\
├─ Desk Toolbelt.exe
├─ data\
│  ├─ data.db                 pads, clipboard index, settings (SQLite)
│  ├─ clipboard-images\       clipboard images (original + thumbnails)
│  ├─ big-text\               clipboard text over 64 KB (named by content hash)
│  ├─ clipboard-archive\      entries older than 30 days, clipboard-archive-YYYY-MM.txt
│  ├─ selftest.log            written by --selftest
│  └─ error.log               only if something goes wrong
└─ Screenshots\               screenshots, whiteboard exports, pinned captures, Save As files
```

- The screenshot folder can be changed in **Menu → Save Location**; `data.db` stays next to the exe.
- **Backup**: copy the whole folder. **Uninstall**: delete the whole folder.
- **Move to another PC**: copy the folder, run the exe; if you had enabled launch at startup, tick it once again under **System**.
- The old database is backed up automatically as `data.db.bak-v<old version>` on first launch of a new version.

## Building from source

```bash
pip install -r src/requirements-dev.txt
python src/build.py        # -> dist/Desk Toolbelt.exe  (single-file portable exe)
```

`build.py` regenerates the icon from `src/assets/logo_src.png` with Pillow, then calls PyInstaller (`--onefile --windowed`, collecting the `langs` package). The exe is written to `dist\`.

## Testing

```bash
python src/app.py --selftest          # 9 built-in checks (UI, tray, menu, portable, theme, i18n) -> data/selftest.log
python tests/test_core.py             # calc engine, units, i18n tables, store migration
python tests/test_app_logic.py        # hidden-window app checks: save, results, lock, clipboard, search, pin
python tests/test_menus.py            # multi-monitor menu placement and submenu flipping
python -m pyflakes src/*.py src/langs/*.py tests/*.py
```

The GUI tests move their windows off-screen so they never flash on your desktop. `--selftest` is also what the release build is verified with: it exits `0` and writes `data\selftest.log` with nine `OK` lines.

## Project structure

```text
desk-toolbelt/
├─ src/
│  ├─ app.py               entry point, main window, pages, menus, tray, hotkeys wiring
│  ├─ calc_engine.py       safe expression evaluator (variables, ans, dates, formatting)
│  ├─ converter.py         unit converter panel and history
│  ├─ units.py             12 unit categories and conversion formulas
│  ├─ cliplist.py          virtual clipboard list (canvas-drawn, viewport only)
│  ├─ store.py             SQLite store, clipboard archiving, big-text files, folder migration
│  ├─ screenshot.py        screen capture, region selection, long-capture stitching
│  ├─ annotate.py          screenshot annotation editor
│  ├─ board.py / shapes.py whiteboard overlay, eraser and drawing primitives
│  ├─ magnifier.py         mouse-following magnifier lens
│  ├─ pinwin.py            pin-image windows
│  ├─ saveas.py            Save As dialog (PNG / JPEG / WEBP / BMP / GIF)
│  ├─ widgets.py           custom-drawn widgets: buttons, pills, dropdowns, macOS-style menus
│  ├─ toolbelt.py          leather-belt toolbar and pick-up / put-down animation
│  ├─ i18n.py, langs/      language tables (en is the full baseline; 14 languages)
│  ├─ winapi.py            ctypes Win32 helpers: hotkeys, clipboard, tray, DPI, monitor work area
│  ├─ meta.py              name, version, changelog shown in About
│  ├─ about.py             About dialog
│  ├─ make_icon.py         icon generator (assets/logo_src.png -> icon.ico / png)
│  ├─ build.py             PyInstaller build script
│  ├─ assets/              icon.ico, icon.png, icon64.png, logo_src.png
│  └─ requirements*.txt
├─ tests/                  test_core.py, test_app_logic.py, test_menus.py, dev_quiet.py
├─ docs/
│  ├─ DEVELOPMENT.zh-CN.md developer notes (Chinese)
│  └─ images/              logo, screenshots, demo GIF and poster used in the READMEs
├─ .github/workflows/ci.yml  Windows CI: pyflakes, tests, --selftest
├─ CHANGELOG.md
├─ LICENSE (MIT)
├─ README.md
└─ README.zh-CN.md
```

## Notes & limitations

- **Windows only for now.** Clipboard history, global hotkeys, tray, screen capture and the magnifier rely on Win32 APIs. macOS support is on the roadmap.
- **Elevated windows.** If an app runs as administrator, Windows blocks simulated input from a non-elevated Desk Toolbelt, so click-to-paste and hotkeys may not reach it. Run Desk Toolbelt as administrator if you need that.
- **Clipboard images stay local.** Nothing is uploaded anywhere; the app makes no network requests.
- **Language coverage.** English and Simplified Chinese have a complete string table; Traditional Chinese is complete as well, and the other languages cover the core interface with automatic fallback to English and then the source text for untranslated strings.
- **Long capture** relies on the page scrolling with the mouse wheel and on the content being visually continuous; sticky headers may appear more than once in the stitched image.
- **Pinned images and whiteboard output** are saved as PNG files in `Screenshots\` and are not tracked in the clipboard history.

## Changelog & versioning

Desk Toolbelt follows [Semantic Versioning](https://semver.org/). Notable changes for each version are documented in [CHANGELOG.md](CHANGELOG.md) (Keep a Changelog format), and prebuilt binaries are attached to [Releases](https://github.com/leopeng79/desk-toolbelt/releases).

## Contributing

Issues and pull requests are welcome. For code changes, please run `python -m pyflakes src/*.py src/langs/*.py tests/*.py`, the test scripts under `tests/`, and `python src/app.py --selftest` before opening a PR. New user-facing text should be written as `_T("简体中文原文")` and added to `src/langs/en.py` (and ideally the other language tables) so every language keeps working.

## License

[MIT](LICENSE) © 2026 leopeng79
