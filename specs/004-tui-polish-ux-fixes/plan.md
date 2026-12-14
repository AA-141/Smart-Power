# Implementation Plan: TUI Polish, Input Discipline & UX Fixes (`v0.2.1`)

**Branch**: `004-tui-polish-ux-fixes` | **Date**: 2026-12-14 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/004-tui-polish-ux-fixes/spec.md`

## Summary

Deliver targeted polish, keyboard-discipline fixes, and UX refinements for release `0.2.1` strictly inside the existing 5-module `src/smart_power/tui/` architecture (`theme.py`, `components.py`, `composer.py`, `views.py`, `app.py`) plus the version bump in `__init__.py`, leaving `core/`, `actions/`, `worker.py`, and `main.py` 100% untouched (`FR-015`). Key changes: strict `Tab`/`Space`/`Shift+Tab` main-section cycling excluding `SELECTOR` (entered only via `Right`/`Left`) and removing `Up`/`Down` cross-section jumps (`FR-001`–`FR-002`); Win32 `VkKeyScanExW` + Unicode digit normalization so shortcuts and digits work under Persian and other non-Latin keyboard layouts (`FR-003`); smart `Enter` on `Quick` presets (`FR-004`–`FR-005`); 4-digit `Exact` `HHMM` shorthand rejecting ambiguous 3-digit inputs while keeping `Relative` plain minutes unambiguous (`FR-006`–`FR-007`); 2-second skippable `Armed` screen and indefinite keypress wait for post-action status screens (`FR-008`–`FR-009`); vertically balanced frames, removed redundant `Remaining` text and `[power]`/`[safe]` tags (preserving helpful guidance labels), recognizable action icons (`⏻`, `↻`, `☾`, `🔒`) in an aligned 2-cell column, and high-contrast padded selection styling (`FR-010`–`FR-013`); and continuous progress preservation via `created_at_iso` on action-only edits (`FR-014`).

## Technical Context

**Language/Version**: Python 3.10+ (verified on Python 3.14.6 on Windows host)
**Primary Dependencies**: `rich` (existing sole third-party UI library) + Python standard library (`msvcrt`, `ctypes`, `unicodedata`, `dataclasses`, `datetime`, `enum`, `math`, `subprocess`, `time`)
**Storage**: Unchanged — atomic JSON at `%LOCALAPPDATA%\SmartPower\state.json` and rotating log at `%LOCALAPPDATA%\SmartPower\smart_power.log`
**Testing**: Python `unittest` (`SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v`)
**Target Platform**: Microsoft Windows 10/11 (Windows Terminal, PowerShell, CMD)
**Project Type**: Windows desktop TUI utility (two-process TUI + hidden background worker)
**Performance Goals**: Zero skipped seconds, 4 Hz subtle countdown animation, negligible idle CPU, instant key response including early dismiss during 2-second `Armed` screen
**Constraints**: Zero new third-party dependencies; zero new modules needed; pure 7-bit ASCII `.py` source files (`\uXXXX` / `\UXXXXXXXX` escapes for Unicode glyphs with ASCII fallback); 100% English UI; zero changes to `core/`, `actions/`, `worker.py`, `main.py` (`FR-015`)
**Scale/Scope**: Surgical updates across 6 existing source files (`__init__.py` + 5 `tui/` modules) and 5 existing test files in `tests/`

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Pre-Design Status | Post-Design Verification |
|---|---|---|
| I. Windows-First Python Implementation | PASS | Uses native Win32 `user32.VkKeyScanExW` + `GetKeyboardLayoutList` with 64-bit typed `ctypes` signatures for layout-independent shortcuts. |
| II. Modular Separation of Concerns | PASS | Zero changes to `core/`, `actions/`, `worker.py`, `main.py` (`FR-015`). Every `0.2.1` change stays cleanly inside its dedicated `tui/` module (`theme`, `components`, `composer`, `views`, `app`). |
| III. Pragmatic Simplicity & Minimal Abstraction | PASS | No new modules, no new abstractions, direct surgical edits following Ponytail minimal-diff discipline. |
| IV. Dependency Economy & Standard Library Preference | PASS | Zero new third-party dependencies; uses stdlib `unicodedata` + `ctypes` + existing `rich.cells.cell_len`. |
| V. Operational Safety & Resilient Error Handling | PASS | Post-action/failure/cancelled status screens wait indefinitely for user acknowledgment (`FR-009`); `Ctrl+C` exits cleanly everywhere; action-only edit preserves both `target_time_iso` and `created_at_iso`. |
| VI. Resource Efficiency & Non-Blocking Idle Execution | PASS | `_wait_for_keypress()` polls `_read_key(timeout=0.5)` with 20 ms internal sleep (negligible CPU); `Armed` 2s pause uses `_read_key(timeout=2.0)`. |
| VII. Testability & Incremental Evolution | PASS | Pure `normalize_key_char()`, `composer.py`, `components.py`, `views.py`, and `app.py` are all unit- and integration-tested under `SMART_POWER_DRY_RUN=1` with 0 skips. |
| VIII. English User Interface & Consistent Diagnostics | PASS | 100% English labels/hints/errors; pure 7-bit ASCII `.py` source files. |

**Gate Result**: **PASS (0 violations)** — no entries needed in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/004-tui-polish-ux-fixes/
├── spec.md                            # Feature specification (clarified)
├── checklists/
│   └── requirements.md                # Spec quality checklist (16/16 passing)
├── plan.md                            # This file
├── research.md                        # Phase 0 empirical Win32 & icon decisions
├── data-model.md                      # Phase 1 focus cycle, Exact HHMM matrix & tokens
├── contracts/
│   └── tui-v2-1-contracts.md          # Phase 1 strict key, layout & persistence contracts
├── quickstart.md                      # Phase 1 dry-run validation checklist
└── tasks.md                           # Phase 2 output (/speckit-tasks)
```

