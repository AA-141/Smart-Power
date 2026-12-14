# Smart Power

A lightweight, Windows-first Python Terminal User Interface (TUI) for scheduling system power actions safely in the background.

> **Target Platform**: Windows 10 / 11 | **Python**: 3.10+ | **Version**: `0.2.1`

## Features

- **4 Native Windows Power Actions**: `Shutdown System`, `Restart System`, `Sleep`, and `Lock Session` using Windows-native utilities (`shutdown.exe`) and Win32 APIs (`ctypes`), displayed with crisp, aligned Unicode icons (plus automatic ASCII fallback) and a clean, decluttered action list.
- **Effortless Dynamic Time Entry (Zero Typed Units)**:
  - Unified tabbed **Setup / Edit** screen (`Relative` | `Exact`) combining time configuration and power action selection.
  - **Relative tab**: Quick duration presets (`15m`, `30m`, `1h`, `1h 30m`, `2h`) right above `Duration` (highlight clears automatically when cleared or custom; `Enter` applies the highlighted preset when empty or keeps your custom duration), plain numbers with an arrow-controlled `min`/`hr` selector, or `H:MM` (e.g. `1:30`, `7:13`) which automatically dims the unit selector.
  - **Exact tab**: Hour-only shorthand (`4` -> `4:00`, `16` -> `16:00`), 4-digit `HHMM` shorthand (`1234` -> `12:34`, `1630` -> `16:30`, `0030` -> `00:30`), or `H:MM` / `HH:MM`. Hours `1`–`12` keep `AM`/`PM` active (defaulting to the nearest upcoming time), while `0` and `13`–`23` switch automatically to 24-hour mode and dim `AM`/`PM`.
  - **Non-English Keyboard Friendly**: Works seamlessly when your Windows keyboard layout is set to Persian or other non-Latin layouts — both localized digits (`0`-`9`) and shortcut letters (`N`, `E`, `C`, `Q`, `M`, `Y`, `V`) are recognized automatically.
  - **Live Preview & Inline Validation**: Shows the resolved schedule live (`= 7h 13m (Today at ...)` or `Tomorrow at ...`), blocks invalid/incomplete entries inline without losing your input, and never auto-jumps focus while typing.
- **Living, Animated Home Dashboard**:
  - Unified `Home` screen showing an idle dashboard when empty and a live countdown dashboard when armed.
  - Large 3-line block digits (with no duplicate small `Remaining` readout), an animated progress bar, a subtle 4 Hz pulse indicator, zero-skip second-by-second updates, and distinct visual states for **Normal**, **Final Minute (<60s)**, and **Grace Period**.
  - Spacious framed layout (`22`–`28` rows tall) on a full black (`#000000`) background with centered interior content, high-contrast focus pills, flicker-free alternate-screen `Live` updates (restoring your terminal cleanly on exit), centered scaling on large terminals, compact fallback below `80x24`, and automatic ASCII fallback for legacy consoles.
- **Streamlined 3-Screen Hub, Live Editing & Readable Transitions**: Complete any schedule in 3 core screens (`Home` -> `Setup / Edit` -> `Review` -> `Home`). Pressing `E` opens `Setup / Edit` pre-populated with your active timer; changing only the power action preserves both the exact target time and original start time so the progress bar continues smoothly without resetting to `0%`. A 2-second skippable `SCHEDULE ARMED` confirmation precedes the countdown, and post-action status/error screens wait cleanly until you press any key.
- **Invisible Background Worker**: Runs hidden in the Windows background (no secondary CMD/console window). Closing or hiding the TUI (`Q`) keeps the timer running, and reopening Smart Power re-attaches straight to the live countdown.
- **Single-Schedule Safety**: Enforces one active schedule at a time; if a second window tries to arm a schedule while one is already live, Smart Power blocks duplicates and offers **Edit**, **Cancel**, or **View**.
- **2-Minute Grace Period for Destructive Actions**: `Shutdown` and `Restart` attempt a standard non-forced run first. If blocked by open apps or another error, Smart Power displays the specific cause, grants a 2-minute grace period, and retries with `/f`.
- **Overdue Wake-from-Sleep Protection**: If the PC wakes from sleep more than 15 seconds past the target time, the schedule aborts safely with a clear alert.
- **Clean Error Boundaries & Diagnostic Logs**: Never prints raw tracebacks to the screen; writes rotating logs to `%LOCALAPPDATA%\SmartPower\smart_power.log` and displays `Log file: <path>` on every error or failure panel.

## Requirements

