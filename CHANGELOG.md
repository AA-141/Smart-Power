# Changelog

All notable changes to Smart Power are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-12-17

### Added
- **Standalone Windows Executable (`SmartPower.exe`)**: Single-file PyInstaller 6 build (`packaging/smart_power.spec`, `packaging/build.py`) with embedded multi-resolution icon (`assets/smart_power.ico`), PE version metadata (`0.3.0.0`), isolated dry-run smoke checks, and `SHA256SUMS.txt` generation—requiring zero pre-installed Python or packages.
- **CLI Flags & Frozen Worker Dispatch (`src/smart_power/main.py`, `src/smart_power/tui/app.py`)**: Added `--dry-run`, `--version`/`-V`, internal `--worker` dispatch (loaded before `tui`/`rich`), interactive startup-error pause when frozen, and `PYINSTALLER_RESET_ENVIRONMENT=1` self-dispatch for invisible background execution.
- **GitHub Actions CI/CD (`.github/workflows/`)**: Added Windows CI (`ci.yml`) for dry-run tests and 7-bit ASCII checks on `push`/`PR` to `main`, plus automated release builds (`release.yml`) on `v*` tags and `workflow_dispatch` with tag-version verification, `SHA256SUMS.txt`, and GitHub Build Provenance Attestation.
- **Brand Assets (`assets/`)**: Relocated root `Image.png` to `assets/logo.png` and generated 6-size `assets/smart_power.ico` (`16`–`256` px).

### Changed
- **Product-Focused `README.md`**: Rewrote `README.md` into a concise, branded showcase (`66` lines) with a 3-step `SmartPower.exe` Quick Start, SmartScreen + `SHA256SUMS.txt` verification note, compact 12-row Quick Controls table, and a brief Developer section.
- **Streamlined Test Suite (`tests/`)**: Consolidated 11 legacy test files (`236` tests / `3,289` lines) into 6 focused behavioral modules (`44` tests / `1,656` lines) preserving full safety, timing, worker, TUI, and frozen-dispatch coverage under `SMART_POWER_DRY_RUN=1`.
- **Windows Worker Tree Cancellation (`src/smart_power/tui/app.py`)**: Upgraded Windows worker termination in `_stop_schedule()` to `taskkill /PID <pid> /T /F` so both the PyInstaller onefile bootloader and child worker exit cleanly on cancel.
- **Core Invariance & Version Bump**: Preserved 100% of `0.2.1` runtime behavior and UI (`core/`, `actions/`, `worker.py`, and `tui/{theme,components,composer,views}.py` untouched) and bumped `smart_power.__version__` to `"0.3.0"`.

## [0.2.1] - 2026-12-14

### Added
- **Non-English Keyboard Layout & Persian Input Support (`src/smart_power/tui/app.py`)**: Added `normalize_key_char()` using Unicode digit normalization (`unicodedata.digit`), 64-bit Win32 `VkKeyScanExW` physical-key lookup, and a Persian keyboard fallback map so localized digits (`0`-`9`) and single-letter shortcuts (`N`, `E`, `C`, `Q`, `M`, `Y`, `V`) work seamlessly without switching Windows keyboard language.
- **Exact Mode 4-Digit `HHMM` Shorthand (`src/smart_power/tui/composer.py`)**: Added colonless 4-digit clock input on the `Exact` tab (`1234` -> `12:34`, `1630` -> `16:30`, `0030` -> `00:30`) with automatic 12h/24h detection, `Up`/`Down` minute stepping (`1234` -> `12:35`), colonless 4-digit length limit, and clear inline guidance for 3-digit inputs (`143`).
- **Indefinite Status Wait (`src/smart_power/tui/app.py`)**: Added `_wait_for_keypress()` so post-action status screens (`CANCELLED`, `SCHEDULE FINISHED`, `SCHEDULE ENDED`, worker-start errors, and unexpected error panels) stay readable indefinitely until the user presses any key (with clean `Ctrl+C` exit).

