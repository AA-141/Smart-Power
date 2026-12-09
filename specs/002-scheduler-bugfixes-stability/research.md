# Phase 0 Research: Core Scheduler Bugfixes & Reliability Hardening

**Feature**: `002-scheduler-bugfixes-stability` | **Date**: 2026-12-09

## 1. Win32 Process Liveness Check (`ctypes.wintypes` & 64-bit Handles)

- **Decision**: Explicitly `import ctypes.wintypes` inside `storage.process_is_running()` and declare explicit `argtypes` and `restype` (`wintypes.HANDLE`, `wintypes.DWORD`, `wintypes.BOOL`) for `kernel32.OpenProcess`, `GetExitCodeProcess`, and `CloseHandle`.
- **Rationale**: In Python, `ctypes.wintypes` is a submodule that is not auto-loaded by `import ctypes`. Previously, `ctypes.wintypes.DWORD()` raised `AttributeError`, which was silently swallowed by `except Exception:` and fell back to `pid_int == os.getpid()`, falsely marking live background workers as dead whenever `rich` had not already imported `wintypes`. Setting `OpenProcess.restype = wintypes.HANDLE` also prevents 64-bit pointer/handle truncation on 64-bit Windows Python 3.14.
- **Alternatives considered**:
  - `psutil`: Rejected — violates Constitution Principle IV (unnecessary third-party dependency).
  - `tasklist /FI "PID eq ..."`: Rejected — spawns a child process, slower, locale-dependent output, and risks console flashing.

## 2. Invisible Windows Background Worker Execution (No CMD Window)

- **Decision**:
  - Spawn the worker on Windows with `creationflags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP` (removing the conflicting `DETACHED_PROCESS` flag) and redirect `stdin=subprocess.DEVNULL`, `stdout=subprocess.DEVNULL`, `stderr=subprocess.DEVNULL`, `close_fds=True`.
  - Prefer `pythonw.exe` located alongside `sys.executable` when present (falling back to `sys.executable` if unavailable, e.g., in minimal virtual environments).
  - Apply `creationflags = subprocess.CREATE_NO_WINDOW` on Windows in `windows_ops._run()` and `app.cancel_schedule()` (`taskkill`) so child OS utilities also never flash a console window.
- **Rationale**: Win32 `CreateProcess` documents `DETACHED_PROCESS` and `CREATE_NO_WINDOW` as mutually exclusive; combining them with unredirected stdio streams caused Windows to allocate a visible console window for `python.exe`. Using `CREATE_NO_WINDOW` + `CREATE_NEW_PROCESS_GROUP` + `DEVNULL` (and `pythonw.exe` when available) keeps the worker 100% invisible on desktop and taskbar while surviving parent terminal closure, with zero new dependencies.
- **Alternatives considered**:
  - Windows System Tray icon (`pystray` + `Pillow`): Rejected for this phase — adds third-party GUI dependencies and is better evaluated during the future UI redesign.
  - Windows Task Scheduler (`schtasks.exe`): Rejected — complicates the 2-minute grace period, introduces elevation friction, and diverges from the existing `state.json` worker model.

## 3. Diagnostic Logging & Clean Error Boundaries

- **Decision**: Introduce a lightweight standard-library module `src/smart_power/core/logging_utils.py` backed by `logging.handlers.RotatingFileHandler` (512 KB max size, 2 backups, UTF-8 encoding) writing structured English entries to `%LOCALAPPDATA%\SmartPower\smart_power.log` (falling back to `~/.smartpower/smart_power.log`). Expose `default_log_path() -> Path` and `log_exception(context: str, exc: BaseException) -> Path`.
- **Rationale**: Centralizes Error & Diagnostic Handling (Constitution Principle II & V), eliminates `traceback.print_exc()` in `main.py` (FR-006), gives `worker.py` a reliable crash recorder (FR-003), and lets every TUI error/failure panel display `Log file: <path>` cleanly.
- **Alternatives considered**:
  - Unbounded append file: Rejected — could grow indefinitely if a recurring error occurs.
  - Windows Event Log: Rejected — requires `pywin32` or extra Win32 boilerplate; a plain local file next to `state.json` is far easier for users to inspect.

