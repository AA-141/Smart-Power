# Implementation Plan: Core Scheduler Bugfixes & Reliability Hardening

**Branch**: `002-scheduler-bugfixes-stability` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-scheduler-bugfixes-stability/spec.md`

## Summary

Resolve 11 verified bugs and reliability gaps in Smart Power (Issues #1–#8, #11, plus #2.1, #12, and #13; excluding resolved #9 and deferred UI redesign #10) while keeping zero new third-party dependencies and full backward compatibility with `state.json` schema v1. Key architectural improvements:
1. Fix Win32 process liveness (`ctypes.wintypes` explicit import + typed 64-bit HANDLE signatures) and harden `load_state()` against invalid UTF-8 and transient Windows replace locks.
2. Spawn the background worker completely invisibly (`CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP`, `DEVNULL` stdio, `pythonw.exe` preference) and add a top-level crash boundary + rotating diagnostic log (`%LOCALAPPDATA%\SmartPower\smart_power.log`) whose path is shown on all TUI error/failure screens.
3. Isolate dry-run mode before any Win32 privilege calls, and update destructive-action failure handling in `worker.py` to distinguish blocked vs. non-blocking causes while granting the 2-minute grace period and forced retry in both cases.
4. Rewrite `SmartPowerApp` into a flat, non-recursive screen state machine supporting step-by-step Back navigation, inline time-input editing, an intermediate Edit menu (`Change time` with free Relative/Exact mode choice, or `Change power action`), single-active-schedule conflict handling, deferred relative-duration anchoring at final confirmation, exact-time expiration rollover on Review with re-confirmation, friendly `Tomorrow at [Time]` notices, and smooth zero-skip second-by-second countdown rendering (`Live(auto_refresh=False)` with `math.ceil` second-change redraws).

## Technical Context

**Language/Version**: Python 3.10+ (verified on Python 3.14.6 on Windows)

**Primary Dependencies**: Python Standard Library (`ctypes`, `ctypes.wintypes`, `subprocess`, `logging`, `logging.handlers`, `json`, `math`, `datetime`, `msvcrt`, `unittest`) + `rich` (existing TUI dependency; zero new external packages)

**Storage**: Atomic local JSON state at `%LOCALAPPDATA%\SmartPower\state.json` (schema v1 preserved) + rotating diagnostic log at `%LOCALAPPDATA%\SmartPower\smart_power.log` (512 KB, 2 backups; home-folder fallback)

**Testing**: `unittest` (`python -m unittest discover tests -v`) with `SMART_POWER_DRY_RUN=1` and isolated temporary state/log paths

**Target Platform**: Microsoft Windows 10/11 desktop (interactive user session)

**Project Type**: Windows desktop TUI utility + invisible background worker process

**Performance Goals**: Zero visually skipped seconds over 120s+ countdown observation; TUI redraws at most 1x/second when second changes; worker idle CPU near 0% (1s sleep intervals)

**Constraints**: Zero new third-party dependencies; 100% English UI and diagnostic logs; zero visible console/CMD windows for background worker or child utilities; zero OS privilege/power calls in dry-run mode; Issues #9 and #10 out of scope

**Scale/Scope**: Single-user desktop utility, single active schedule enforced at a time, 8 core source modules + 1 new stdlib logging helper + existing 8 test modules expanded + 1 new logging test module (`tests/test_logging_utils.py`) to cover all 18 FRs

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Pre-Design Status | Post-Design Status | Verification Notes |
|---|---|---|---|
| **I. Windows-First Python** | PASS | PASS | Uses Win32 `ctypes.wintypes`, `CREATE_NO_WINDOW`, `pythonw.exe`, `shutdown.exe` directly without cross-platform bloat. |
| **II. Strict Separation of Concerns** | PASS | PASS | New `core/logging_utils.py` isolates diagnostic logging; `tui/app.py` handles state-machine navigation; `tui/views.py` stays pure rendering; `worker.py` & `actions/` remain decoupled. |
| **III. Pragmatic Simplicity & YAGNI** | PASS | PASS | Flat `Screen` state machine replaces recursion; hidden background worker avoids heavy tray-icon dependency; stdlib `RotatingFileHandler` avoids logging frameworks. |
| **IV. Dependency Economy** | PASS | PASS | Zero new third-party dependencies added (stdlib + existing `rich` only). |
| **V. Operational Safety & Resilient Error Handling** | PASS | PASS | Crash boundaries in `main.py` and `worker.py`; zero raw tracebacks; single-schedule conflict guard; 2-minute grace period with cause-specific messages before forced retry. |
| **VI. Resource Efficiency & Non-Blocking Idle** | PASS | PASS | Worker sleeps `min(1.0, remaining)`; TUI uses `_read_key(timeout=0.08)` with `auto_refresh=False` redrawing only when displayed second/status changes. |
| **VII. Testability & Incremental Evolution** | PASS | PASS | Strict dry-run isolation (`FR-004`); deterministic unit & integration tests across all 18 FRs with `SMART_POWER_DRY_RUN=1`; `state.json` v1 backward compatibility preserved. |
| **VIII. English UI & Consistent Diagnostics** | PASS | PASS | All UI strings, status badges, error panels, and log entries are clear English; log path displayed in TUI error/failure views. |

**Gate Result**: PASS (0 violations; no Complexity Tracking exemptions needed).

## Project Structure

### Documentation (this feature)

```text
specs/002-scheduler-bugfixes-stability/
├── plan.md                                      # This file (/speckit-plan output)
├── research.md                                  # Phase 0 architectural decisions
├── data-model.md                                # Entities, state machine & log format
├── quickstart.md                                # Automated + manual validation guide
├── contracts/
│   └── navigation-and-worker-contracts.md       # TUI key map, worker, storage & timing contracts
├── checklists/
│   └── requirements.md                          # Spec quality checklist (16/16 passing)
└── tasks.md                                     # Phase 2 output (/speckit-tasks - not created here)
```

### Source Code (repository root)

```text
src/smart_power/
├── __init__.py
├── __main__.py
├── main.py                      # Update: remove traceback.print_exc(), log via logging_utils, print clean English error + log path
├── worker.py                    # Update: top-level crash boundary, cause-specific grace period & forced retry, dry-run failure testability
├── core/
│   ├── __init__.py
│   ├── models.py                # Existing ActiveSchedule (v1 schema preserved)
│   ├── logging_utils.py         # NEW: stdlib RotatingFileHandler at %LOCALAPPDATA%\SmartPower\smart_power.log
│   ├── storage.py               # Update: explicit ctypes.wintypes + typed Win32 handles; catch UnicodeDecodeError + transient PermissionError retry
│   └── timing.py                # Update: add format_clock_time() for "Tomorrow at [Time]"; math.ceil in format_countdown()
├── actions/
│   ├── __init__.py
│   ├── base.py                  # Existing PowerActionHandler & ActionResult
│   ├── registry.py              # Existing action registry
│   └── windows_ops.py           # Update: dry-run check BEFORE _enable_shutdown_privilege(); CREATE_NO_WINDOW on subprocess.run
└── tui/
    ├── __init__.py
    ├── theme.py                 # Existing colors/styles (Issue #10 deferred)
    ├── views.py                 # Update: Edit menu, Edit mode select, Conflict panel, Review rollover notice, cause-specific grace message, log path in error/failure panels
    └── app.py                   # Rewrite: flat Screen state machine + PendingScheduleDraft, invisible worker spawn, zero-skip Live(auto_refresh=False) countdown