### Changed
- **Strict Section Navigation (`src/smart_power/tui/composer.py`)**: Removed `SELECTOR` from the `Tab`/`Space`/`Shift+Tab` focus cycle (reserving `Right`/`Left` for the side `min`/`hr` and `AM`/`PM` selector) and kept `Up`/`Down` from jumping sections while on `TAB_BAR` or `QUICK_PRESETS`.
- **Smart `Quick` Preset Highlight & `Enter` (`src/smart_power/tui/composer.py`, `src/smart_power/tui/views.py`)**: Cleared active `Quick` preset highlights whenever `Duration` is empty or custom; pressing `Enter` on `Quick` now applies the highlighted preset when `Duration` is empty and preserves a non-empty custom duration before proceeding to `Review`.
- **Skippable 2-Second Arming Cue (`src/smart_power/tui/app.py`, `src/smart_power/tui/views.py`)**: Extended `arming_cue_seconds` from `0.6s` to `2.0s` and replaced blocking sleep with `_read_key(timeout=2.0)` so users can read `SCHEDULE ARMED` comfortably or press any key to jump immediately to the live countdown.
- **Spacious Framed Card & High-Contrast Focus (`src/smart_power/tui/components.py`, `src/smart_power/tui/theme.py`, `src/smart_power/tui/views.py`)**: Upgraded `screen_frame()` to a balanced `22`–`28` row card (`padding=(1, 2)`, horizontal and vertical body centering, exact `card_width - 6` dividers), raised `FOCUS_BG` to `#1d4ed8`, introduced `ACTIVE_PILL_BG` (`#38bdf8`) / `ACTIVE_PILL_FG` (`#000000`), upgraded Unicode action icons (`\u23fb`, `\u21bb`, `\u263e`, `\U0001f512`) with aligned 2-cell columns, removed redundant `Remaining` text on active `Home`, and removed `[power]`/`[safe]` tags on `Setup / Edit` while keeping all helper labels intact.
- **Core Engine Invariance & Version Bump**: Left `core/`, `actions/`, `worker.py`, and `main.py` 100% untouched (`FR-015`), added zero new third-party dependencies, and bumped `smart_power.__version__` to `"0.2.1"`.

### Fixed
- **Flicker-Free Session Alternate Screen (`src/smart_power/tui/app.py`)**: Replaced per-screen `Live(..., screen=False)` loops with a single persistent `Live(..., auto_refresh=False, screen=True)` session in `_loop()` so every screen overwrites in place via `Control.home()` without `ERASE_IN_LINE` lower-half flicker or screen-transition flashes, clearing only once on terminal resize and restoring the terminal cleanly on exit (`Q` / `Ctrl+C`).
- **Interior Horizontal & Vertical Centering (`src/smart_power/tui/components.py`, `src/smart_power/tui/views.py`)**: Fixed flush-left interior alignment by using `Align.center(..., vertical="middle")` in `screen_frame()` and `justify="center"` for message rows in `confirm_cancel_view()` and `status_view()`.
- **Direct Localized Digit Normalization (`src/smart_power/tui/composer.py`)**: Normalized localized decimal digits (`0`-`9`) via `unicodedata.decimal()` inside `handle_composer_key()` so direct callers store pure ASCII digits and non-decimal superscript characters are safely ignored.
- **Continuous Progress Bar on Action-Only Edit (`src/smart_power/tui/app.py`)**: Preserved the existing schedule's `created_at_iso` when editing only the power action (`time_modified=False`) so the countdown progress bar continues smoothly from its current percentage instead of resetting to `0%`, while time edits still reset cleanly to `0%`.

## [0.2.0] - 2026-12-13

