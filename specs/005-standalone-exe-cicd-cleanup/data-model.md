# Data Model: Standalone Windows Executable, Branded README, Streamlined Tests & GitHub CI/CD (`v0.3.0`)

**Feature**: `005-standalone-exe-cicd-cleanup` | **Date**: 2026-12-17

> **Scope note (`FR-003`, `FR-014`)**: Persisted `ActiveSchedule` schema (`src/smart_power/core/models.py`) and `%LOCALAPPDATA%\SmartPower\state.json` format remain **100% unchanged**. The entities below govern build/release artifacts, brand assets, CLI dispatch modes, and consolidated test contracts.

## 1. Brand Asset Set (`assets/`)

| Asset | Path | Constraints | Consumer |
|---|---|---|---|
| `BrandAsset.logo_png` | `assets/logo.png` | Relocated from root `Image.png` (`1254x1254` square PNG); root `Image.png` MUST NOT exist (`FR-005`) | `README.md` centered header logo |
| `BrandAsset.app_ico` | `assets/smart_power.ico` | Multi-resolution Windows `.ico` containing `16x16`, `32x32`, `48x48`, `64x64`, `128x128`, `256x256` frames derived from `assets/logo.png` (`FR-002`, `FR-005`) | `packaging/smart_power.spec` (`icon`) |

## 2. Standalone Release Bundle (`dist/` & GitHub Release)

| Artifact | Path / Filename | Constraints | Verification |
|---|---|---|---|
| `ReleaseBundle.executable` | `dist/SmartPower.exe` | Single-file Windows x64 console `.exe` built via `packaging/smart_power.spec`; embeds `assets/smart_power.ico` and PE version metadata (`FileVersion`/`ProductVersion` = `0.3.0.0`, `ProductName` = `Smart Power`) (`FR-001`, `FR-002`) | `SmartPower.exe --version` prints `Smart Power 0.3.0` (exit `0`); frozen dry-run `--worker` smoke test exits cleanly with `0` |
| `ReleaseBundle.checksums` | `dist/SHA256SUMS.txt` | Standard lowercase hex SHA-256 line (`<64-hex>  SmartPower.exe`) matching `dist/SmartPower.exe` byte-for-byte (`FR-008`, `FR-009`) | Verified in `release.yml` and local build |
| `ReleaseBundle.attestation` | GitHub Build Provenance Attestation | Generated on `dist/SmartPower.exe` via `actions/attest-build-provenance@v4` in `release.yml` (`FR-008`) | Verifiable via `gh attestation verify` |

## 3. CLI & Frozen Dispatch Modes (`src/smart_power/main.py` & `src/smart_power/tui/app.py`)

| Mode | Invocation (`argv`) | Behavior & Constraints |
|---|---|---|
| `CliMode.interactive_tui` | `[]` (double-click or bare command) | Launches `tui.app.run()` identically to `0.2.1` (`FR-003`) |
| `CliMode.dry_run_tui` | `["--dry-run"]` | Sets `os.environ["SMART_POWER_DRY_RUN"] = "1"` then launches `tui.app.run()`; inherited automatically by spawned worker (`FR-006`) |
| `CliMode.version` | `["--version"]` | Prints `Smart Power 0.3.0` to stdout and exits `0` without starting TUI (`FR-006`, `FR-008`) |
| `CliMode.hidden_worker` | `["--worker", "--schedule-id", ..., "--action", ..., "--target", ..., "--mode", ...]` | Intercepted BEFORE importing `tui` / `rich`; dispatches straight to `worker.worker_main(argv[1:])` (`FR-004`) |

## 4. Behavioral Test Contract Map (`tests/`)

| Consolidated File | Replaces | Protected Invariants (`FR-010`, `FR-011`, `SC-004`) |
|---|---|---|
| `tests/test_core.py` | `test_models.py`, `test_timing.py`, `test_storage.py`, `test_logging_utils.py` | `ActiveSchedule` v1 schema/validation, relative/exact parsing & rollover & 15s overdue, atomic JSON + retry + corrupt recovery + Win32 PID liveness + `prune_stale_state`, rotating log bounds |
| `tests/test_actions_and_worker.py` | `test_actions.py`, `test_worker_flow.py` | Safe arg-list `shutdown.exe`/`ctypes` actions, dry-run isolation, registry, worker wait/cancel/overdue abort, 2-min grace period + `/f` retry, crash boundary, detached dry-run worker |
| `tests/test_composer.py` | `test_tui_composer.py` | Strict `Tab`/`Space`/`Shift+Tab` (no `SELECTOR`), `Right`/`Left` selector, `Up`/`Down` no-op on tabs/quick, smart `Quick` `Enter`, 4-digit `Exact` `HHMM` + 3-digit reject + stepping + `Relative` `1200`, localized digits/superscripts |
| `tests/test_views.py` | `test_tui_components.py`, `test_tui_views.py` | `80x24` balanced centered frame + single-line dividers + `<80x24` compact + ASCII fallback, active countdown states (no duplicate `Remaining`), Setup highlights/icons/`[power]`/`[safe]` declutter + helpers preserved, secondary views |
| `tests/test_app_flows.py` | `test_tui_app.py` | Full create/edit/cancel/conflict flows, continuous `created_at_iso` on action-only edit, 2s skippable `Armed` + indefinite `_wait_for_keypress()`, persistent `Live(screen=True)` + resize-only clear, Persian shortcuts/digits, frozen vs. source `spawn_worker()` command/env/cwd |
| `tests/test_entrypoints.py` | `test_entrypoints.py` | `--version`, `--dry-run`, `--worker` dispatch, error boundary (interactive vs. non-interactive), `__version__ == "0.3.0"`, 100% 7-bit ASCII `.py`, `assets/` present & no root `Image.png`, no out-of-scope actions |
