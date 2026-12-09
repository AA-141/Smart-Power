# Quickstart Validation Guide: Core Scheduler Bugfixes & Reliability Hardening

**Feature**: `002-scheduler-bugfixes-stability` | **Date**: 2026-12-09

## Prerequisites

- Windows 10/11 with Python 3.10+ (verified on Python 3.14)
- `rich` installed in the active Python environment
- Run all commands from the repository root (`Smart-Power`)

## 1. Automated Verification (Safe Dry-Run)

Run the full unit and integration test suite with simulation mode enabled (zero real OS power calls):

```powershell
$env:SMART_POWER_DRY_RUN = "1"
python -m unittest discover tests -v
```

**Expected outcome**: All tests pass (0 failures, 0 errors), including tests for Win32 `ctypes.wintypes` liveness checks, hidden worker creation flags, worker crash recovery, dry-run privilege isolation, invalid UTF-8 state recovery, no raw tracebacks, conflict detection, navigation/edit loop, rollover formatting, cause-specific grace period + forced retry, deferred relative-time anchoring, and zero-skip countdown rendering.

## 2. Manual End-to-End Validation (Dry-Run Mode)

Launch the TUI safely in dry-run mode:

```powershell
$env:SMART_POWER_DRY_RUN = "1"
python -m src.smart_power
```

Validate each user journey against the [contracts](contracts/navigation-and-worker-contracts.md):

1. **Invisible Worker & Restart Persistence (US1)**:
   - Schedule `Relative` -> `5m` -> `Lock Session` -> Confirm.
   - Verify **no secondary CMD/console window** opens on screen or taskbar.
   - Press `Q` to hide the TUI, then relaunch `python -m src.smart_power`.
   - Verify the active countdown resumes immediately (schedule is not deleted).
2. **Inline Error Editing & Step-by-Step Back Navigation (US2)**:
   - Cancel the active schedule (`C` -> `Y`) and verify return to **Main Menu** (app does not exit).
   - Enter `Relative` -> type invalid text `abc` -> Enter -> verify inline error appears and `abc` remains editable in place.
   - Fix to `25m` -> Enter -> on Action Selection press `Esc` -> verify return to Time Input; re-advance to Review -> press `Esc` -> verify return to Action Selection (app does not exit).
3. **Edit Menu & Relative Duration Anchoring (US2 & US3)**:
   - Wait ~15 seconds on Action Selection after entering `25m`, advance to Review, and verify Review still shows `25 minutes`.
   - Confirm and press `E` on Active Countdown -> verify Edit menu shows **Change time** and **Change power action**.
   - Choose **Change time** -> verify you can switch to **Exact clock time**; press `Esc` back to Active Countdown and verify original schedule is untouched.
4. **Conflict Handling Across Two Windows (US2)**:
   - Open two terminals both on the Main Menu (no active schedule).
   - Confirm a schedule in Terminal 1.
   - Complete the wizard in Terminal 2 and press Confirm -> verify Terminal 2 blocks duplicate creation and offers **Edit** or **Cancel** for the existing schedule.
5. **Tomorrow Rollover & Smooth Countdown (US3)**:
   - Enter an exact clock time earlier than current time -> verify notice displays `Tomorrow at [Time]`.
   - Observe Active Countdown for 90+ seconds -> verify consecutive seconds decrement smoothly without skipping.
6. **Diagnostic Log Path on Errors (US5)**:
   - Verify diagnostic logs are written to `%LOCALAPPDATA%\SmartPower\smart_power.log` and that error/failure panels display the exact log file path without raw stack traces.
