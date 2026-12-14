# Quickstart & Validation Guide: Smart Power `v0.2.1` TUI Polish & UX Fixes

**Feature**: `004-tui-polish-ux-fixes` | **Date**: 2026-12-14

## Prerequisites

- Windows 10/11 with Python 3.10+ (verified on Python 3.14.6) and `rich` installed.
- Repository root: `C:\Users\AA141\OpenBot\Shared\Smart-Power`.
- Always use `SMART_POWER_DRY_RUN=1` for automated and dry-run manual validation.

## 1. Automated Verification Suite

```powershell
$env:SMART_POWER_DRY_RUN = "1"
python -m unittest discover tests -v
```

Expected outcome:
- All tests pass with `0` failures, `0` errors, and `0` skipped tests.
- `test_source_files_are_ascii_only` passes (all `.py` source files remain pure 7-bit ASCII).
- `smart_power.__version__ == "0.2.1"`.
- `git diff --name-only` confirms `src/smart_power/core/*`, `src/smart_power/actions/*`, `src/smart_power/worker.py`, and `src/smart_power/main.py` are untouched (`FR-015`).

## 2. Interactive Dry-Run Checklist

Launch safely in dry-run mode:

```powershell
$env:SMART_POWER_DRY_RUN = "1"
$env:PYTHONPATH = "src"
python -m smart_power
```

Verify every `0.2.1` fix against [tui-v2-1-contracts.md](contracts/tui-v2-1-contracts.md):

1. **Strict Focus & Selector Isolation (`FR-001`, `FR-002`)**:
   - On `Setup`, press `Up`/`Down` on `Quick` and on `Mode Tabs` -> focus stays put (never jumps sections).
   - On `Duration`/`Time`, press `Tab` or `Space` -> jumps straight to `Action` without stopping on `min`/`hr` or `AM`/`PM`.
   - From `Duration`/`Time`, press `Right` -> enters `min`/`hr` or `AM`/`PM`; press `Left` -> returns to `Duration`/`Time`.
2. **Persian / Non-English Keyboard Layout (`FR-003`)**:
   - Switch Windows keyboard layout to Persian (`Alt+Shift`), press physical `N`, `M`, `E`, `C`, `Q`, `Y`, `V`, and type Persian digits `۰`–`۹` -> every shortcut and digit works identically to English.
3. **Quick Preset Recovery & Custom Duration Safety (`FR-004`, `FR-005`)**:
   - Clear `Duration` with `Backspace`, return to `Quick` (`15m` highlighted), press `Enter` -> immediately applies `15m` and goes to `Review`.
   - Type `25` in `Duration`, cycle back to `Quick` without pressing `Left`/`Right`, press `Enter` -> preserves `25m` (does not overwrite with `15m`).
4. **4-Digit Exact Shorthand (`FR-006`, `FR-007`)**:
   - On `Exact` tab: type `1234` (`12:34` + `AM/PM` active), `1630` (`16:30` 24h auto), `0015` (`00:15` 24h auto), `0930` (`09:30` + `AM/PM` active), and `143` (rejected with clear hint).
   - On `Relative` tab: type `1200` + `min` -> remains `20h` unambiguously.
5. **Armed 2s & Indefinite Post-Action Wait (`FR-008`, `FR-009`)**:
   - Confirm a schedule on `Review` -> `Armed` stays visible for 2 full seconds (or skips immediately if you press any key).
   - Wait for a short dry-run `Lock` or `Sleep` schedule to finish (or cancel it) -> status screen remains visible indefinitely until you press a key.
6. **Balanced Vertical Height, Declutter, High-Contrast Selection & Icons (`FR-010`–`FR-013`)**:
   - Confirm frames fill standard terminal height cleanly, active countdown has no redundant `Remaining` text, only `[power]`/`[safe]` tags are removed while helper labels (`(M to switch)`, `(min/hr)`, input hints, action descriptions, footer hints) remain visible, `Setup / Edit` selected tabs/presets/actions pop with high contrast, and `Shutdown` (`⏻`), `Restart` (`↻`), `Sleep` (`☾`), and `Lock` (`🔒`) icons align cleanly.
7. **Continuous Progress on Action-Only Edit (`FR-014`)**:
   - Arm a 2-minute schedule, wait ~30 seconds (~25% progress), press `E`, change ONLY the action, confirm -> progress bar resumes from ~25% rather than jumping back to `0%`.
