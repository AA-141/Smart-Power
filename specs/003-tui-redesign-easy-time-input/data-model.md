# Data Model: TUI Redesign & Effortless Time Input (`v0.2.0`)

**Feature**: `003-tui-redesign-easy-time-input` | **Date**: 2026-12-12

> **Scope note (`FR-025`)**: Core persisted model `ActiveSchedule` (`src/smart_power/core/models.py`) and `state.json` schema remain **100% unchanged** from `0.1.1`. All entities below live strictly inside the TUI layer (`src/smart_power/tui/`).

## 1. Screen State Machine (`Screen` Enum in `tui/app.py`)

Replaces the 10-screen 0.1.1 enum with a unified 6-screen flat state machine:

| Value | Role | Replaces (0.1.1) |
|---|---|---|
| `HOME` | Unified dashboard: renders Idle Dashboard when `active is None`, or Active Countdown Dashboard when `active` is live | `MAIN_MENU`, `ACTIVE` |
| `SETUP` | Unified tabbed composer (`Relative` \| `Exact`) combining Quick presets, Time input, Dynamic selector, and Power action list (for both Create and Edit) | `EDIT_MENU`, `EDIT_MODE_SELECT`, `TIME_INPUT`, `ACTION_SELECT` |
| `REVIEW` | Final confirmation summary with safety note, rollover re-confirm, and live remaining-time tick in edit-action-only mode | `REVIEW` |
| `CONFLICT` | Two-window concurrency guard when a live schedule is detected right before arming a new schedule | `CONFLICT` |
| `CONFIRM_CANCEL` | Non-recursive cancellation confirmation dialog | `CONFIRM_CANCEL` |
| `EXIT` | Clean termination (`return 0`) | `EXIT` |

## 2. Unified Composer Entities (`tui/composer.py`)

### `ComposerFocus` (Enum)
Ordered focus sections on `Screen.SETUP`:
1. `TAB_BAR` — Browser-style mode tabs (`Relative` \| `Exact`)
2. `QUICK_PRESETS` — Quick duration row (`Relative` tab only; skipped on `Exact` tab)
3. `TIME_INPUT` — Main numeric/colon time input field
4. `SELECTOR` — Adjacent dynamic selector (`min`/`hr` on `Relative`, `AM`/`PM` on `Exact`; skipped in `Tab`/`Space` cycle when disabled/dimmed)
5. `ACTION_LIST` — Power action selector (`Shutdown`, `Restart`, `Sleep`, `Lock`)

### `QuickPreset` (Frozen Dataclass / Constant Tuple)
| Field | Type | Constraints |
|---|---|---|
| `label` | `str` | Display label: `"15m"`, `"30m"`, `"1h"`, `"1h 30m"`, `"2h"` |
| `seconds` | `int` | `900`, `1800`, `3600`, `5400`, `7200` |
| `text` | `str` | Text populated into `time_text`: `"15"`, `"30"`, `"1"`, `"1:30"`, `"2"` |
| `unit` | `str` | Unit set on `draft.unit`: `"min"`, `"min"`, `"hr"`, `"min"` (dimmed due to `:`), `"hr"` |

