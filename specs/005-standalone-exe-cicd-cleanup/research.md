# Phase 0 Research: Standalone Windows Executable, Branded README, Streamlined Tests & GitHub CI/CD (`v0.3.0`)

**Feature**: `005-standalone-exe-cicd-cleanup` | **Date**: 2026-12-17

## 1. Windows Standalone Executable Packaging (`FR-001`, `FR-002`, `FR-004`, `FR-006`)

- **Decision**: Package `SmartPower.exe` with **PyInstaller 6.x** in `--onefile` console mode driven by a single declarative spec file (`packaging/smart_power.spec`) and a thin cross-environment helper (`packaging/build.py`), with pinned build-only dependencies in `packaging/requirements-build.txt` (`rich`, `pyinstaller`).
- **Rationale**:
  - Produces a single portable `dist/SmartPower.exe` with zero Python/package prerequisites on target Windows 10/11 machines.
  - Builds in ~25–35 seconds on GitHub `windows-latest` runners and locally with zero C compiler setup (unlike Nuitka).
  - Natively embeds both a multi-resolution `.ico` (`assets/smart_power.ico`) and Windows PE Version Info metadata (`packaging/version_info.txt`) so Windows File Explorer, taskbar, and Details tab show `Smart Power` and `0.3.0`.
  - Keeps runtime dependencies strictly unchanged (Constitution IV): `pyinstaller` is strictly a build-time tool installed only in an isolated `.venv-build` locally (gitignored) and ephemeral GitHub Actions runners.
- **Critical Frozen Runtime Traps Resolved**:
  1. **Outliving Background Worker & `_MEI` Temp Folder Cleanup**: In PyInstaller 6 `--onefile`, a frozen process extracts to `%TEMP%\_MEIxxxxxx` and deletes it on exit. If `SmartPower.exe` spawns a detached background worker that outlives the TUI (`Q`), inheriting the parent's PyInstaller environment or setting `cwd` inside `_MEIxxxxxx` would crash the child or trigger Windows "Failed to remove temporary directory" warnings.
     - **Verified Fix**: When `getattr(sys, "frozen", False)` is true, `spawn_worker()` launches `[sys.executable, "--worker", "--schedule-id", ..., "--action", ..., "--target", ..., "--mode", ...]`, sets `env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"` (documented PyInstaller 6 top-level reset flag so the worker unpacks its own independent `_MEI` directory), removes any `_MEI` `PYTHONPATH` injection, sets `cwd = str(Path(sys.executable).resolve().parent)` (supports spaces and non-ASCII paths), and retains `creationflags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP` + `DEVNULL` so zero secondary console window opens.
  2. **Worker Fast-Path & Low Memory**: `main.py` intercepts `--worker` BEFORE importing `tui.app` or `rich`, delegating straight to `worker.worker_main(argv[1:])` so the background worker uses minimal RAM (Constitution VI).
  3. **Rich Dynamic Unicode Data**: `rich.cells.cell_len()` dynamically imports versioned modules under `rich._unicode_data`. `packaging/smart_power.spec` MUST include `collect_submodules("rich._unicode_data")` in `hiddenimports` so the frozen `.exe` never fails with `ModuleNotFoundError`.
  4. **Double-Click Startup Error Visibility**: If an unhandled startup exception hits `main.py` before the TUI opens while running as a frozen interactive executable (`getattr(sys, "frozen", False)` and `sys.stdin.isatty()`), wait for Enter before returning `1` so the console window stays readable; non-interactive runs exit immediately with code `1`.
- **Alternatives Considered**:
  - **Nuitka**: Requires MSVC/MinGW64 toolchain and 5–10+ minute CI builds; unnecessary complexity under Constitution III.
  - **cx_Freeze**: Primarily folder-based (`--onedir`) rather than a single standalone `.exe`.

## 2. Brand Assets & Windows Icon Generation (`FR-002`, `FR-005`)

- **Decision**: Relocate root `Image.png` (`1254x1254` square RGBA PNG, empirically inspected) to `assets/logo.png` (removing root `Image.png`), and generate a committed multi-resolution `assets/smart_power.ico` (`16x16`, `32x32`, `48x48`, `64x64`, `128x128`, `256x256`) during implementation using Pillow inside the isolated build environment.
- **Rationale**: Committing the generated `assets/smart_power.ico` avoids needing Pillow in CI/CD or build-time dependencies, guarantees identical icon bytes across local and GitHub builds, and keeps the repository root tidy.
- **Alternatives Considered**:
  - Keeping `Image.png` at repo root or regenerating `.ico` on every CI run: Rejected — clutters root and adds an avoidable build dependency in CI.

