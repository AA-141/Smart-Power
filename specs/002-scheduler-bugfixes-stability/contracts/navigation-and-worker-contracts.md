# Interface Contracts: Navigation, Worker, Storage & Logging

**Feature**: `002-scheduler-bugfixes-stability` | **Date**: 2026-12-09

## 1. TUI Navigation & Key Contract (`src/smart_power/tui/app.py`)

| Screen | Keys | Target / Behavior |
|---|---|---|
| `MAIN_MENU` | `UP`/`DOWN`, `ENTER` | Navigate/select: Relative (`TIME_INPUT`), Exact (`TIME_INPUT`), Exit (`EXIT`) |
| `MAIN_MENU` | `Q`, `ESC` | Exit cleanly (`EXIT`, return code `0`) |
| `TIME_INPUT` | Printable chars, `Backspace` | Edit input in place; clear previous inline error on edit |
| `TIME_INPUT` | `ENTER` (invalid) | Stay on `TIME_INPUT`; keep text editable; display inline validation error |
| `TIME_INPUT` | `ENTER` (valid, create) | Store `duration_seconds` (Relative) or `exact_target` (Exact; if rolled over show `Tomorrow at [Time]`) -> `ACTION_SELECT` |
| `TIME_INPUT` | `ENTER` (valid, edit-time) | Store new time keeping existing action -> `REVIEW` |
| `TIME_INPUT` | `ESC` | Create flow -> `MAIN_MENU`; Edit-time flow -> `EDIT_MODE_SELECT` |
| `ACTION_SELECT` | `UP`/`DOWN`, `ENTER` | Store `action` -> `REVIEW` |
| `ACTION_SELECT` | `ESC` | Create flow -> `TIME_INPUT`; Edit-action flow -> `EDIT_MENU` |
| `REVIEW` | `ESC`, `N` | Create flow -> `ACTION_SELECT`; Edit-time -> `TIME_INPUT`; Edit-action -> `ACTION_SELECT` |
| `REVIEW` | `ENTER`, `Y` | 1) If editing and original `editing_schedule_id` is no longer live: abort edit, clear finished state -> `MAIN_MENU`. 2) If Relative: anchor `target = now + duration_seconds`. 3) If Exact (create or edit-time) and `target <= now`: roll `target += 1 day`, show `Tomorrow at [Time]` rollover notice on `REVIEW`, require second confirm. 4) If edit-action and `target <= now` while original schedule is still live: abort stale edit without altering schedule -> `ACTIVE`. 5) If create and live schedule exists: go to `CONFLICT`. 6) If edit: replace existing worker/schedule atomically. 7) Save state, spawn hidden worker -> `ACTIVE`. |
| `CONFLICT` | `E` | Load existing live schedule -> `EDIT_MENU` |
| `CONFLICT` | `C` | Load existing live schedule -> `CONFIRM_CANCEL` |
| `CONFLICT` | `ESC`, `V` | Load existing live schedule -> `ACTIVE` |
| `ACTIVE` | `Q` | Exit TUI (`EXIT`, return code `0`); background worker keeps running |
| `ACTIVE` | `E` | Enter `EDIT_MENU` (existing schedule remains untouched until confirmed) |
| `ACTIVE` | `C`, `ESC` | Enter `CONFIRM_CANCEL` (non-recursive state transition) |
| `ACTIVE` | Schedule ends (`COMPLETED`/`FAILED`/`EXPIRED_SLEEP`/`CANCELLED`) | Show status panel (include `Log file: <path>` on `FAILED`), clear finished state, wait for key -> `MAIN_MENU` |
| `EDIT_MENU` | `UP`/`DOWN`, `ENTER` | `Change time` -> `EDIT_MODE_SELECT`; `Change power action` -> `ACTION_SELECT`; `Back` -> `ACTIVE` |
| `EDIT_MENU` | `ESC` | Return to `ACTIVE` without altering schedule |
| `EDIT_MODE_SELECT` | `UP`/`DOWN`, `ENTER` | `Relative duration` or `Exact clock time` -> `TIME_INPUT` |
| `EDIT_MODE_SELECT` | `ESC` | Return to `EDIT_MENU` |
| Any Edit screen (`EDIT_MENU`, `EDIT_MODE_SELECT`, `TIME_INPUT`, `ACTION_SELECT`, `REVIEW` while editing) | Original `editing_schedule_id` finishes/expires/stops | Abort edit without arming stale draft, clear finished state -> `MAIN_MENU` |
| `CONFIRM_CANCEL` | `Y`, `ENTER` | Abort action, terminate worker, clear state, show confirmation -> `MAIN_MENU` |
| `CONFIRM_CANCEL` | `N`, `ESC` | Return to `ACTIVE` (non-recursive) |
| Any screen | `Ctrl+C` (`KeyboardInterrupt`) | Cleanly exit TUI with return code `0` without disturbing background worker |

