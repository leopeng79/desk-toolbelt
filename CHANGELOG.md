# Changelog

All notable changes to **Desk Toolbelt** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [3.2] - 2026-12-18

### Added
- Built-in `--selftest` now includes a **Portable** check that verifies data is stored next to the executable.
- Automatic migration of legacy Chinese data folders: `data\剪贴板图片`, `data\大文本`, `data\剪贴板归档` and `截图\` are renamed to `clipboard-images`, `big-text`, `clipboard-archive` and `Screenshots` on first launch; archived text files and stored image paths are updated accordingly.

### Changed
- Runtime data folders now use English names: `data\clipboard-images`, `data\big-text`, `data\clipboard-archive`, and `Screenshots\` for screenshots, whiteboard exports and Save As files. Default screenshot prefix is `Screenshot`.
- Archived clipboard text files are named `clipboard-archive-YYYY-MM.txt`.
- Button labels (filter pills, drop-down buttons and the buttons in the annotation, whiteboard, Save As, About and shortcut windows) now size themselves to the measured text width instead of a fixed width, so longer translations (English, German, …) are no longer clipped.
- Clipboard filter labels in English use plural forms: `All / Text / Images / Files / Last 7 days / Last 30 days`.
- Cleaned up leftover Chinese text in the English UI: unit names in the converter, history counters (`Pads: n`, `Screenshots: n`), archive titles and notices, and the user-guide hint.
- `About → Version history` lists the v3.2 changes above.

### Fixed
- Taskbar button showed the default Tk feather instead of the app icon: the window **class** icons (large and small) are now set to the toolbox logo as well, next to the regular window icons.
- Placeholder hint "formula" ghosting behind the first line of a non-empty pad after resizing, switching theme or switching language.
- Third-level submenus (menu → Appearance → UI Style) could cover the main menu when the window sits against the right edge of the screen; submenus now prefer the side that does not overlap any ancestor menu.
- Packaged build could crash in `tcl86t.dll` during the theme-switch step of `--selftest` (re-entrant `<Configure>` handling while the UI was being rebuilt).

### Removed
- Dead code: unused `Segmented` widget, unused `ToolBelt._restore`, unused `store.big_dir`, unused parameters and helpers in `screenshot.py`, `i18n.py` and `app.py`.

## [3.1] - 2026-12-18

### Added
- **14 languages**: 简体中文, 繁體中文, English, Deutsch, Français, Español, Português, 日本語, 한국어, ไทย, Bahasa Melayu, Filipino, Bahasa Indonesia, Tiếng Việt. Follows the Windows display language on first launch; switchable at any time from **Menu → Language**, sorted by native name. Missing strings fall back to English and then to the source text. Fonts are chosen per language.
- Multi-monitor aware menus: the main menu opens on the monitor under the mouse; submenus flip to the other side when they would leave the work area and shift up near the bottom edge, so parent and submenu are always fully visible side by side.
- Tray menu and tooltips follow the selected language.

### Changed
- Toolbar animation redesigned: hovering or clicking a card *picks it up* (lift, slight tilt, softer shadow) and keeps it in that pose; leaving *puts it down* with two decaying left-right swings. Grabbing a card mid-swing continues from its current pose.
- Submenus open to the right by default and flip to the left when there is no room; a 4 px overlap keeps parent and child visually connected.

### Fixed
- Menus and submenus overlapping each other on multi-monitor setups with negative coordinates or mixed DPI.
- Stiff, abrupt toolbar hover animation.

## [3.0] - 2026-12-18

### Added
- Renamed to **Desk Toolbelt** with a new toolbox logo.
- Clipboard **click-to-paste**: clicking a history entry copies it and pastes it straight into the window that was active before Desk Toolbelt (toggle under **Menu → System → Paste on click**).
- Clipboard range filters: Last 7 days / Last 30 days.
- Per-entry pin, reveal-file and delete buttons; cleanup helper (7 / 30 / 90 days, clear all keeping pinned, open folder) with a "time to clean up" hint when history grows large.
- Three UI styles under **Menu → Appearance → UI style**: Light · White belt, Dark · Charcoal belt, Classic · Brown belt; palette and belt style change together and are remembered.
- Leather-belt toolbar: metal buckle, stitched strap, six hanging tool cards with hover sway and tooltips.

### Changed
- Clipboard list rewritten as a self-drawn virtual list: only visible rows are drawn, thumbnails are loaded on demand and cached (max 60), so hundreds of entries refresh in milliseconds with no stutter or black frames.
- Clipboard storage is lighter: list queries no longer read full text; text over 64 KB is stored in `data\big-text\`; entries older than 30 days are archived to monthly text files and removed from the database.

## [2.9] - 2026-12-04

### Fixed
- A menu could appear by itself right after launch (window lookup by title matched the menu window).
- Moving the mouse from a cascade item to a normal item closed the whole menu.
- A submenu could not be reopened after being closed once.
- Ghost entries left in the menu chain kept the watchdog timer alive and made `Esc` unreliable.

## [2.8] - 2026-12-03

### Fixed
- Clicking outside a menu did not close it when the click landed on another application (now detected with a global button poll).
- Clicks on a parent menu row while a submenu was open could be swallowed.
- A failure in one watchdog tick could stop the timer and leave menus stuck on screen.

## [2.7] - 2026-12-03

### Fixed
- Submenus did not follow the mouse from item to item and sometimes stayed on screen.
- Submenus are now closed when the main window disappears, another app takes the foreground, or the parent menu closes.
- Hover tracking runs on a single 28 ms tick that dispatches by screen coordinates; only one timer exists while menus are open.

## [2.6] - 2026-12-03

### Added
- `--selftest` silent self-check (startup, UI, menu, theme, language, portable) used before every release.

### Changed
- Menus no longer steal focus, are reused instead of recreated, and only move the highlight rectangle on hover.
- All popups (menus, toasts, magnifier, pinned images, whiteboard, capture overlay) are tool windows and no longer create extra taskbar buttons.
- The settings menu tree is built once and pre-warmed after startup.

### Fixed
- A leftover grab could make the UI look frozen; closing a menu always returns focus to the main window.
- Menus stayed on screen when the main window was minimized or sent to the tray.

## [2.5] - 2026-12-03

### Changed
- Magnifier rebuilt as a physical lens that follows the mouse: wheel cycles 2× / 4× / 8×, `Ctrl` + wheel resizes the lens, the lens excludes itself from capture, and it drops to ~5 fps when the mouse is still.

### Fixed
- Tray icon missing (pystray passes one argument when evaluating menu labels).
- Zombie process after quitting; single-instance wake-up now uses a named event.

## [2.4] - 2026-12-02

### Added
- Resizable annotation window (maximize, drag edges and corners).
- Custom-drawn macOS-style menus with rounded panels, blue highlight and submenus; settings menu reorganised into submenus (Appearance / Save Location / System / Shortcuts).
- System settings: launch at startup, custom image folder, automatic cleanup of old clipboard entries.
- Tick-to-sum on the calc pad: only checked rows are added to the total.
- Whiteboard works on the monitor under the mouse instead of spanning both monitors.

### Changed
- Interface redesigned in a macOS-like style: system palette, Source Han Sans, rounded cards.

## [2.3] - 2026-12-02

### Fixed
- Whiteboard saved a half-empty image on dual-monitor setups.

## [2.2] - 2026-12-02

### Added
- Whiteboard and magnifier; annotation editor rebuilt with a menu bar and single-row tool bar.
- Undo as a 30-step snapshot stack; shortcuts grouped by the six modules with conflict detection and automatic fallback.
- Global hotkeys for every tool.

### Fixed
- Three "clicked but nothing happened" cases: errors are logged, long captures are saved first, pinning falls back through three sources.

## [2.0] - 2026-12-01

### Added
- Screenshot module: region capture, full screen, scrolling long capture, annotation editor, pin to screen, Save As.

## [1.0] - 2026-12-01

### Added
- First release: Calc Pad, Unit Converter and Clipboard; single-file portable exe, no registry writes.

[3.2]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v3.2
[3.1]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v3.1
[3.0]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v3.0
[2.9]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v2.9
[2.8]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v2.8
[2.7]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v2.7
[2.6]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v2.6
[2.5]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v2.5
[2.4]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v2.4
[2.3]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v2.3
[2.2]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v2.2
[2.0]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v2.0
[1.0]: https://github.com/leopeng79/desk-toolbelt/releases/tag/v1.0