- Microsoft Windows 10 or 11
- Python 3.10 or newer
- [`rich`](https://pypi.org/project/rich/) (the only third-party dependency; everything else uses the Python standard library)

```powershell
pip install rich
```

## Quick Start

Run from the repository root:

```powershell
python -m src.smart_power
```

Or with `PYTHONPATH=src`:

```powershell
$env:PYTHONPATH = "src"
python -m smart_power
```

### Safe Dry-Run Mode

Test the full workflow without triggering any Windows power commands or privilege changes:

```powershell
$env:SMART_POWER_DRY_RUN = "1"
python -m src.smart_power
```

## Keyboard Controls

### Global

| Key | Action |
|---|---|
| `Ctrl+C` | Exit TUI cleanly from any screen (any running background schedule stays active) |
| Any non-English layout | Persian/localized digits and shortcut letters work automatically on Windows |

### Home Dashboard — Idle (No Active Schedule)

| Key | Action |
|---|---|
| `N` | Open **New Schedule** immediately |
| `Up` / `Down` | Move between `New Schedule` and `Exit` |
| `Enter` | Select highlighted option |
| `Q` or `Esc` | Exit Smart Power |

### Home Dashboard — Active Countdown

| Key | Action |
|---|---|
| `E` | Edit the active schedule (time, power action, or both) |
| `C` or `Esc` | Open cancel confirmation |
| `Q` | Hide/close TUI while keeping the background schedule running |

### Setup / Edit Screen

**Mode & Section Navigation**

| Key | Action |
|---|---|
| `M` | Switch between `Relative` and `Exact` tabs |
| `Tab` or `Space` | Move to the next top-level section (`Mode` -> `Quick` -> `Time` -> `Action`, never entering the side selector) |
| `Shift+Tab` | Move to the previous top-level section |
| `Enter` | Proceed to `Review` (on `Quick` with an empty field, applies the highlighted preset first) |
| `Esc` | Discard changes and return to `Home` |

**Time & Presets**

| Key | Where | Action |
|---|---|---|
| `Left` / `Right` | `Mode` tabs / `Quick` row | Switch tabs or pick a preset (`15m`, `30m`, `1h`, `1h 30m`, `2h`); `Up`/`Down` stay within the row |
| `0`–`9` | `Quick` row (Relative) | Jump straight to `Duration` and insert that digit |
| `0`–`9`, `:`, `Backspace` | Time input | Type or edit duration/clock time (supports `Exact` 4-digit `HHMM` shorthand like `1234` or `1630`) |
| `Up` / `Down` | Time input | Step value up/down (empty starts at `1 min` or next whole hour) |
| `Right` / `Left` | Time input <-> Selector | Dedicated keys to move between time input and active `min`/`hr` or `AM`/`PM` selector |
| `Up` / `Down` | Active selector | Toggle `min` / `hr` (Relative) or `AM` / `PM` (Exact) |
| `Up` / `Down` | `Action` list | Choose `Shutdown`, `Restart`, `Sleep`, or `Lock` |

### Review, Dialogs & Status Screens

| Screen | Confirm / Action | Back / Continue |
|---|---|---|
| **Review** | `Enter` or `Y` — Arm schedule | `N` or `Esc` — Back to `Setup / Edit` |
| **Schedule Armed** | Auto-advances after `2s` | Any key — Jump immediately to live countdown |
| **Conflict** | `E` — Edit active · `C` — Cancel active | `V` or `Esc` — View active countdown |
| **Cancel Confirmation** | `Y` or `Enter` — Cancel schedule | `N` or `Esc` — Keep schedule running |
| **Status / Error** | Waits until acknowledged | Any key — Return to `Home` |

## Architecture & Local Files

Smart Power separates the interactive TUI from a hidden background worker process (`pythonw.exe` / `python.exe -m smart_power.worker`) synchronized through atomic JSON persistence:

- **State file**: `%LOCALAPPDATA%\SmartPower\state.json` (fallback: `~/.smartpower/state.json`)
- **Diagnostic log**: `%LOCALAPPDATA%\SmartPower\smart_power.log` (rotating, 512 KB max, 2 backups; fallback: `~/.smartpower/smart_power.log`)

```text
src/smart_power/
├── main.py                  # CLI entry point & top-level error boundary
├── worker.py                # Hidden background timer & grace-period executor
├── core/
│   ├── models.py            # ActiveSchedule schema (v1) & status enums
│   ├── timing.py            # Duration/clock parsing, rollover & countdown formatting
│   ├── storage.py           # Atomic JSON state & Win32 ctypes PID liveness checks
│   └── logging_utils.py     # Stdlib rotating diagnostic logger
├── actions/
│   ├── base.py              # PowerActionHandler protocol & ActionResult
│   ├── registry.py          # Registered power actions
│   └── windows_ops.py       # Windows shutdown.exe / ctypes implementations & dry-run
└── tui/
    ├── theme.py             # Core palette, derived tints & Unicode/ASCII glyph maps
    ├── components.py        # Shared screen frame, 3-line big digits, progress bar & pulse
    ├── composer.py          # Pure Setup/Edit state, presets, dynamic time parser & keys
    ├── views.py             # Pure v0.2.1 Rich screen renderers (80x24 + compact fallback)
    └── app.py               # Flat 6-screen hub controller & persistent alternate-screen Live loop
```

## Running the Test Suite

Always run automated tests with dry-run mode enabled:

```powershell
$env:SMART_POWER_DRY_RUN = "1"
python -m unittest discover tests -v
```

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for full release history and detailed changes.
