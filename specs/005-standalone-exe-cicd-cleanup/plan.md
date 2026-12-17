# Implementation Plan: Standalone Windows Executable, Branded README, Streamlined Tests & GitHub CI/CD (`v0.3.0`)

**Branch**: `005-standalone-exe-cicd-cleanup` | **Date**: 2026-12-17 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/005-standalone-exe-cicd-cleanup/spec.md`

## Summary

Deliver release `0.3.0` with zero changes to Smart Power's existing `0.2.1` user-facing features or visual design (`FR-003`, `FR-014`): (1) relocate root `Image.png` into `assets/logo.png` and generate multi-resolution `assets/smart_power.ico` (`FR-002`, `FR-005`); (2) add minimal standalone CLI/worker plumbing (`--worker`, `--dry-run`, `--version`, interactive frozen startup error pause in `main.py`, plus `PYINSTALLER_RESET_ENVIRONMENT=1` + executable-dir `cwd` frozen worker spawning in `tui/app.py`) and a shared PyInstaller 6 `--onefile` build definition under `packaging/` (`FR-001`–`FR-006`); (3) add GitHub Actions workflows for Windows CI (`ci.yml`) and tag/manual release publishing with `SHA256SUMS.txt` and `actions/attest-build-provenance@v4` (`release.yml`) (`FR-007`–`FR-009`); (4) consolidate `tests/` from 11 bloated files (`236` tests / `3,289` lines) into 6 lean, behavior-focused modules (`>= 40%` reduction, 100% invariant coverage) (`FR-010`, `FR-011`); and (5) rewrite `README.md` into a concise, branded, user-first showcase (`FR-012`, `FR-013`), while leaving `CHANGELOG.md`, `core/`, `actions/`, `worker.py`, and `tui/{theme,components,composer,views}.py` untouched.

## Technical Context

**Language/Version**: Python 3.10+ (local Windows host: Python 3.14.6; GitHub Actions `windows-latest`: Python 3.12)
**Primary Dependencies**: Runtime: `rich` ONLY (unchanged). Build-time only (`packaging/requirements-build.txt`): `pyinstaller>=6.10` (plus one-time Pillow in `.venv-build` to generate committed `assets/smart_power.ico`)
**Storage**: Unchanged — atomic JSON at `%LOCALAPPDATA%\SmartPower\state.json` and rotating log at `%LOCALAPPDATA%\SmartPower\smart_power.log`
**Testing**: Python `unittest` (`SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v`) + frozen `dist/SmartPower.exe` smoke checks
**Target Platform**: Microsoft Windows 10/11 x64 (standalone single-file `SmartPower.exe` with zero prerequisites + source mode for development)
**Project Type**: Windows desktop TUI utility (two-process TUI + hidden background worker)
**Performance Goals**: Standalone `.exe` launch `< 5s`; CI feedback `< 1 min`; zero `_MEI` temp-directory lock warnings on exit; minimal worker RAM via `--worker` pre-TUI dispatch
**Constraints**: Zero new runtime dependencies; pure 7-bit ASCII across all `.py` files (`src/`, `tests/`, `packaging/`); 100% English UI & docs; zero changes to `core/`, `actions/`, `worker.py`, `tui/{theme,components,composer,views}.py`, `CHANGELOG.md`, `constitution.md`, or `.bak` files; `.venv-build/`, `build/`, `dist/` stay untracked in `.gitignore`
**Scale/Scope**: Minimal surgical updates to 3 source files (`__init__.py`, `main.py`, `tui/app.py`), new `assets/`, `packaging/`, `.github/workflows/`, rewritten `README.md`, and consolidated 6-file `tests/` suite

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Pre-Design Status | Post-Design Verification |
|---|---|---|
| I. Windows-First Python Implementation | PASS | Native Windows `SmartPower.exe` with embedded `.ico` & PE version info, `CREATE_NO_WINDOW` hidden worker, and `windows-latest` CI/CD. |
| II. Modular Separation of Concerns | PASS | `core/`, `actions/`, `worker.py`, and `tui/{theme,components,composer,views}.py` remain 100% untouched. Packaging files live cleanly in `packaging/`, brand assets in `assets/`, CI/CD in `.github/workflows/`. |
| III. Pragmatic Simplicity & Minimal Abstraction | PASS | PyInstaller `--onefile` with one declarative `.spec` and thin `build.py` (no C-compiler toolchain); test suite cut by ~50% into 6 clear behavioral modules. |
| IV. Dependency Economy & Standard Library Preference | PASS | Zero new runtime dependencies (`rich` remains sole runtime dependency). PyInstaller is strictly a build-time tool in `packaging/requirements-build.txt` (isolated `.venv-build` / CI). |
| V. Operational Safety & Resilient Error Handling | PASS | Dry-run honored via `SMART_POWER_DRY_RUN=1` and `--dry-run`; interactive startup error pause prevents lost errors on double-click; CI blocks broken releases; `SHA256SUMS.txt` + GitHub Attestation verify release integrity. |
| VI. Resource Efficiency & Non-Blocking Idle Execution | PASS | `main.py` intercepts `--worker` BEFORE importing `tui`/`rich` so the frozen background worker keeps minimal footprint; `PYINSTALLER_RESET_ENVIRONMENT=1` guarantees clean `_MEI` cleanup. |
| VII. Testability & Incremental Evolution | PASS | Streamlined 6-module suite tests 100% of core safety/timing/storage/worker/TUI/frozen-dispatch contracts (`0` skips), plus real local + CI `.exe` smoke checks. |
| VIII. English User Interface & Consistent Diagnostics | PASS | 100% English `README.md`, CLI usage, PE metadata, and pure 7-bit ASCII `.py` files. |

**Gate Result**: **PASS (0 violations)** — no entries needed in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/005-standalone-exe-cicd-cleanup/
├── spec.md                            # Feature specification (clarified)
├── checklists/
│   └── requirements.md                # Spec quality checklist (16/16 passing)
├── plan.md                            # This file
├── research.md                        # Phase 0 PyInstaller 6, icon, GitHub Actions & test decisions
├── data-model.md                      # Phase 1 asset, release bundle, CLI mode & test map
├── contracts/
│   └── packaging-cicd-contracts.md    # Phase 1 frozen dispatch, build, CI/CD & README contracts
├── quickstart.md                      # Phase 1 local build, dry-run & CI validation guide
└── tasks.md                           # Phase 2 output (/speckit-tasks)
```