## 3. GitHub CI/CD Workflows & Build Provenance (`FR-007`, `FR-008`, `FR-009`)

- **Decision**: Two focused workflows on `windows-latest` using official pinned major versions (verified against current GitHub Actions docs):
  1. `.github/workflows/ci.yml` (`push` & `pull_request` on `main`): `actions/checkout@v4`, `actions/setup-python@v5` (Python `3.12`), install `rich`, run `SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v` + 7-bit ASCII source check.
  2. `.github/workflows/release.yml` (`push` of `tags: ['v*']` + `workflow_dispatch`):
     - Job 1 (`verify`): Runs full dry-run test suite + ASCII hygiene check; blocks release if anything fails.
     - Job 2 (`build-release`, `needs: verify`): Permissions `contents: write`, `id-token: write`, `attestations: write`; installs `packaging/requirements-build.txt`, runs `python packaging/build.py` to produce `dist/SmartPower.exe`, runs post-build smoke tests (`dist/SmartPower.exe --version` == `0.3.0` + frozen `--worker` dry-run smoke check), generates `dist/SHA256SUMS.txt`, runs `actions/attest-build-provenance@v4` on `dist/SmartPower.exe`, uploads downloadable workflow artifact via `actions/upload-artifact@v4`, and (only on `startsWith(github.ref, 'refs/tags/v')`) publishes `dist/SmartPower.exe` + `dist/SHA256SUMS.txt` via `softprops/action-gh-release@v3` (`generate_release_notes: true`).
- **Rationale**: Fast ~30s CI on daily pushes, zero manual release steps on `v*` tags, free pre-release test builds via `workflow_dispatch`, and cryptographic GitHub build provenance alongside `SHA256SUMS.txt`.

## 4. Test Suite Consolidation Strategy (`FR-010`, `FR-011`, `SC-004`)

- **Baseline Audited**: `11` test files, `236` test methods, `3,289` lines (`test_tui_app.py` alone is `1,005` lines / `43` tests).
- **Decision**: Consolidate into **`6` behavior-focused, parameterized test modules** (+ `tests/helpers.py`) targeting **~100–120 test methods and ~1,400–1,650 lines** (`~50%` reduction, comfortably exceeding the `>= 40%` `SC-004` threshold):
  - `tests/test_core.py` (merges `test_models.py`, `test_timing.py`, `test_storage.py`, `test_logging_utils.py`)
  - `tests/test_actions_and_worker.py` (merges `test_actions.py`, `test_worker_flow.py`)
  - `tests/test_composer.py` (streamlined `test_tui_composer.py`)
  - `tests/test_views.py` (merges `test_tui_components.py`, `test_tui_views.py` — focused on behavioral/layout contracts rather than brittle copy/style checks)
  - `tests/test_app_flows.py` (streamlined `test_tui_app.py` + frozen `spawn_worker()` contract tests)
  - `tests/test_entrypoints.py` (CLI `--version`/`--dry-run`/`--worker`, error boundary, version `0.3.0`, ASCII & `assets/` hygiene)
- **Rationale**: Eliminates duplicated setup, groups related matrix cases via `self.subTest(...)`, drops fragile cosmetic string checks, keeps 100% coverage of every safety/scheduling/UX/frozen-launch invariant, and reduces maintenance churn for future features.

## 5. Product-Focused README Rewrite (`FR-012`, `FR-013`, `SC-005`)

- **Decision**: Rewrite `README.md` to ~75–90 lines (`>43%` shorter than current `160` lines): centered logo (`assets/logo.png`, width `140`), concise identity line, 3-step `SmartPower.exe` download & run guide with transparent 2-line SmartScreen + `SHA256SUMS.txt` note, 6 scannable capability bullets, ONE compact Quick Controls table (`<= 12` rows), and a brief 6–8 line Developer / Source section at the bottom.
- **Rationale**: Immediately communicates product value to everyday Windows users while keeping maintainer commands accessible without clutter.