## 4. Dry-Run Isolation & Corrupted State Resilience

- **Decision**:
  - Check `dry_run_enabled(dry_run)` as the very first line of `_ShutdownAction.execute()` and `_RestartAction.execute()` before calling `_enable_shutdown_privilege()`.
  - Catch `(FileNotFoundError, OSError, UnicodeDecodeError)` in `storage.load_state()`.
  - Add brief retry tolerance (e.g., 3 attempts spaced 20ms apart) in `storage.load_state()` for transient `PermissionError` during atomic `os.replace()` on Windows so live countdown polling never falsely sees an empty state mid-write.
- **Rationale**: Guarantees 0 OS privilege calls during tests/dry-run (FR-004) and 0 crashes on corrupted/non-UTF-8 files (FR-005).
- **Alternatives considered**:
  - File locking (`msvcrt.locking`): Rejected — unnecessary complexity given atomic temp-file + `os.replace()` plus short retry on `PermissionError`.

## 5. Flat State-Machine TUI Navigation & Edit Menu

- **Decision**: Replace the recursive and scattered control flow in `SmartPowerApp` with a single explicit state-machine loop (`Screen` enum + `PendingScheduleDraft` dataclass).
- **Rationale**: Eliminates stack growth from recursive `active_loop()` calls, fixes all Back/Cancel exit bugs (FR-009, FR-011), supports the intermediate Edit Menu (`Change time` with free Relative/Exact choice, or `Change power action`, FR-010), anchors relative durations only at final confirmation (FR-015), enforces exact-time expiration rollover on Review with re-confirmation (FR-012), and supports single-active-schedule conflict prompts (FR-007, FR-008).
- **Alternatives considered**:
  - Patching the existing nested methods: Rejected — too fragile for Edit Menu, Conflict Screen, and step-by-step Back navigation without introducing new edge-case bugs.
  - Adopting a full TUI framework (`textual`): Rejected — violates Constitution Principle IV (heavy dependency) and is out of scope before the future UI redesign.

## 6. Smooth Second-by-Second Countdown Display (Zero Skipped Seconds)

- **Decision**: Configure `rich.live.Live(..., auto_refresh=False)` and poll input with a short non-blocking timeout (`~0.08s`). Compute displayed whole seconds using `math.ceil(max(0.0, remaining_seconds))` and call `live.update(panel, refresh=True)` only when the displayed second or schedule status changes.
- **Rationale**: Previously, `Live(refresh_per_second=1)` drifted slightly above 1.0s per tick relative to `datetime.now()`, causing periodic whole-second skips (e.g., 42 -> 40). Sampling at ~12 Hz with `auto_refresh=False` guarantees every integer second boundary is observed without skipping, redraws at most once per second (low CPU, no flicker), and shows `00:25:00` cleanly right after confirmation instead of immediately truncating to `00:24:59`.
- **Alternatives considered**:
  - `Live(refresh_per_second=4)` with `int()` truncation: Rejected — redraws 4x per second unnecessarily and still flickers on Windows consoles.

## 7. Cause-Specific Grace Period & Forced Retry

- **Decision**: In `worker.py`, when the first attempt of a destructive action returns `ActionResult(success=False, ...)`, always enter `ScheduleStatus.GRACE_PERIOD` (+120s) regardless of `blocked`, setting a cause-specific `error_message`:
  - Blocked (`first.blocked is True`): `"Blocked by running applications. 2-minute grace period granted before forced execution."`
  - Non-blocking (`first.blocked is False`): `f"{first.message} 2-minute grace period granted before forced retry."`
  Check `if first.success:` uniformly (removing the separate `if dry_run:` bypass that masked simulated failures). Render `schedule.error_message` directly in `views.countdown_panel` during grace period.
- **Rationale**: Directly fulfills FR-013 and FR-014 while making both blocked and non-blocking failure paths deterministically testable under `SMART_POWER_DRY_RUN=1`.
- **Alternatives considered**:
  - Immediate `FAILED` on non-blocking errors: Rejected per user decision — user explicitly requires the 2-minute grace period + forced retry with accurate cause-specific messaging in both cases.