### Added
- **Effortless Dynamic Time Composer (`src/smart_power/tui/composer.py`)**: Unitless time entry supporting `Quick` presets (`15m`, `30m`, `1h`, `1h 30m`, `2h`) above `Duration`, direct digit typing from `Quick`, plain relative numbers with an adjacent `min`/`hr` selector, `H:MM` relative durations that automatically dim the unit selector (requiring two minute digits after `:`), hour-only exact shorthand (`4` -> `4:00`, `16` -> `16:00`), automatic 12h (`1`–`12` with nearest-future `AM`/`PM`) vs. 24h (`0`, `13`–`23`, auto-dimming `AM`/`PM`), smart `Up`/`Down` stepping (initializing empty fields to `1 min` or next upcoming whole hour and toggling `AM`/`PM` across `11:59 <-> 12:00`), and live schedule preview.
- **Reusable TUI Visual Primitives (`src/smart_power/tui/components.py`)**: Shared `screen_frame()` with header (brand, version `0.2.0`, live clock) and context-specific footer, responsive `80x24` full layout, centered scaling on large terminals (`160x45`), readable compact fallback below `80x24`, 3-line half-block `big_digits()`, animated `progress_bar()`, subtle 4 Hz `pulse_indicator()`, and `CountdownVisualState` (`NORMAL`, `FINAL_MINUTE`, `GRACE_PERIOD`).
- **Theme Tints & Automatic ASCII Fallback (`src/smart_power/tui/theme.py`)**: Preserved all 10 existing palette colors while adding derived tints (`SURFACE_BG`, `BORDER_DIM`, `FOCUS_BG`, `MUTED_TEXT`), paired Unicode/ASCII glyph tables (pure 7-bit ASCII source via `\uXXXX` escapes), and `supports_unicode()` console detection.
- **Brief Arming Cue**: Added a short (`< 1s`) visual confirmation cue (`arming_cue_view`) after arming a schedule before entering the live countdown dashboard.
- **Expanded TUI Test Coverage**: Added `tests/test_tui_components.py` and `tests/test_tui_composer.py` and updated `tests/test_tui_views.py` and `tests/test_tui_app.py` to 220 passing `unittest` tests (`0` failures, `0` errors, `0` skipped) under `SMART_POWER_DRY_RUN=1`.

### Changed
- **Unified 3-Screen Hub (`src/smart_power/tui/app.py`, `src/smart_power/tui/views.py`)**: Replaced the 10-screen `0.1.1` flow with a flat 6-screen hub (`HOME`, `SETUP`, `REVIEW`, `CONFLICT`, `CONFIRM_CANCEL`, `EXIT`) uniting Idle/Active `Home` dashboards and merging time + power action selection into a single tabbed `Setup / Edit` screen (`Relative` | `Exact`).
- **Streamlined Keyboard Controls**: Removed auto-advance completely; added `Tab`/`Space` (next section), `Shift+Tab` (previous section via Win32 `GetKeyState(VK_SHIFT)` and `\x1b[Z`), `M` (mode tab switch), `Left`/`Right` between input and active selector, and `Enter` from any valid `Setup / Edit` section straight to `Review`.
- **Unified Edit with Zero Time Shift**: Editing pre-populates current time and action; modifying only the power action keeps `time_modified=False`, ticks live on `Review`, and preserves the exact original target time on confirmation while keeping all `0.1.1` edit-expiration, rollover re-confirmation, and two-window conflict rules intact.
- **Flicker-Free In-Place Rendering**: Updated Idle `HOME`, Active `HOME` (4 Hz animation + zero-skip `math.ceil` seconds), `SETUP`, and `REVIEW` to render in place via `Live(auto_refresh=False)` instead of repeating `console.clear()` on every keypress or tick.
- **Core Engine Invariance & Version Bump**: Left `core/`, `actions/`, `worker.py`, and `main.py` 100% untouched (`FR-025`), added zero new third-party dependencies, and bumped `smart_power.__version__` to `"0.2.0"`.

### Fixed
- **Full-Frame Black Background (Issue #10)**: Painted pure `#000000` background consistently across every screen via `screen_frame()`, un-skipping and passing `test_screens_paint_the_black_background`.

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
