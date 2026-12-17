# Tasks: Standalone Windows Executable, Branded README, Streamlined Tests & GitHub CI/CD (`v0.3.0`)

**Input**: Design documents from `/specs/005-standalone-exe-cicd-cleanup/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/packaging-cicd-contracts.md](contracts/packaging-cicd-contracts.md), [quickstart.md](quickstart.md)

**Tests**: Included (TDD-first per project workflow: write failing tests first for behavioral/packaging changes, consolidate `tests/` into 6 lean behavioral modules, and verify under `SMART_POWER_DRY_RUN=1` plus real local `dist/SmartPower.exe` smoke checks).

**Organization**: Tasks are grouped by user story (`US1`–`US4`) in priority order so each increment is independently implementable and testable while leaving `CHANGELOG.md`, `src/smart_power/core/`, `src/smart_power/actions/`, `src/smart_power/worker.py`, and `src/smart_power/tui/{theme,components,composer,views}.py` 100% untouched (`FR-003`, `FR-014`).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (`[US1]`, `[US2]`, `[US3]`, `[US4]`) on user-story phase tasks only
- Exact repository file paths are included in every task description

## Path Conventions

- **Source**: `src/smart_power/` (`__init__.py`, `main.py`, `tui/app.py` only)
- **Assets**: `assets/` (`logo.png`, `smart_power.ico`)
- **Packaging**: `packaging/` (`entrypoint.py`, `requirements-build.txt`, `version_info.txt`, `smart_power.spec`, `build.py`)
- **CI/CD**: `.github/workflows/` (`ci.yml`, `release.yml`)
- **Tests**: `tests/` (`helpers.py` + 6 consolidated modules)
- **Docs**: `README.md` (`CHANGELOG.md` intentionally untouched)

---

## Phase 1: Setup (Baseline, Version Bump & Gitignore)

**Purpose**: Verify the existing `0.2.1` baseline passes, bump version to `0.3.0`, and keep local build environments excluded from Git.

- [x] T001 Run baseline suite `SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v` and confirm `src/smart_power/core/`, `src/smart_power/actions/`, `src/smart_power/worker.py`, `src/smart_power/tui/{theme,components,composer,views}.py`, and `CHANGELOG.md` are clean (`FR-003`, `FR-014`)
- [x] T002 Bump `__version__ = "0.3.0"` in `src/smart_power/__init__.py` and add `.venv-build/` to `.gitignore` (`FR-006`, `FR-014`)

---

## Phase 2: Foundational (Isolated Build Environment & Brand Assets)

**Purpose**: Prepare the isolated local build environment (`.venv-build/`) and relocate/convert the brand logo into `assets/` before packaging, CI/CD, and README work begin.

**⚠️ CRITICAL**: Complete before User Stories 1–3 (`assets/smart_power.ico` is embedded by PyInstaller and `assets/logo.png` is referenced by `README.md`).

- [x] T003 Create isolated local build virtual environment `.venv-build/` (ignored by `.gitignore`) and install build-time tools (`rich`, `pyinstaller`, and one-time `pillow` for `.ico` conversion) without modifying runtime dependencies (`FR-006`)
- [x] T004 Relocate root `Image.png` to `assets/logo.png` (`BrandAsset.logo_png`), generate multi-resolution `assets/smart_power.ico` (`BrandAsset.app_ico` with `16, 32, 48, 64, 128, 256` frames) per `data-model.md` (`Brand Asset Set`), and remove loose root `Image.png` (`FR-002`, `FR-005`)

**Checkpoint**: Version is `0.3.0`, `.venv-build/` is ready, and `assets/logo.png` + `assets/smart_power.ico` exist with zero loose root image files.

---

## Phase 3: User Story 1 - Standalone Branded Windows Executable with Zero Prerequisites (Priority: P1) 🎯 MVP

**Goal**: Package Smart Power into a single standalone Windows executable (`dist/SmartPower.exe`) with embedded icon and PE version info that preserves 100% of `0.2.1` behavior and runs its hidden background worker cleanly without requiring Python on the target machine (`FR-001`–`FR-006`).

**Independent Test**: Run `.\.venv-build\Scripts\python.exe packaging\build.py` and verify `dist/SmartPower.exe --version` prints `Smart Power 0.3.0`, frozen dry-run `--worker` smoke test exits `0` with zero `_MEI` warnings, `dist/SHA256SUMS.txt` matches `dist/SmartPower.exe`, and `tests/test_entrypoints.py` + `tests/test_tui_app.py` pass under `SMART_POWER_DRY_RUN=1`.

### Tests for User Story 1 (TDD — Write FIRST, ensure they FAIL)

- [x] T005 [P] [US1] Add CLI dispatch, startup-error boundary, and brand-asset tests (`--version` prints `Smart Power 0.3.0`, `--dry-run` sets `SMART_POWER_DRY_RUN=1`, `--worker` invokes `worker_main` without importing `tui`, unknown flags exit `2`, frozen interactive startup error pauses while non-interactive returns `1` immediately, `assets/logo.png` and `assets/smart_power.ico` exist, and root `Image.png` does not exist) in `tests/test_entrypoints.py` (`FR-004`, `FR-005`, `FR-006`, `FR-014`)
- [x] T006 [P] [US1] Add unit tests for `_worker_launch_spec()` and process-tree cancellation verifying frozen mode uses `[sys.executable, "--worker", ...]`, sets `PYINSTALLER_RESET_ENVIRONMENT="1"`, uses `Path(sys.executable).resolve().parent` as `cwd` (including paths with spaces and non-ASCII characters), preserves unchanged source-mode worker spawn behavior, and `_stop_schedule()` invokes `["taskkill", "/PID", str(pid), "/T", "/F"]` on Windows in `tests/test_tui_app.py` (`FR-003`, `FR-004`, `FR-006`)

### Implementation for User Story 1

- [x] T007 [US1] Update `main()` in `src/smart_power/main.py` to implement `CliMode.hidden_worker` (intercepting `--worker` before importing `.tui`), `CliMode.version` (`--version`/`-V`), `CliMode.dry_run_tui` (`--dry-run`), `CliMode.interactive_tui`, unknown-flag usage exit `2`, and interactive frozen startup-error pause per `data-model.md` (`CLI & Frozen Dispatch Modes`) and `contracts/packaging-cicd-contracts.md` (`Sec. 1`) (`FR-004`, `FR-006`)
- [x] T008 [US1] Add pure helper `_worker_launch_spec()`, wire it into `SmartPowerApp.spawn_worker()`, and upgrade Windows worker termination in `SmartPowerApp._stop_schedule()` to `["taskkill", "/PID", str(pid), "/T", "/F"]` (process-tree termination for PyInstaller onefile bootloader + child worker) in `src/smart_power/tui/app.py` per `contracts/packaging-cicd-contracts.md` (`Sec. 2`) (`FR-003`, `FR-004`, `FR-006`)
- [x] T009 [P] [US1] Create PyInstaller 6 single-file build configuration files (`packaging/entrypoint.py`, `packaging/requirements-build.txt`, `packaging/version_info.txt`, and `packaging/smart_power.spec` with `collect_submodules("rich._unicode_data")`, `icon="../assets/smart_power.ico"`, `version="version_info.txt"`, `console=True`, `upx=False`) per `contracts/packaging-cicd-contracts.md` (`Sec. 3`) (`FR-001`, `FR-002`, `FR-006`)
- [x] T010 [US1] Create shared local + CI build script `packaging/build.py` that verifies `assets/smart_power.ico`, builds `dist/SmartPower.exe` (`ReleaseBundle.executable`), executes automated `--version` and isolated dry-run `--worker` smoke checks (using a temporary isolated `LOCALAPPDATA` directory + `SMART_POWER_DRY_RUN=1` so the user's real `state.json` is never touched, pre-writing a 1-second `lock` schedule, and asserting exit `0` plus `status == "completed"`), and generates `dist/SHA256SUMS.txt` (`ReleaseBundle.checksums`) per `data-model.md` (`Standalone Release Bundle`) and `contracts/packaging-cicd-contracts.md` (`Sec. 3`) (`FR-001`, `FR-006`, `FR-008`)
- [x] T011 [US1] Run local standalone build via `.\.venv-build\Scripts\python.exe packaging\build.py` and confirm `dist/SmartPower.exe` (`--version` == `Smart Power 0.3.0`, embedded icon & version metadata, frozen dry-run `--worker` smoke test, zero `_MEI` temp-dir warnings) and `dist/SHA256SUMS.txt` succeed (`FR-001`, `FR-002`, `FR-004`, `FR-006`)

**Checkpoint**: User Story 1 (MVP) is complete and verified with a real locally built `dist/SmartPower.exe`.

---

## Phase 4: User Story 2 - Automated GitHub CI/CD Verification & Release Delivery (Priority: P1)

**Goal**: Automate Windows dry-run tests + ASCII hygiene checks on every push/PR to `main`, and automate branded `SmartPower.exe` building, smoke verification, SHA-256 checksums, GitHub Build Provenance Attestation, and Release publishing on `v*` tags plus on-demand `workflow_dispatch` builds (`FR-007`–`FR-009`).

**Independent Test**: Validate `.github/workflows/ci.yml` and `.github/workflows/release.yml` YAML structure, triggers, job dependencies (`needs: verify`), permissions (`contents: write`, `id-token: write`, `attestations: write`), pinned official actions, and shared `packaging/build.py` invocation.

- [x] T012 [P] [US2] Create Windows CI workflow `.github/workflows/ci.yml` triggered on `push` and `pull_request` to `main` (`windows-latest`, Python `3.12`, `actions/checkout@v4`, `actions/setup-python@v5`, `pip install rich`, `SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v`, pure 7-bit ASCII check across `src/`, `tests/`, and `packaging/`) per `contracts/packaging-cicd-contracts.md` (`Sec. 4`) (`FR-007`)
- [x] T013 [P] [US2] Create Windows Release & Manual Build workflow `.github/workflows/release.yml` triggered on `push` tags `v*` and `workflow_dispatch` with `verify` job gating `build-release` job, permissions (`contents: write`, `id-token: write`, `attestations: write`), a tag-vs-version guard on `v*` pushes (`github.ref_name == "v" + __version__`), `python packaging/build.py`, `actions/attest-build-provenance@v4` (`ReleaseBundle.attestation` per `data-model.md`), `actions/upload-artifact@v4`, and tag-only `softprops/action-gh-release@v3` publishing `dist/SmartPower.exe` and `dist/SHA256SUMS.txt` per `contracts/packaging-cicd-contracts.md` (`Sec. 4`) (`FR-008`, `FR-009`)
- [x] T014 [US2] Validate `.github/workflows/ci.yml` and `.github/workflows/release.yml` syntax, trigger/condition expressions, tag-version match check, required permissions, and alignment with `packaging/build.py` (`FR-007`, `FR-008`, `FR-009`)

**Checkpoint**: User Stories 1 and 2 are complete — local and GitHub CI/CD packaging share one verified build pipeline.

---

## Phase 5: User Story 3 - Product-Focused, Welcoming README with Brand Identity (Priority: P2)

**Goal**: Rewrite `README.md` from scratch into a concise, welcoming, branded showcase focused on downloading and running `SmartPower.exe`, clear user capabilities, a compact quick-controls table (`<= 15` rows), a transparent SmartScreen + `SHA256SUMS.txt` note, and a short unobtrusive Developer / Source section at the bottom (`FR-012`, `FR-013`).

**Independent Test**: Verify `README.md` displays `assets/logo.png`, has total line count `<= 104` (`>= 35%` reduction from `160` lines), has `<= 15` keyboard-control table rows, includes the SmartScreen + `SHA256SUMS.txt` note and bottom developer section, and leaves `CHANGELOG.md` untouched.

- [x] T015 [US3] Rewrite `README.md` from scratch (`<= 104` lines, target `~75–90` lines) featuring centered `assets/logo.png`, product identity line, 3-step `SmartPower.exe` download-and-run guide, transparent 2-line Windows SmartScreen + `SHA256SUMS.txt` / GitHub attestation note, concise capability highlights, a single compact Quick Controls table (`<= 15` rows), and a brief Developer / Source section at the bottom (`--dry-run`, source run, test command, local build, `CHANGELOG.md` link) per `contracts/packaging-cicd-contracts.md` (`Sec. 5`) (`FR-012`, `FR-013`)

**Checkpoint**: User Story 3 is complete — `README.md` presents Smart Power cleanly as a standalone Windows product.

---

## Phase 6: User Story 4 - Streamlined, Behavior-Focused & Maintainable Test Suite (Priority: P2)

**Goal**: Consolidate the 11 bloated test files (`236` tests / `3,289` lines) into 6 lean, logical, parameterized behavioral modules (`<= 141` tests and `<= 1,973` lines — `>= 40%` reduction) while preserving 100% coverage of all safety, scheduling, worker, keyboard, UI-layout, and frozen-dispatch invariants with `0` failures, `0` errors, and `0` skips (`FR-010`, `FR-011`, `SC-004`).

**Independent Test**: Run `SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v` and confirm `0` failures/errors/skips, exactly 6 test modules (`test_core.py`, `test_actions_and_worker.py`, `test_composer.py`, `test_views.py`, `test_app_flows.py`, `test_entrypoints.py`) + `helpers.py`, `<= 141` tests, and `<= 1,973` total test lines.

- [x] T016 [P] [US4] Create consolidated `tests/test_core.py` (replacing `test_models.py`, `test_timing.py`, `test_storage.py`, `test_logging_utils.py`) using parameterized `subTest` behavioral contracts covering `ActiveSchedule` v1 schema/validation, relative/exact parsing & rollover & 15s overdue detection, atomic JSON persistence + retry + corrupt recovery + Win32 PID liveness + `prune_stale_state()`, and rotating log path/limits per `data-model.md` (`Behavioral Test Contract Map`) (`FR-010`, `FR-011`)
- [x] T017 [P] [US4] Create consolidated `tests/test_actions_and_worker.py` (replacing `test_actions.py`, `test_worker_flow.py`) covering argument-list `shutdown.exe`/`ctypes` actions, dry-run isolation, registry metadata, worker wait/cancel/overdue abort, 2-minute grace period + `/f` retry, crash safety boundary, and detached dry-run worker process per `data-model.md` (`Behavioral Test Contract Map`) (`FR-010`, `FR-011`)
- [x] T018 [P] [US4] Create streamlined `tests/test_composer.py` (replacing `test_tui_composer.py`) covering strict `Tab`/`Space`/`Shift+Tab` cycle excluding `SELECTOR`, `Right`/`Left` selector entry/exit, `Up`/`Down` no-ops on `TAB_BAR`/`QUICK_PRESETS`, smart `Quick` `Enter`, 4-digit `Exact` `HHMM` + 3-digit reject + stepping + `Relative` `1200`, and localized decimal digit/superscript handling per `data-model.md` (`Behavioral Test Contract Map`) (`FR-010`, `FR-011`)
- [x] T019 [P] [US4] Create consolidated `tests/test_views.py` (replacing `test_tui_components.py`, `test_tui_views.py`) verifying resilient layout and behavioral contracts (`80x24` balanced centered frame, single-line dividers, `<80x24` compact & ASCII fallback, active countdown states with no duplicate `Remaining`, Setup `[power]`/`[safe]` declutter with helper labels & aligned 2-cell icons, and secondary screens) per `data-model.md` (`Behavioral Test Contract Map`) (`FR-010`, `FR-011`)
- [x] T020 [P] [US4] Create streamlined `tests/test_app_flows.py` (replacing `test_tui_app.py`) covering end-to-end create/edit/cancel/conflict flows, continuous `created_at_iso` edit progress, 2s skippable `Armed` + indefinite `_wait_for_keypress()`, persistent session-level `Live(screen=True)` + resize-only `console.clear()`, Persian/non-Latin shortcuts & digits, `_stop_schedule()` Windows `/T /F` process-tree cancellation, and frozen vs. source `_worker_launch_spec()` per `data-model.md` (`Behavioral Test Contract Map`) (`FR-010`, `FR-011`)
- [x] T021 [US4] Streamline `tests/test_entrypoints.py` (covering `--version`, `--dry-run`, `--worker`, error boundary, `__version__ == "0.3.0"`, 100% pure 7-bit ASCII across `src/`/`tests/`/`packaging/`, `assets/` logo/icon & absent root `Image.png`, README constraints, and out-of-scope guard), delete the 10 superseded legacy test files (`tests/test_models.py`, `tests/test_timing.py`, `tests/test_storage.py`, `tests/test_logging_utils.py`, `tests/test_actions.py`, `tests/test_worker_flow.py`, `tests/test_tui_composer.py`, `tests/test_tui_components.py`, `tests/test_tui_views.py`, `tests/test_tui_app.py`), and verify `>= 40%` reduction (`<= 141` tests and `<= 1,973` lines) (`FR-010`, `FR-011`, `SC-004`)

**Checkpoint**: All four user stories (`US1`–`US4`) are implemented and independently verified.

---

## Phase 7: Polish & Final Cross-Cutting Verification

**Purpose**: Confirm the final integrated repository passes every automated, packaging, hygiene, and scope-protection gate from `quickstart.md`.

- [x] T022 Run full verification suite (`SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v`), re-run local standalone build (`.\.venv-build\Scripts\python.exe packaging\build.py`), verify `0` failures/errors/skips, `<= 141` tests & `<= 1,973` test lines, `README.md <= 104` lines (`<= 15` control rows), `100%` pure 7-bit ASCII across `src/`/`tests/`/`packaging/`, and confirm via `git status` / `git diff --name-only` that `CHANGELOG.md`, `src/smart_power/core/*`, `src/smart_power/actions/*`, `src/smart_power/worker.py`, `src/smart_power/tui/{theme,components,composer,views}.py`, `.specify/memory/constitution.md`, and `.bak` files remain untouched (`FR-003`, `FR-014`, `SC-001`–`SC-006`)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — starts immediately (`T001` -> `T002`).
- **Phase 2 (Foundational)**: Depends on Phase 1 (`T003` -> `T004`).
- **Phase 3 (US1 — P1 MVP)**: Depends on Phase 2 (`T005` & `T006` & `T009` in parallel -> `T007` & `T008` -> `T010` -> `T011`).
- **Phase 4 (US2 — P1)**: Depends on Phase 3 (`T010` `packaging/build.py`) (`T012` & `T013` in parallel -> `T014`).
- **Phase 5 (US3 — P2)**: Depends on Phase 2 (`T004` `assets/logo.png`) — can run in parallel with Phase 3/4 (`T015`).
- **Phase 6 (US4 — P2)**: Depends on Phase 3 (`T007`, `T008`) and Phase 5 (`T015` for README hygiene assertion) (`T016`–`T020` in parallel -> `T021`).
- **Phase 7 (Polish)**: Depends on all phases (`T022`).

### User Story Dependencies

- **US1 (P1)**: Independent MVP — delivers branded `dist/SmartPower.exe` with invisible standalone worker and `--dry-run`/`--version` flags.
- **US2 (P1)**: Wraps US1's shared `packaging/build.py` in GitHub Actions CI & Release workflows.
- **US3 (P2)**: Uses `assets/logo.png` from Phase 2; independent of US2 and US4.
- **US4 (P2)**: Consolidates all tests (including US1's new CLI and frozen-dispatch tests) into 6 lean behavioral modules.

### Parallel Opportunities

- **Within US1**: `T005` (`tests/test_entrypoints.py`), `T006` (`tests/test_tui_app.py`), and `T009` (`packaging/` config files) touch completely different files and can run in parallel; `T007` (`main.py`) and `T008` (`tui/app.py`) also touch separate files.
- **Within US2**: `T012` (`.github/workflows/ci.yml`) and `T013` (`.github/workflows/release.yml`) run in parallel.
- **Within US4**: `T016` (`test_core.py`), `T017` (`test_actions_and_worker.py`), `T018` (`test_composer.py`), `T019` (`test_views.py`), and `T020` (`test_app_flows.py`) are 5 completely separate new files that can be authored in parallel before `T021` cleans up legacy test files!

---

## Parallel Example: User Story 4

```text
# Author all 5 consolidated behavioral test modules in parallel:
T016 [P] [US4] tests/test_core.py
T017 [P] [US4] tests/test_actions_and_worker.py
T018 [P] [US4] tests/test_composer.py
T019 [P] [US4] tests/test_views.py
T020 [P] [US4] tests/test_app_flows.py

# Then streamline entrypoints & remove superseded legacy test files:
T021 [US4] Streamline tests/test_entrypoints.py and remove 10 superseded test files
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 (`T001`–`T002`) and Phase 2 (`T003`–`T004`).
2. Complete Phase 3 (`T005`–`T011`) — real locally built `dist/SmartPower.exe` with embedded logo, PE version metadata, invisible standalone worker, and `--dry-run`/`--version`.
3. **STOP and VALIDATE**: Double-click or run `.\dist\SmartPower.exe --dry-run` locally to confirm zero behavior/UI changes.

### Incremental Delivery

1. Phase 1 + Phase 2 (`T001`–`T004`) -> Baseline, version `0.3.0`, isolated `.venv-build/`, `assets/` logo & `.ico`.
2. Phase 3 (`US1`: `T005`–`T011`) -> Standalone `SmartPower.exe` & local build/smoke test (MVP).
3. Phase 4 (`US2`: `T012`–`T014`) -> GitHub Actions CI & tag/manual Release workflows with Build Provenance Attestation.
4. Phase 5 (`US3`: `T015`) -> Branded, concise, product-first `README.md`.
5. Phase 6 (`US4`: `T016`–`T021`) -> Streamlined 6-module test suite (`>= 40%` reduction, 100% invariant coverage).
6. Phase 7 (`T022`) -> Final full test + rebuild + untouched-files gate.

---

## Notes

- Keep all `.py` files across `src/`, `tests/`, and `packaging/` 100% pure 7-bit ASCII (use `\uXXXX`/`\UXXXXXXXX` escapes for Unicode glyphs and Persian test characters).
- Do NOT modify `CHANGELOG.md`, `src/smart_power/core/*`, `src/smart_power/actions/*`, `src/smart_power/worker.py`, `src/smart_power/tui/{theme,components,composer,views}.py`, `.specify/memory/constitution.md`, or `.bak` files.
- Do NOT commit `.venv-build/`, `build/`, or `dist/` (all ignored in `.gitignore`).
- Do NOT run git commit, tag, branch, or push unless explicitly requested by the user.

---

## Phase 8: Convergence

**Purpose**: Remediate all 7 report-only convergence findings (`C1`–`C7`) identified after `T022` without touching `src/smart_power/*`, `README.md`, `CHANGELOG.md`, `.specify/memory/constitution.md`, or `.bak` files.

- [x] T023 [US1] (`C1`) Fix raw-string `fake_exe` path in `tests/test_app_flows.py` to decode real non-ASCII Persian Unicode characters at runtime while staying 100% 7-bit ASCII, and assert `any(ord(ch) > 127 for ch in cwd_f)` per `FR-004`, `FR-011`, `spec.md` Edge Case #1 (`partial`)
- [x] T024 [US4] (`C2`) Restore zero-remaining live-schedule preservation (`KEEP_ACTIVE`) and Review-confirm stale-edit race assertions in `test_stale_edit_aborts_and_zero_target_keeps_live_schedule` in `tests/test_app_flows.py` per `FR-011`, `data-model.md` (`partial`)
- [x] T025 [P] [US4] (`C3`) Restore overdue-wake abort coverage during `GRACE_PERIOD` (`status=ScheduleStatus.GRACE_PERIOD`, `grace_period_granted=True`, `seconds_from_now=-120` -> exit `3` and zero action calls) in `tests/test_actions_and_worker.py` per `FR-011`, `data-model.md` (`partial`)
- [x] T026 [P] [US1] (`C4`) Align smoke-test `state_payload` keys in `packaging/build.py` with `ActiveSchedule.to_dict()` (`version`, `original_target_iso`; remove non-schema `schema_version` and `dry_run`) per `contracts/packaging-cicd-contracts.md` Sec. 3 (`partial`)
- [x] T027 [P] [US2] (`C5`) Replace PowerShell `;` chaining with `&&` and `python -m pip` in `.github/workflows/ci.yml` and `.github/workflows/release.yml` so `pip --upgrade` failures are not masked per `FR-007`, `FR-008` (`partial`)
- [x] T028 [P] [US4] (`C6`) Build the `160x45` large-terminal layout check using `views.home_idle_view(0, now=self.now, console_size=(160, 45))` in `tests/test_views.py` per `FR-011` (`partial`)
- [x] T029 [US4] (`C7`) Restore `Conflict -> E` (edit active schedule) and `Confirm Cancel -> N` (decline cancel keeps schedule armed) assertions in `tests/test_app_flows.py` per `FR-011`, `data-model.md` (`partial`)
- [x] T030 Re-run full verification (`SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v`, `.\.venv-build\Scripts\python.exe packaging\build.py`, workflow YAML syntax check, 7-bit ASCII check, `SC-004` thresholds `<= 141` tests & `<= 1,973` lines, and `git status`/`git diff --name-only` untouched-files check) per `FR-003`, `FR-014`, `SC-001`–`SC-006`
