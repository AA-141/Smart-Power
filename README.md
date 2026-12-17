<p align="center">
  <img src="assets/logo.png" alt="Smart Power logo" width="160" />
</p>

<h1 align="center">Smart Power</h1>

<p align="center">
  A lightweight, standalone Windows terminal app for scheduling <strong>Shutdown</strong>, <strong>Restart</strong>, <strong>Sleep</strong>, and <strong>Lock</strong> safely in the background.
</p>

<p align="center">
  <strong>Windows 10 / 11 (x64)</strong> &middot; <strong>No Python Required</strong> &middot; <strong>Version 0.3.0</strong>
</p>

---

## Quick Start

1. Download **`SmartPower.exe`** from the latest [GitHub Release](../../releases/latest).
2. Double-click **`SmartPower.exe`** (or run it in Windows Terminal / PowerShell).
3. Pick a duration or exact time, choose your power action, confirm, and close or hide the window whenever you want.

> **Windows SmartScreen Notice:** `SmartPower.exe` is an open-source, unsigned community binary, so Windows may show *"Windows protected your PC"* on first launch (click **More info -> Run anyway**). Every release includes `SHA256SUMS.txt` and GitHub Build Provenance Attestation so you can verify the exact binary before running it.

## Highlights

- **4 Native Windows Power Actions:** `Shutdown System`, `Restart System`, `Sleep`, and `Lock Session` with clean Unicode icons and automatic ASCII fallback.
- **Fast, Unitless Time Entry:** Relative presets (`15m`–`2h`), plain minutes/hours, `H:MM`, exact hour shorthand (`4`, `16`), or colonless 4-digit `HHMM` (`1234`, `1630`) with live preview.
- **Invisible Background Worker:** Closing or hiding the window (`Q`) keeps your countdown running; reopening `SmartPower.exe` re-attaches straight to the live timer.
- **Built-In Safety:** One active schedule at a time, 2-minute grace period before forced shutdown/restart retry, overdue wake-from-sleep abort, and automatic Persian/non-English keyboard shortcut support.

## Quick Controls

| Context | Key | Action |
|---|---|---|
| Global | `Ctrl+C` | Exit TUI cleanly (running background schedule stays active) |
| Idle Home | `N` / `Q` / `Esc` | Start a new schedule / Exit Smart Power |
| Active Home | `E` / `C` / `Q` | Edit active schedule / Cancel schedule / Hide window |
| Setup / Edit | `M` | Switch between `Relative` and `Exact` tabs |
| Setup / Edit | `Tab` / `Space` / `Shift+Tab` | Move between top-level sections (`Mode`, `Quick`, `Time`, `Action`) |
| Setup / Edit | `Left` / `Right` | Pick `Quick` presets or move between time input and `min`/`hr` or `AM`/`PM` |
| Setup / Edit | `Up` / `Down` | Step time, toggle `min`/`hr` or `AM`/`PM`, or choose power action |
| Setup / Edit | `Enter` / `Esc` | Proceed to `Review` / Discard and return to `Home` |
| Review | `Enter` or `Y` / `N` or `Esc` | Arm schedule / Go back to `Setup / Edit` |
| Armed / Status | Any key | Skip 2-second `Armed` cue immediately or dismiss status screen |
| Conflict | `E` / `C` / `V` | Edit active / Cancel active / View live countdown |
| Cancel Dialog | `Y` or `Enter` / `N` or `Esc` | Confirm cancellation / Keep schedule running |

## For Developers & Source Usage

Smart Power requires Python 3.10+ and [`rich`](https://pypi.org/project/rich/) when running from source:

```powershell
# Safe dry-run simulation (works on SmartPower.exe or from source)
.\SmartPower.exe --dry-run
$env:SMART_POWER_DRY_RUN = "1"; python -m src.smart_power

# Run automated test suite (dry-run)
$env:SMART_POWER_DRY_RUN = "1"; python -m unittest discover tests -v

# Build standalone dist\SmartPower.exe locally
.\.venv-build\Scripts\python.exe packaging\build.py
```

- **State & logs:** `%LOCALAPPDATA%\SmartPower\state.json` and `%LOCALAPPDATA%\SmartPower\smart_power.log`
- **Release history:** See [CHANGELOG.md](CHANGELOG.md)
