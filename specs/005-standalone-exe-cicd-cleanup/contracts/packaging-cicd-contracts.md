# Interface Contracts: Packaging, Frozen Worker Dispatch, README & CI/CD (`v0.3.0`)

**Feature**: `005-standalone-exe-cicd-cleanup` | **Date**: 2026-12-17

## 1. CLI Entrypoint Contract (`src/smart_power/main.py`)

- `main(argv=None) -> int`:
  - `argv = list(sys.argv[1:] if argv is None else argv)`.
  - If `argv` starts with `"--worker"`: import `worker_main` from `.worker` (without importing `.tui`) and return `worker_main(argv[1:])` (`FR-004`).
  - If `"--version"` in `argv` or `"-V"` in `argv`: print `f"Smart Power {__version__}"` and return `0` (`FR-006`, `FR-008`).
  - If `"--dry-run"` in `argv`: set `os.environ["SMART_POWER_DRY_RUN"] = "1"` before launching `tui.app.run()` (`FR-006`).
  - Unknown extra flags: print concise English usage (`Usage: SmartPower [--dry-run] [--version]`) and return `2`.
  - Unhandled startup error boundary: log via `logging_utils.log_exception("main", exc)`, print clean English message + `Log file: <path>`; if running frozen AND `sys.stdin is not None and sys.stdin.isatty()`, prompt `"Press Enter to exit..."` via `input()` so double-clicked windows stay readable before returning `1` (non-interactive runs return `1` immediately without blocking).

## 2. Frozen vs. Source Background Worker Spawn Contract (`src/smart_power/tui/app.py`)

- Helper `_worker_launch_spec(schedule: ActiveSchedule) -> Tuple[List[str], Dict[str, str], str]` (pure & directly unit-testable):
  - **When frozen (`getattr(sys, "frozen", False)`)**:
    - `cmd = [sys.executable, "--worker", "--schedule-id", schedule.schedule_id, "--action", schedule.action.value, "--target", schedule.target_time_iso, "--mode", schedule.mode.value]`
    - `env = dict(os.environ)` with `env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"` (guarantees independent child `_MEI` temp folder so parent TUI exit never crashes worker or leaves locked `_MEI` warnings on Windows).
    - `cwd = str(Path(sys.executable).resolve().parent)` (works cleanly with spaces and non-ASCII directory paths; never points inside `_MEI`).
  - **When running from source (`not getattr(sys, "frozen", False)`)**:
    - Unchanged `0.2.1` behavior: `cmd = [_worker_executable(), "-m", "smart_power.worker", ...]`, `PYTHONPATH` prepending `src`, `cwd = str(_project_root())`.
  - **Both modes on Windows**: `stdin/stdout/stderr = subprocess.DEVNULL`, `close_fds=True`, `creationflags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP` (zero secondary console window).
- Worker cancellation (`SmartPowerApp._stop_schedule()`):
  - On Windows (`os.name == "nt"`), terminate the worker process tree with `["taskkill", "/PID", str(pid), "/T", "/F"]` (using `/T` ensures a `PyInstaller --onefile` bootloader parent and its child Python worker are both terminated even if cancelled before the worker rewrites `worker_pid`).

## 3. Shared Packaging Contract (`packaging/`)

- `packaging/requirements-build.txt`: Build-time dependencies ONLY (`rich>=13.0`, `pyinstaller>=6.10`).
- `packaging/version_info.txt`: Windows PE Version Info resource (`filevers=(0, 3, 0, 0)`, `prodvers=(0, 3, 0, 0)`, `ProductName="Smart Power"`, `FileDescription="Smart Power - Windows Power Scheduler"`, `InternalName="SmartPower"`, `OriginalFilename="SmartPower.exe"`).
- `packaging/smart_power.spec`:
  - Entrypoint: thin launcher `packaging/entrypoint.py` (calls `smart_power.main.main()` with `src/` on `pathex`) so relative package imports inside `src/smart_power/` always resolve cleanly under PyInstaller!
  - `hiddenimports`: `collect_submodules("rich._unicode_data")`.
  - Single-file `EXE(...)` with `name="SmartPower"`, `console=True`, `icon="../assets/smart_power.ico"`, `version="version_info.txt"`, `upx=False` (avoids UPX false-positive antivirus flags!).