### Source Code (repository root)

```text
src/smart_power/
├── __init__.py                        # UPDATE: __version__ = "0.2.1"
├── __main__.py                        # UNTOUCHED
├── main.py                            # UNTOUCHED
├── worker.py                          # UNTOUCHED
├── core/                              # UNTOUCHED (FR-015)
├── actions/                           # UNTOUCHED (FR-015)
└── tui/
    ├── __init__.py                    # UNTOUCHED
    ├── theme.py                       # UPDATE: high-contrast selection tokens (FOCUS_BG, ACTIVE_PILL_BG/FG) + recognizable action icons
    ├── components.py                  # UPDATE: vertically balanced screen_frame height, padding=(1, 2), inner_width = card_width - 6, and horizontal+vertical Align.center(body, vertical="middle") for >= 80x24
    ├── composer.py                    # UPDATE: strict Tab/Space cycle (no SELECTOR, no Up/Down jumps), smart Quick Enter, Exact 4-digit HHMM + stepping
    ├── views.py                       # UPDATE: drop redundant Remaining and [power]/[safe] tags (keeping helper labels), high-contrast padded pills/bars, aligned 2-cell icons, Armed 2s hint
    └── app.py                         # UPDATE: normalize_key_char() (Win32 VkKeyScanExW + Persian digits/fallback), 2s skippable Armed, _wait_for_keypress(), preserve created_at_iso on action-only edit, single persistent session-level Live(..., screen=True) across _loop() + clear only on terminal resize

tests/
├── test_entrypoints.py                # UPDATE: assert __version__ == "0.2.1"
├── test_tui_components.py             # UPDATE: verify updated icons, contrast tokens, and >= 22-row vertically balanced frame
├── test_tui_composer.py               # UPDATE: strict focus cycle, no Up/Down section jumps, smart Quick Enter, Exact 4-digit HHMM + 3-digit reject + Relative 1200 preserved
├── test_tui_views.py                  # UPDATE: verify no Remaining duplicate, [power]/[safe] removed while helper labels stay, high-contrast Setup pills, aligned icons, Armed 2s hint
└── test_tui_app.py                    # UPDATE: verify Persian/non-Latin shortcuts & digits, 2s skippable Armed, indefinite post-action keypress wait, continuous progress on action-only edit
```

**Structure Decision**: Zero new modules are required — the 5-file `tui/` split created in `0.2.0` cleanly absorbs every `0.2.1` refinement with surgical diffs while keeping `core/`, `actions/`, `worker.py`, and `main.py` 100% untouched (`FR-015`).

## Complexity Tracking

No Constitution violations — table intentionally omitted.