tests/
├── helpers.py                   # Shared test helpers (isolated state & log paths)
├── test_actions.py              # Verify zero privilege calls in dry-run + CREATE_NO_WINDOW
├── test_entrypoints.py          # Verify clean English error output + log file creation + zero raw traceback (align direct-script check if needed)
├── test_logging_utils.py        # NEW: Verify rotating diagnostic log path, exception/error formatting, and fallback path
├── test_models.py               # Existing model tests
├── test_storage.py              # Verify ctypes.wintypes liveness on real PIDs + invalid UTF-8 recovery + transient lock tolerance
├── test_timing.py               # Verify format_clock_time() + math.ceil format_countdown()
├── test_tui_app.py              # Verify state machine, Back/Cancel/Edit/Conflict flows, deferred relative anchoring, review rollover, zero-skip redraws, hidden worker flags
├── test_tui_views.py            # Verify Edit menu, Conflict panel, rollover format, grace cause text, log path display
└── test_worker_flow.py          # Verify crash boundary -> FAILED + log, blocked vs non-blocking grace messages + forced retry
```

**Structure Decision**: Preserve the existing single-project `src/smart_power/` layered package layout (`core/`, `actions/`, `tui/`, `worker.py`, `main.py`) and add only one minimal stdlib module (`core/logging_utils.py`) to keep Error & Diagnostic Handling cleanly separated per Constitution Principle II without introducing unnecessary abstractions.

## Complexity Tracking

No Constitution Check violations — no exemptions required.
