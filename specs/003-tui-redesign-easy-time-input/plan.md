# Implementation Plan: TUI Redesign & Effortless Time Input (`v0.2.0`)

**Branch**: `003-tui-redesign-easy-time-input` | **Date**: 2026-12-12 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-tui-redesign-easy-time-input/spec.md`

## Summary

Rewrite the Smart Power terminal interface (`src/smart_power/tui/`) for release `0.2.0` into a cohesive, professional, animated TUI while leaving the `0.1.1` scheduling engine, worker, storage, actions, and logging 100% untouched (`FR-025`). The redesign introduces a unified 3-screen hub (`Home` idle/active dashboard <-> tabbed `Setup / Edit` composer -> `Review`), dynamic unitless time entry (`Quick` presets `15m`/`30m`/`1h`/`1h 30m`/`2h` above `Duration`, auto-dimming `min`/`hr` on `H:MM`, auto-dimming `AM`/`PM` on 24-hour `0`/`13`–`23`, hour-only shorthand like `4` -> `4:00`), a living animated countdown dashboard (big block digits, animated progress bar, subtle 4 Hz pulse, final-minute and grace-period visual states), and full-frame black-background rendering on `rich` with zero new third-party dependencies.

## Technical Context

**Language/Version**: Python 3.10+ (verified on Python 3.14.6 on target Windows host)
**Primary Dependencies**: `rich` (existing sole third-party UI dependency) + Python standard library (`msvcrt`, `ctypes`, `dataclasses`, `datetime`, `enum`, `math`, `subprocess`, `time`)
**Storage**: Unchanged — atomic JSON at `%LOCALAPPDATA%\SmartPower\state.json` and rotating log at `%LOCALAPPDATA%\SmartPower\smart_power.log`
**Testing**: Python `unittest` (`SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v`)
**Target Platform**: Microsoft Windows 10/11 (Windows Terminal, PowerShell, CMD)
**Project Type**: Windows desktop TUI utility (two-process TUI + hidden background worker)
**Performance Goals**: Zero skipped seconds on countdown (`math.ceil` + `Live(auto_refresh=False)`), subtle 4 Hz (250 ms) animation tick, negligible idle CPU, instant key response (`20 ms` `msvcrt.kbhit()` poll inside `50 ms` read window)
**Constraints**: Zero new third-party dependencies; pure 7-bit ASCII Python source files (`\uXXXX` escapes for runtime Unicode glyphs with automatic ASCII console fallback); minimum `80x24` full layout + compact fallback below `80x24`; 100% English UI; zero changes to `core/`, `actions/`, `worker.py`, `main.py`
**Scale/Scope**: 5 modules in `src/smart_power/tui/` (3 upgraded/rewritten + 2 new), 1 version bump in `__init__.py`, plus updated/new TUI unit & integration tests in `tests/`

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Pre-Design Status | Post-Design Verification |
|---|---|---|
| I. Windows-First Python Implementation | PASS | Pure Python + Windows `msvcrt` + `ctypes` `GetKeyState` for `Shift+Tab`; no cross-platform bloat. |
| II. Modular Separation of Concerns | PASS | Core (`core/`, `actions/`, `worker.py`) is 100% untouched (`FR-025`). TUI cleanly separates pure composer logic (`composer.py`), reusable visual primitives (`components.py`), screen views (`views.py`), theme (`theme.py`), and state-machine controller (`app.py`). |
| III. Pragmatic Simplicity & Minimal Abstraction | PASS | Flat 6-screen enum (`HOME`, `SETUP`, `REVIEW`, `CONFLICT`, `CONFIRM_CANCEL`, `EXIT`); pure functions/dataclasses; no abstract widget framework or inheritance hierarchy. |
| IV. Dependency Economy & Standard Library Preference | PASS | Zero new third-party packages; uses existing `rich` + stdlib only (custom lightweight block digits & animations in `components.py`). |
| V. Operational Safety & Resilient Error Handling | PASS | Preserves `Review` confirmation, rollover re-confirmation, two-window `CONFLICT`, edit-expiration safety, `Ctrl+C` raw-mode guard, and `Log file: <path>` on all error/failure views. |
| VI. Resource Efficiency & Non-Blocking Idle Execution | PASS | 4 Hz (250 ms) throttled redraws only when second/frame/key changes; 20 ms sleep inside `_read_key()`; no busy-wait loops. |
| VII. Testability & Incremental Evolution | PASS | Pure `composer.py` enables fast deterministic unit tests for every input/focus/edit edge case; all 0.1.1 behavioral invariants verified under `SMART_POWER_DRY_RUN=1`; `test_screens_paint_the_black_background` un-skipped. |
| VIII. English User Interface & Consistent Diagnostics | PASS | 100% clear English labels, hints, previews, and errors; pure ASCII source files. |

**Gate Result**: **PASS (0 violations)** — no entries needed in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/003-tui-redesign-easy-time-input/
├── spec.md                            # Feature specification (clarified)
├── checklists/
│   └── requirements.md                # Spec quality checklist (16/16 passing)
├── plan.md                            # This file
├── research.md                        # Phase 0 technical decisions
├── data-model.md                      # Phase 1 TUI entities & validation matrix
├── contracts/
│   └── tui-v2-contracts.md            # Phase 1 navigation, key & module contracts
├── quickstart.md                      # Phase 1 validation walkthrough
└── tasks.md                           # Phase 2 output (/speckit-tasks)
```