### `ComposerDraft` (Dataclass)
| Field | Type | Default / Rule |
|---|---|---|
| `mode` | `ScheduleMode` | `ScheduleMode.RELATIVE` (or existing schedule's mode in Edit) |
| `time_text` | `str` | Raw digits and optional single `:` (e.g. `"25"`, `"7:13"`, `"4"`, `"16:30"`) |
| `unit` | `str` | `"min"` or `"hr"` (used in `RELATIVE` when `":" not in time_text`) |
| `period` | `str` | `"AM"` or `"PM"` (used in `EXACT` when hour is `1..12`) |
| `period_touched` | `bool` | `False` until user explicitly toggles `AM`/`PM`; when `False`, `period` auto-defaults to nearest upcoming occurrence |
| `preset_index` | `int` | Active index in `QUICK_PRESETS` (`0..4`, default `0`) |
| `action_index` | `int` | Active index in `actions` (`0..len(actions)-1`, default `0`) |
| `focus` | `ComposerFocus` | Initial focus: `QUICK_PRESETS` on `RELATIVE` create; `TIME_INPUT` on `EXACT` create or `Edit` |
| `editing_schedule_id` | `Optional[str]` | `None` for create; `active.schedule_id` for edit |
| `original_target` | `Optional[datetime]` | `None` for create; `active.target_datetime` for edit |
| `time_modified` | `bool` | `False` on Edit open; flips to `True` only if user modifies `time_text`, `unit`, `period`, `preset`, or switches `mode` tab. While `False`, `original_target` is preserved unchanged! |
| `rollover_notice` | `str` | Rollover banner for `Review` re-confirmation (`Tomorrow at [Time]`) |
| `error` | `str` | Inline English validation hint (cleared on next edit) |

### `ComposerPreview` (Frozen Dataclass)
Pure computed result of `parse_composer_time(draft, now)`:
| Field | Type | Meaning |
|---|---|---|
| `valid` | `bool` | Whether `Enter` may proceed to `REVIEW` |
| `selector_active` | `bool` | `True` if adjacent `min`/`hr` or `AM`/`PM` selector is active; `False` if auto-disabled/dimmed |
| `effective_period` | `str` | Resolved `"AM"`/`"PM"` (for 12h display) or `""` (for 24h) |
| `duration_seconds` | `Optional[float]` | Anchored duration in seconds for `RELATIVE` (when `time_modified=True` or create) |
| `exact_target` | `Optional[datetime]` | Resolved target `datetime` for `EXACT` (or `original_target` when editing with `time_modified=False`) |
| `rolled_over` | `bool` | `True` if exact time rolled forward to tomorrow |
| `preview_text` | `str` | Live English summary shown next to input (e.g. `"= 7h 13m (Today at 01:17 AM)"`, `"Tomorrow at 04:00 PM"`, `"Today at 16:00"`) |
| `error_text` | `str` | Concise inline English hint when `valid == False` |

## 3. Visual & Countdown State (`tui/components.py`)

### `CountdownVisualState` (Enum)
- `NORMAL`: `status == ARMED` and `remaining_seconds >= 60` (`ACCENT_BLUE` / `BORDER_BLUE`, calm pulse)
- `FINAL_MINUTE`: `status == ARMED` and `remaining_seconds < 60` (`WARNING_ORANGE`, heightened emphasis)
- `GRACE_PERIOD`: `status == GRACE_PERIOD` (`WARNING_ORANGE` / `ERROR_RED`, prominent save-your-work banner + cause-specific `error_message`)

### `ScreenSize` / Layout Modes
- **Full Layout**: `width >= 80` and `height >= 24` (centered card max width `80`–`84` columns inside full-bleed black `#000000` backdrop, header + body + footer)
- **Compact Fallback**: `width < 80` or `height < 24` (minimal single-column readable view + `"Terminal too small (min 80x24)"` notice; no broken borders)

## 4. Validation Rules Summary

| Mode | Input Example | Selector State | Valid? | Resolved Result |
|---|---|---|---|---|
| `RELATIVE` | `"25"` + `min` | Active (`min`/`hr`) | Yes | `1500s` (25 minutes) |
| `RELATIVE` | `"2"` + `hr` | Active (`min`/`hr`) | Yes | `7200s` (2 hours) |
| `RELATIVE` | `"1:30"` / `"7:13"` | Disabled (dimmed) | Yes | `5400s` / `25980s` (`H:MM`) |
| `RELATIVE` | `"0"` / `"0:00"` / `"24:01"` / `"25"` + `hr` / `"1:65"` | Active / Disabled | No | Inline error (`1 minute` to `24 hours`, minutes `00`–`59`) |
| `EXACT` | `"4"` + `PM` | Active (`AM`/`PM`) | Yes | `04:00 PM` (today or tomorrow) |
| `EXACT` | `"9:30"` + `PM` | Active (`AM`/`PM`) | Yes | `09:30 PM` (today or tomorrow) |
| `EXACT` | `"16"` / `"16:30"` / `"0"` / `"0:15"` | Disabled (24h auto) | Yes | `16:00` / `16:30` / `00:00` / `00:15` |
| `EXACT` | `"24"` / `"25:00"` / `"9:75"` / `""` | Active / Disabled | No | Inline error (hour `0`–`23`, minute `00`–`59`) |