## 2. Background Worker Contract (`src/smart_power/worker.py`)

- **Spawn flags (Windows)**:
  - Executable: sibling `pythonw.exe` if it exists, else `sys.executable`.
  - `creationflags`: `subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP` (never `DETACHED_PROCESS | CREATE_NO_WINDOW`).
  - `stdin=subprocess.DEVNULL`, `stdout=subprocess.DEVNULL`, `stderr=subprocess.DEVNULL`, `close_fds=True`.
- **Execution & Grace Period Contract**:
  - Non-destructive (`Sleep`, `Lock`): execute once; set `COMPLETED` or `FAILED` (with `result.message`).
  - Destructive (`Shutdown`, `Restart`):
    - First attempt (`grace_period_granted == False`): call `action.execute(force=False, dry_run=dry_run)`.
      - If `result.success`: set `COMPLETED`, save, exit `0`.
      - If not `result.success`: set `grace_period_granted = True`, `original_target_iso = target_time_iso`, `target_time_iso += 120s`, `status = GRACE_PERIOD`, and set `error_message`:
        - `result.blocked == True`: `"Blocked by running applications. 2-minute grace period granted before forced execution."`
        - `result.blocked == False`: `f"{result.message} 2-minute grace period granted before forced retry."`
    - Second attempt (`grace_period_granted == True`): call `action.execute(force=True, dry_run=dry_run)`.
      - If `result.success`: set `COMPLETED`, save, exit `0`.
      - If not `result.success`: set `FAILED`, `error_message = result.message`, log error to `smart_power.log`, save, exit `5`.
- **Crash Boundary Contract**:
  - Top-level `try/except Exception as exc:` wraps `worker_main()`.
  - Logs full exception to `smart_power.log`, updates schedule to `FAILED` with `error_message = f"Background worker stopped unexpectedly: {exc}"`, persists state, and returns exit code `1`.

## 3. Storage & Logging Contract (`src/smart_power/core/storage.py`, `logging_utils.py`)

- `storage.process_is_running(pid: Optional[int]) -> bool`:
  - Uses explicit `ctypes.wintypes` and typed Win32 signatures (`OpenProcess`, `GetExitCodeProcess`, `CloseHandle`).
  - Returns `True` iff the process exists and exit code equals `STILL_ACTIVE` (`259`).
- `storage.load_state(path: Optional[Path] = None) -> Optional[ActiveSchedule]`:
  - Returns `None` safely on `FileNotFoundError`, `OSError`, `UnicodeDecodeError`, invalid JSON, or invalid payload schema.
  - Retries up to 3 times (20ms backoff) on transient `PermissionError` before returning `None`.
- `logging_utils.default_log_path() -> Path`:
  - Returns `%LOCALAPPDATA%\SmartPower\smart_power.log` (or `~/.smartpower/smart_power.log`).
- `logging_utils.log_exception(context: str, exc: BaseException) -> Path`:
  - Writes formatted timestamp + context + exception + traceback to the rotating log file and returns the log path.
- `logging_utils.log_error(context: str, message: str) -> Path`:
  - Writes formatted error message to the rotating log file and returns the log path.
- `views.error_panel(message: str, log_path: Optional[Path] = None) -> Panel`:
  - Displays the clean English error message and, when `log_path` is provided (or defaulting to `default_log_path()`), displays `Log file: <path>`.

## 4. Timing & Countdown Contract (`src/smart_power/core/timing.py`)

- `timing.format_clock_time(target: datetime) -> str`:
  - Formats clock time cleanly as `03:30 PM` (`%I:%M %p`) for rollover notices (`Tomorrow at 03:30 PM`).
- `timing.format_countdown(total_seconds: float) -> str`:
  - Uses `math.ceil(max(0.0, total_seconds))` so a `25:00` timer begins at `00:25:00` and counts down `... 00:00:02 -> 00:00:01 -> 00:00:00` cleanly without premature truncation.