- `packaging/build.py`:
  - Verifies `assets/smart_power.ico` exists, runs `pyinstaller --clean --noconfirm packaging/smart_power.spec`, verifies `dist/SmartPower.exe` exists, runs smoke checks (`--version` outputs `Smart Power 0.3.0`; `--worker` dry-run smoke check runs with an isolated temporary `LOCALAPPDATA` directory and `SMART_POWER_DRY_RUN=1`—never touching the user's real `state.json`—pre-writes a 1-second `lock` `ActiveSchedule`, executes `SmartPower.exe --worker ...`, asserts exit `0` and persisted `status == "completed"`), and writes `dist/SHA256SUMS.txt`.
  - Used identically by local builds (inside `.venv-build`) and `.github/workflows/release.yml` (`FR-006`).

## 4. GitHub CI/CD Workflows Contract (`.github/workflows/`)

- `.github/workflows/ci.yml`:
  - Triggers: `push` and `pull_request` on `branches: [main]`.
  - Runner: `windows-latest`, Python `3.12`.
  - Steps: `actions/checkout@v4` -> `actions/setup-python@v5` -> `pip install rich` -> `SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v` -> pure 7-bit ASCII check on `src/` & `tests/`.
- `.github/workflows/release.yml`:
  - Triggers: `push` on `tags: ['v*']` AND `workflow_dispatch`.
  - Permissions: `contents: write`, `id-token: write`, `attestations: write`.
  - Job `verify` (`windows-latest`): runs full dry-run test suite + ASCII check (blocks build/release on failure).
  - Job `build-release` (`needs: verify`, `windows-latest`): on `v*` tag pushes (`startsWith(github.ref, 'refs/tags/v')`), asserts tag matches package version (`github.ref_name == "v" + __version__`) before building -> installs `packaging/requirements-build.txt` -> runs `python packaging/build.py` (which builds + smoke-tests `dist/SmartPower.exe` + writes `dist/SHA256SUMS.txt`) -> `actions/attest-build-provenance@v4` on `dist/SmartPower.exe` -> `actions/upload-artifact@v4` (`SmartPower-windows-x64`) -> if `startsWith(github.ref, 'refs/tags/v')`, publishes `dist/SmartPower.exe` and `dist/SHA256SUMS.txt` via `softprops/action-gh-release@v3` (`generate_release_notes: true`).

## 5. README & Test Suite Threshold Contracts (`FR-010`–`FR-013`, `SC-004`, `SC-005`)

- `README.md`:
  - Centered logo `<img src="assets/logo.png" ...>` at top; total lines `<= 104` (`>= 35%` reduction from `160` lines).
  - Primary quick start features downloading & running `SmartPower.exe` + transparent 2-line Windows SmartScreen & `SHA256SUMS.txt` note.
  - Single compact Quick Controls table with `<= 15` rows (target `~10–12`).
  - Short unobtrusive Developer / Source section at bottom (`--dry-run`, source run, test command, local build command, `CHANGELOG.md` link).
- `tests/`:
  - `6` consolidated test files (`test_core.py`, `test_actions_and_worker.py`, `test_composer.py`, `test_views.py`, `test_app_flows.py`, `test_entrypoints.py`) + `helpers.py`.
  - `<= 141` test methods and `<= 1,973` lines (`>= 40%` reduction from `236` tests / `3,289` lines), `0` failures, `0` errors, `0` skips under `SMART_POWER_DRY_RUN=1`.
- Untouched scope: `CHANGELOG.md`, `src/smart_power/core/*`, `src/smart_power/actions/*`, `src/smart_power/worker.py`, `src/smart_power/tui/{theme,components,composer,views}.py`, `.specify/memory/constitution.md`, and `.bak` files remain untouched.
