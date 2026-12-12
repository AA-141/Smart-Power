# Quickstart & Validation Guide: Smart Power `v0.2.0` TUI Redesign

**Feature**: `003-tui-redesign-easy-time-input` | **Date**: 2026-12-12

## Prerequisites

- Windows 10/11 with Python 3.10+ (verified on Python 3.14.6) and `rich` installed.
- Working directory: repository root (`C:\Users\AA141\OpenBot\Shared\Smart-Power`).
- Always set `SMART_POWER_DRY_RUN=1` during automated and dry-run manual testing so no real OS power commands run.

## 1. Automated Verification Suite

Run the full test suite (all core 0.1.1 tests + new `composer`, `components`, `views`, and `app` tests):

```powershell
$env:SMART_POWER_DRY_RUN = "1"
python -m unittest discover tests -v
```

Expected outcome:
- All tests pass with `0` failures, `0` errors, and **`0` skipped** (including `test_screens_paint_the_black_background`, which is un-skipped now that Issue #10 is delivered by `screen_frame()`).
- `test_source_files_are_ascii_only` passes (all `.py` files stay pure ASCII using `\uXXXX` escapes for runtime Unicode glyphs).
- `smart_power.__version__ == "0.2.0"`.

## 2. Interactive Dry-Run Walkthrough

Launch the redesigned TUI safely in dry-run mode:

```powershell
$env:SMART_POWER_DRY_RUN = "1"
$env:PYTHONPATH = "src"
python -m smart_power
```

Validate each core user journey against [tui-v2-contracts.md](contracts/tui-v2-contracts.md):

1. **Idle Home -> Relative Quick Preset -> Active Home**:
   - Observe the framed `Home` dashboard (header with `SMART POWER v0.2.0` + clock, black background, footer key hints).
   - Press `N` -> `Setup` opens on `Relative` tab with focus on `Quick` (`15m`, `30m`, `1h`, `1h 30m`, `2h` above `Duration`).
   - Press `Right` to highlight `30m` -> live preview updates immediately.
   - Press `Tab` (or `Space`) to move to `Action`, pick `Lock` with `Up`/`Down`, press `Enter` -> `Review`.
   - Press `Enter` -> brief `< 1s` arming confirmation cue -> Active `Home` dashboard with big countdown digits, animated progress bar, subtle pulse, and `Edit`/`Cancel`/`Quit` hints.
2. **Direct Digit Typing from Quick & Dynamic `H:MM` Relative Entry**:
   - From Idle `Home`, press `N`, then immediately type `7:13` without pressing `Tab` first -> focus jumps to `Duration`, `min`/`hr` selector dims automatically, and preview displays `= 7h 13m (...)`.
   - Backspace `:` and digits back to `2` -> `min`/`hr` selector re-activates; press `Right` then `Up`/`Down` to switch to `hr`.
3. **Dynamic Exact Time (`4` vs `16`)**:
   - On `Setup`, press `M` to switch to `Exact` tab.
   - Type `4` -> `AM`/`PM` selector stays active; preview shows `04:00 AM` or `04:00 PM` (nearest upcoming occurrence).
   - Clear and type `16` -> `AM`/`PM` selector dims automatically (24-hour mode); preview shows `Today at 16:00` or `Tomorrow at 16:00`.
4. **Edit Action Only (Zero Time Shift)**:
   - With a 3-minute schedule active on `Home`, press `E`, move to `Action` with `Tab`/`Space` (do not touch time), pick another action, press `Enter` -> `Review` shows real remaining time ticking down dynamically; confirm -> Active `Home` preserves the exact original target time.
5. **Responsive Size & Fallback**:
   - Verify clean rendering at `80x24`, a larger window (`160x45`), and a shrunk window (`< 80x24`, showing compact fallback with no broken borders).
6. **Final Minute & Grace Period Visual States**:
   - Arm a 1-minute dry-run schedule and confirm heightened warning emphasis under 60 seconds; verify grace-period and failure panels show cause-specific message + `Log file: <path>`.