### Repository & Source Code Layout

```text
.github/workflows/
├── ci.yml                             # NEW: Windows push/PR dry-run tests + ASCII hygiene
└── release.yml                        # NEW: v* tag & workflow_dispatch build, smoke test, attest & release

assets/
├── logo.png                           # MOVED from root Image.png (root Image.png removed)
└── smart_power.ico                    # NEW: Multi-resolution Windows icon (16..256 px)

packaging/
├── entrypoint.py                      # NEW: PyInstaller bootstrap calling smart_power.main.main()
├── smart_power.spec                   # NEW: Single-file SmartPower.exe spec (icon, version, rich._unicode_data, upx=False)
├── version_info.txt                   # NEW: Windows PE Version Info (0.3.0.0, Smart Power)
├── requirements-build.txt             # NEW: Build-only deps (rich, pyinstaller)
└── build.py                           # NEW: Shared local + CI build, smoke-check & SHA256SUMS generator

src/smart_power/
├── __init__.py                        # UPDATE: __version__ = "0.3.0"
├── __main__.py                        # UNTOUCHED
├── main.py                            # UPDATE: --worker pre-TUI dispatch, --dry-run, --version, interactive frozen startup error pause
├── worker.py                          # UNTOUCHED
├── core/                              # UNTOUCHED
├── actions/                           # UNTOUCHED
└── tui/
    ├── __init__.py                    # UNTOUCHED
    ├── theme.py                       # UNTOUCHED
    ├── components.py                  # UNTOUCHED
    ├── composer.py                    # UNTOUCHED
    ├── views.py                       # UNTOUCHED
    └── app.py                         # UPDATE: _worker_launch_spec() frozen self-dispatch (PYINSTALLER_RESET_ENVIRONMENT=1, exe-dir cwd) + _stop_schedule() Windows taskkill /T /F

tests/
├── helpers.py                         # KEEP (shared test fixture helpers)
├── test_core.py                       # NEW (replaces test_models, test_timing, test_storage, test_logging_utils)
├── test_actions_and_worker.py         # NEW (replaces test_actions, test_worker_flow)
├── test_composer.py                   # NEW (replaces test_tui_composer)
├── test_views.py                      # NEW (replaces test_tui_components, test_tui_views)
├── test_app_flows.py                  # NEW (replaces test_tui_app + frozen spawn_worker tests)
└── test_entrypoints.py                # UPDATE (CLI flags, version 0.3.0, ASCII & assets/ hygiene)

.gitignore                             # UPDATE: add .venv-build/ (build/ & dist/ already ignored)
README.md                              # REWRITE: concise, branded, user-first showcase (<= 104 lines, <= 15 control rows)
CHANGELOG.md                           # UNTOUCHED (per user decision)
```

**Structure Decision**: Packaging, assets, and CI/CD live in clean top-level directories (`assets/`, `packaging/`, `.github/workflows/`) with zero new runtime modules inside `src/smart_power/`. Only `src/smart_power/__init__.py`, `main.py`, and `tui/app.py` receive minimal surgical updates for standalone execution, while `tests/` consolidates cleanly from 11 files into 6 behavioral modules.

## Complexity Tracking

No Constitution violations — table intentionally omitted.
