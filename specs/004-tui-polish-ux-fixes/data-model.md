# Data Model: TUI Polish, Input Discipline & UX Fixes (`v0.2.1`)

**Feature**: `004-tui-polish-ux-fixes` | **Date**: 2026-12-14

> **Scope note (`FR-015`)**: Persisted `ActiveSchedule` schema (`src/smart_power/core/models.py`) and `state.json` format remain **100% unchanged**. All refinements below apply strictly inside `src/smart_power/tui/`.

## 1. Focus Cycle Model (`tui/composer.py`)

### Main Section Cycle (`_focus_cycle(draft)`)
`ComposerFocus.SELECTOR` is **excluded** from the `Tab` / `Space` / `Shift+Tab` cycle (`FR-001`, `FR-002`):

| Mode | Ordered Main Sections (`Tab` / `Space` forward, `Shift+Tab` backward) |
|---|---|
| `RELATIVE` | `TAB_BAR` -> `QUICK_PRESETS` -> `TIME_INPUT` -> `ACTION_LIST` -> `TAB_BAR` |
| `EXACT` | `TAB_BAR` -> `TIME_INPUT` -> `ACTION_LIST` -> `TAB_BAR` |

- `ComposerFocus.SELECTOR` is a sub-focus of `TIME_INPUT`:
  - Entered ONLY via `RIGHT` from `TIME_INPUT` when `is_selector_active(draft)` is `True`.
  - Exited back to `TIME_INPUT` via `LEFT`.
  - Pressing `TAB` / `SPACE` while on `SELECTOR` treats logical position as `TIME_INPUT` and moves to `ACTION_LIST`; `SHIFT_TAB` moves to `QUICK_PRESETS` (`RELATIVE`) or `TAB_BAR` (`EXACT`).

## 2. Exact Four-Digit `HHMM` Validation Matrix (`tui/composer.py`)

| Mode | Input `time_text` | Length / Colon | `is_selector_active` | Valid? | Resolved Value |
|---|---|---|---|---|---|
| `EXACT` | `"4"` | 1 digit | `True` (`AM`/`PM`) | Yes | `04:00 AM/PM` (nearest future) |
| `EXACT` | `"16"` / `"0"` | 1–2 digits | `False` (24h auto) | Yes | `16:00` / `00:00` |
| `EXACT` | `"1234"` | 4 digits, no `:` | `True` (`12` in `1..12`) | Yes | `12:34 AM/PM` (nearest future) |
| `EXACT` | `"0930"` | 4 digits, no `:` | `True` (`09` in `1..12`) | Yes | `09:30 AM/PM` (nearest future) |
| `EXACT` | `"1630"` / `"0015"` / `"0000"` | 4 digits, no `:` | `False` (`00` or `13..23`) | Yes | `16:30` / `00:15` / `00:00` |
| `EXACT` | `"143"` / `"030"` | 3 digits, no `:` | `False` | **No** | Inline hint: enter 4 digits (`0143`/`1430`) or use `:` (`1:43`) |
| `EXACT` | `"2500"` / `"1275"` | 4 digits, out of range | `False` / `True` | **No** | Inline hint: hour `00`–`23` / minutes `00`–`59` |
| `EXACT` | `"9:30"` / `"16:30"` | Colon `H:MM` / `HH:MM` | `True` / `False` | Yes | Unchanged from `0.2.0` |
| `RELATIVE` | `"25"` / `"120"` / `"1200"` | 1–4 digits, no `:` | `True` (`min`/`hr`) | Yes (if `1m..24h`) | Plain numeric amount (`1200` + `min` = `20h`) |
| `RELATIVE` | `"1:30"` / `"7:13"` | Colon `H:MM` | `False` (`H:MM`) | Yes (if `1m..24h`) | Unchanged from `0.2.0` |

## 3. Continuous Progress Baseline (`tui/app.py`)

When confirming `Screen.REVIEW` into a persisted `ActiveSchedule`:
- **Action-only edit** (`draft.editing_schedule_id is not None and not draft.time_modified and live_existing is not None`):
  - `ActiveSchedule.created_at_iso` = `live_existing.created_at_iso` (preserved baseline)
  - `ActiveSchedule.target_time_iso` = `final_target.isoformat(timespec="seconds")` (preserved `original_target`)
  - Result: elapsed ratio `(now - created_datetime) / (target_datetime - created_datetime)` remains continuous (e.g. `40%` -> `40%`).
- **New schedule or time-modified edit** (`draft.editing_schedule_id is None or draft.time_modified`):
  - `ActiveSchedule.created_at_iso` = `now.isoformat(timespec="seconds")`
  - Result: elapsed ratio starts fresh at `0%`.

## 4. Theme Contrast & Icon Tokens (`tui/theme.py`)

| Token | Value | Role |
|---|---|---|
| Existing 10 palette constants | Unchanged | Preserved core black/blue/purple/orange/green/red palette |
| `FOCUS_BG` | `"#1d4ed8"` | High-contrast active selection bar / tab background |
| `ACTIVE_PILL_BG` | `"#38bdf8"` | Vivid focused pill fill (tabs, presets, active box) |
| `ACTIVE_PILL_FG` | `"#000000"` | High-contrast dark foreground on `ACTIVE_PILL_BG` |
| `UNICODE_GLYPHS["action_shutdown"]` | `"\u23fb"` (`⏻`, width 1) | Power symbol |
| `UNICODE_GLYPHS["action_restart"]` | `"\u21bb"` (`↻`, width 1) | Restart cycle arrow |
| `UNICODE_GLYPHS["action_sleep"]` | `"\u263e"` (`☾`, width 1) | Crescent moon |
| `UNICODE_GLYPHS["action_lock"]` | `"\U0001f512"` (`🔒`, width 2) | Padlock (rendered in 2-cell aligned slot) |