### Source Code (repository root)

```text
src/smart_power/
├── __init__.py                        # UPDATE: __version__ = "0.2.0"
├── __main__.py                        # UNTOUCHED
├── main.py                            # UNTOUCHED
├── worker.py                          # UNTOUCHED
├── core/                              # UNTOUCHED (models.py, storage.py, timing.py, logging_utils.py)
├── actions/                           # UNTOUCHED (base.py, registry.py, windows_ops.py)
└── tui/
    ├── __init__.py                    # UNTOUCHED
    ├── theme.py                       # UPGRADE: keep 10 palette colors + derived tints + Unicode/ASCII glyph tables
    ├── composer.py                    # NEW: pure Setup/Edit draft state, Quick presets, dynamic time parser & key handler
    ├── components.py                  # NEW: screen_frame (80x24 + compact fallback), big_digits, progress_bar, pulse_indicator
    ├── views.py                       # REWRITE: unified Home (idle/active), Setup, Review, Conflict, Confirm, Arming Cue, Status/Error views
    └── app.py                         # REWRITE: flat 6-screen hub controller, flicker-free Live loop, Tab/Space/Shift+Tab/M keys

tests/
├── helpers.py                         # UNTOUCHED / minor helper reuse if needed
├── test_actions.py                    # UNTOUCHED
├── test_entrypoints.py                # UPDATE: assert __version__ == "0.2.0"
├── test_logging_utils.py              # UNTOUCHED
├── test_models.py                     # UNTOUCHED
├── test_storage.py                    # UNTOUCHED
├── test_timing.py                     # UNTOUCHED
├── test_worker_flow.py                # UNTOUCHED
├── test_tui_composer.py               # NEW: unit tests for dynamic Relative/Exact parsing, presets, focus, time_modified
├── test_tui_components.py             # NEW: unit tests for big_digits, progress_bar, pulse_indicator, 80x24 & compact fallback
├── test_tui_views.py                  # REWRITE: tests for all v0.2.0 views, black background (un-skipped), ASCII fallback, log path
└── test_tui_app.py                    # UPDATE/REWRITE: end-to-end 3-screen hub, create/edit/conflict/cancel/rollover/live-review tests
```

**Structure Decision**: Keep all non-TUI modules (`core/`, `actions/`, `worker.py`, `main.py`) completely untouched per `FR-025`, and split the rewritten `tui/` package into 5 focused, single-responsibility modules (`theme.py`, `composer.py`, `components.py`, `views.py`, `app.py`) instead of bloating `app.py` and `views.py` into 1,000+ line monoliths.

## Complexity Tracking

No Constitution violations — table intentionally omitted.
