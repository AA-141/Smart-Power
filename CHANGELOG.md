# Changelog

All notable changes to Smart Power are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.1] - 2026-12-10

### Added
- **Rotating Diagnostic Logging**: Added stdlib `smart_power.core.logging_utils` writing UTF-8 logs (512 KB max, 2 backups) to `%LOCALAPPDATA%\SmartPower\smart_power.log` (with `~/.smartpower/smart_power.log` fallback) and displaying `Log file: <path>` on all TUI error and failure screens.
- **Edit Schedule Flow**: Added an intermediate Edit menu (`E` from Active Countdown) allowing users to either **Change time** (freely switching between relative duration and exact clock time) or **Change power action** (preserving the existing target time), leaving the active schedule untouched if backed out before confirmation.
- **Single-Schedule Conflict Protection**: Added a live-state re-check right before final confirmation and a `CONFLICT` screen offering **Edit**, **Cancel**, or **View** if another window already armed a schedule.
- **Friendly Rollover & Review Expiry Handling**: Added `Tomorrow at [Time]` formatting (e.g., `Tomorrow at 03:30 PM`) and automatic next-day rollover with a required second confirmation if an exact clock time expires while waiting on the Review screen.
- **Expanded Automated Test Suite**: Rewrote and expanded unit/integration coverage to 213 `unittest` tests across 9 test modules under `SMART_POWER_DRY_RUN=1` (including `tests/test_logging_utils.py`).

### Changed
- **Flat Non-Recursive TUI State Machine**: Rewrote `SmartPowerApp` around an explicit `Screen` state machine and `PendingScheduleDraft` with step-by-step `Esc` back navigation, in-place editable invalid time input, and automatic return to the Main Menu after cancellation or schedule completion/failure.
- **Accurate Relative Duration Anchoring**: Relative durations are now preserved unanchored across Action Selection and Review, computing the target execution timestamp only at final confirmation.
- **Smooth Zero-Skip Countdown**: Switched the active countdown view to `Live(auto_refresh=False)` with `math.ceil` rounding and second-boundary redraws (~80 ms key polling) so consecutive seconds decrement smoothly without skipping.
- **Cause-Specific Grace Period & Forced Retry**: Updated destructive actions (`Shutdown`, `Restart`) to distinguish application-blocked failures from non-blocking failures (such as permission denial), display the actual failure reason during the 2-minute grace period, perform a forced retry (`/f`) when the grace period ends, and log/record the exact error if the forced retry fails.
- **Version Alignment**: Updated `smart_power.__version__` to `"0.1.1"`.

### Fixed
- **Win32 Process Liveness Detection**: Explicitly imported `ctypes.wintypes` and declared 64-bit `argtypes`/`restype` (`wintypes.HANDLE`) in `storage.process_is_running()`, preventing live background workers from being falsely discarded across TUI restarts.
- **Hidden Background Worker Execution**: Removed conflicting `DETACHED_PROCESS | CREATE_NO_WINDOW` flags in favor of `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP`, redirected stdio to `DEVNULL` (`close_fds=True`), preferred `pythonw.exe` when available, and added `CREATE_NO_WINDOW` to `shutdown.exe` and `taskkill` calls so no console window opens or flashes.
- **Worker Crash Boundary**: Wrapped `worker_main()` in a top-level exception handler that logs full tracebacks and transitions the persisted schedule to `FAILED` instead of leaving it stuck in `ARMED`.
- **Strict Dry-Run Isolation**: Guarded `dry_run_enabled()` before `_enable_shutdown_privilege()` in `Shutdown` and `Restart` actions so simulation mode makes zero OS privilege or power calls.
- **Corrupted State & Transient Lock Resilience**: Hardened `storage.load_state()` and `ActiveSchedule.from_dict()` to safely return `None` on invalid UTF-8 bytes or malformed ISO-8601 timestamps and retry up to 3 times (20 ms backoff) on transient Windows `PermissionError` locks.
- **Clean Top-Level Error Boundary**: Removed `traceback.print_exc()` from `main.py`, writing full tracebacks only to `smart_power.log` while printing clean English error guidance and the log path.
- **Edit & Raw-Terminal Edge Cases**: Reset edit drafts from the live schedule when switching between edit menu branches, automatically exit edit screens back to Main Menu if the original schedule finishes mid-edit, return to Active Countdown if edit-action reaches zero while the original schedule is still live, and raise `KeyboardInterrupt` on raw-mode `Ctrl+C` (`\x03`).

## [0.1.0-alpha.1] - 2026-10-13

### Added
- Initial Windows-first Python TUI utility for scheduling **Shutdown**, **Restart**, **Sleep**, and **Lock** actions.
- Relative duration (`1m`–`24h`) and exact clock time scheduling with automatic next-day rollover.
- Detached background worker synchronized via atomic JSON state at `%LOCALAPPDATA%\SmartPower\state.json`.
- Two-step confirmation prompts for scheduling and cancellation, 2-minute grace period before forced shutdown/restart, overdue wake-from-sleep abort (>15s), and `SMART_POWER_DRY_RUN=1` simulation mode.
