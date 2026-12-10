# Smart Power

A lightweight, Windows-first Python Terminal User Interface (TUI) for scheduling system power actions safely in the background.

> **Target Platform**: Windows 10 / 11 | **Python**: 3.10+ | **Version**: `0.1.1`

## Features

- **4 Native Windows Power Actions**: `Shutdown System`, `Restart System`, `Sleep`, and `Lock Session` using Windows-native utilities (`shutdown.exe`) and Win32 APIs (`ctypes`).
- **Flexible Timing**:
  - **Relative duration** (`1m` to `24h`, e.g., `25`, `25m`, `1.5h`, `2h`) — anchored only at final confirmation so pausing on menus never eats into your timer.
  - **Exact clock time** (`15:30`, `3:30 PM`, `12 AM`) — automatically rolls past times forward to `Tomorrow at [Time]` (including if a clock time passes while waiting on the Review screen, with re-confirmation).
- **Invisible Background Worker**: Runs completely hidden in the Windows background (no secondary CMD/console window). Closing or hiding the TUI (`Q`) leaves the schedule running, and reopening Smart Power re-attaches straight to the live countdown.
- **Smooth Countdown & Live Editing**: Second-by-second countdown without skipped seconds, plus an **Edit** menu (`E`) to change the time (freely switching between relative and exact) or change the power action without losing your current timer if you back out.
- **Single-Schedule Safety**: Enforces one active schedule at a time; if a second window tries to confirm a new schedule while one is already running, it blocks duplicates and offers **Edit**, **Cancel**, or **View**.
- **2-Minute Grace Period for Destructive Actions**: `Shutdown` and `Restart` attempt a standard non-forced run first. If the initial attempt fails (whether blocked by open applications or another error such as insufficient permissions), Smart Power displays the specific cause, grants a 2-minute grace period, and retries with `/f`.
- **Overdue Wake-from-Sleep Protection**: If the PC wakes from sleep more than 15 seconds past the scheduled target time, the action safely aborts with a clear alert instead of firing unexpectedly.
- **Clean Error Boundaries & Diagnostic Logs**: Never prints raw tracebacks to the screen; writes rotating logs to `%LOCALAPPDATA%\SmartPower\smart_power.log` and shows the exact log path on every error or failure panel.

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

| Screen | Keys | Action |
|---|---|---|
| **Main Menu** | `Up` / `Down`, `Enter` | Select Relative, Exact, or Exit |
| **Main Menu** | `Q`, `Esc` | Exit application |
| **Time Input** | Text, `Backspace`, `Enter`, `Esc` | Edit time in place (errors stay inline), confirm, or go back |
| **Action Selection** | `Up` / `Down`, `Enter`, `Esc` | Pick power action or go back one step |
| **Review** | `Enter` / `Y`, `N` / `Esc` | Confirm and arm schedule, or go back one step |
| **Active Countdown** | `E` | Open Edit menu (`Change time` or `Change power action`) |
| **Active Countdown** | `C`, `Esc` | Open cancel confirmation (`Y`/`Enter` cancels, `N`/`Esc` keeps running) |
| **Active Countdown** | `Q` | Close TUI while keeping the background timer running |
| **Conflict** | `E`, `C`, `V` / `Esc` | Edit, cancel, or view the already-running schedule |
| **Any Screen** | `Ctrl+C` | Exit TUI cleanly without disturbing any running background schedule |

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
    ├── theme.py             # Console color palette
    ├── views.py             # Pure Rich panel renderers (80x24 safe)
    └── app.py               # Flat Screen state machine & keyboard controller
```

## Running the Test Suite

Always run automated tests with dry-run mode enabled:

```powershell
$env:SMART_POWER_DRY_RUN = "1"
python -m unittest discover tests -v
```

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for full release history and detailed changes.
