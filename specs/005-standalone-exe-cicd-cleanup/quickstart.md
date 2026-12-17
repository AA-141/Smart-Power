# Quickstart & Validation Guide: Smart Power `v0.3.0` Standalone Executable & CI/CD

**Feature**: `005-standalone-exe-cicd-cleanup` | **Date**: 2026-12-17

## Prerequisites

- Windows 10/11 with Python 3.10+ (verified locally on Python 3.14.6) and `rich` installed for source/test execution.
- Repository root: `C:\Users\AA141\OpenBot\Shared\Smart-Power`.
- Always use `SMART_POWER_DRY_RUN=1` (or `--dry-run`) for safe automated and interactive validation.

## 1. Streamlined Automated Test Suite & Hygiene Check

```powershell
$env:SMART_POWER_DRY_RUN = "1"
python -m unittest discover tests -v
```

Expected outcome:
- `0` failures, `0` errors, `0` skipped tests.
- Consolidated into `6` test modules with `>= 40%` fewer tests (`<= 141`) and `>= 40%` fewer lines (`<= 1,973`) than `0.2.1` (`236` tests / `3,289` lines).
- `smart_power.__version__ == "0.3.0"`.
- 100% pure 7-bit ASCII across all `.py` files in `src/`, `tests/`, and `packaging/`.
- `assets/logo.png` and `assets/smart_power.ico` present; root `Image.png` removed.
- `README.md` is `<= 104` lines with `<= 15` keyboard-control rows and references `assets/logo.png`.

## 2. Local Standalone `.exe` Build & Automated Smoke Check

Build inside an isolated local virtual environment (`.venv-build`, ignored by `.gitignore`) using the exact same script run by GitHub Actions:

```powershell
python -m venv .venv-build
.\.venv-build\Scripts\python.exe -m pip install -r packaging\requirements-build.txt
.\.venv-build\Scripts\python.exe packaging\build.py
```

Expected outcome:
- `dist\SmartPower.exe` and `dist\SHA256SUMS.txt` are created.
- `.\dist\SmartPower.exe --version` prints `Smart Power 0.3.0` and exits `0`.
- Automated frozen `--worker` dry-run smoke check passes with exit `0` and leaves zero orphaned `_MEI` warnings.

## 3. Interactive Dry-Run Check on `SmartPower.exe`

```powershell
.\dist\SmartPower.exe --dry-run
```

Verify against [packaging-cicd-contracts.md](contracts/packaging-cicd-contracts.md):
1. File Explorer shows the custom Smart Power icon on `dist\SmartPower.exe`, and File Properties -> Details displays `Smart Power` and version `0.3.0.0`.
2. Visual appearance, centered layout, flicker-free alternate-screen rendering, and Persian/English shortcuts match `0.2.1` identically.
3. Arm a 2-minute dry-run schedule, press `Q` to close the window (confirm zero secondary console windows and zero `_MEI` temp-dir warnings), relaunch `.\dist\SmartPower.exe --dry-run`, confirm it re-attaches cleanly to the active countdown, then cancel (`C` -> `Y`).

## 4. GitHub CI/CD Verification

- Inspect `.github/workflows/ci.yml` and `.github/workflows/release.yml` for valid YAML syntax, pinned action versions (`checkout@v4`, `setup-python@v5`, `upload-artifact@v4`, `attest-build-provenance@v4`, `action-gh-release@v3`), and required permissions (`contents: write`, `id-token: write`, `attestations: write`).
- After pushing to `main`: verify CI passes on GitHub Actions.
- Pre-release test: run `Release` workflow manually (`workflow_dispatch`) and download `SmartPower.exe` artifact.
- Public release: push tag `v0.3.0` (`git tag v0.3.0; git push origin v0.3.0`) and verify GitHub Release publishes `SmartPower.exe` + `SHA256SUMS.txt` + Build Provenance Attestation.
