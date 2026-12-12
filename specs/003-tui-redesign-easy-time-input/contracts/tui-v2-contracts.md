# Interface Contracts: TUI v0.2.0 Navigation, Composer & Rendering

**Feature**: `003-tui-redesign-easy-time-input` | **Date**: 2026-12-12

## 1. Unified 3-Screen Hub Navigation Contract (`src/smart_power/tui/app.py`)

| Screen | State | Keys | Target / Behavior |
|---|---|---|---|
| `HOME` | Idle (`active is None`) | `UP`/`DOWN`, `ENTER` | Navigate/select `New Schedule` (`SETUP`) or `Exit` (`EXIT`) |
| `HOME` | Idle | `N`, `n` | Shortcut -> `SETUP` (fresh `ComposerDraft` on `RELATIVE`, focus `QUICK_PRESETS`, default `time_text="15"`, `unit="min"`) |
| `HOME` | Idle | `Q`, `q`, `ESC` | Clean exit (`EXIT`, return code `0`, zero worker spawned) |
| `HOME` | Active (`active.is_live`) | `E`, `e` | Open `SETUP` in Edit mode pre-populated from `active` (`editing_schedule_id=active.schedule_id`, `original_target=active.target_datetime`, `time_modified=False`) |
| `HOME` | Active | `C`, `c`, `ESC` | Transition -> `CONFIRM_CANCEL` (non-recursive) |
| `HOME` | Active | `Q`, `q` | Hide/exit TUI (`EXIT`, return code `0`); background worker keeps running |
| `HOME` | Active ends (`COMPLETED`/`FAILED`/`EXPIRED_SLEEP`/`CANCELLED`) | Any key | Display styled status/failure panel (with `Log file: <path>` on `FAILED`), clear finished state -> Idle `HOME` |
| `SETUP` | Any focus | `M`, `m` | Switch active tab `RELATIVE` <-> `EXACT` (preserves `action_index`; sets `time_modified=True` if editing; resets `focus` to `QUICK_PRESETS` on `RELATIVE` or `TIME_INPUT` on `EXACT`; when switching to `EXACT` in create mode, starts with `time_text=""` and placeholder `4 or 16:30` so the user can type immediately without Backspace) |
| `SETUP` | Any focus | `TAB`, `SPACE` | Advance focus to next active section in cycle: `TAB_BAR -> QUICK_PRESETS (Relative only) -> TIME_INPUT -> SELECTOR (only if active) -> ACTION_LIST -> TAB_BAR` |
| `SETUP` | Any focus | `SHIFT_TAB` | Move focus backward through the same active section cycle |
| `SETUP` | Any focus | `ENTER` | Validate current time (`parse_composer_time`). If invalid: display inline error and stay on `SETUP`. If valid: transition -> `REVIEW` (preserving `original_target` if editing with `time_modified=False`) |
| `SETUP` | Any focus | `ESC` | Abort setup/edit without modifying any active schedule -> `HOME` |
| `SETUP` | Editing (`editing_schedule_id` set) | Original schedule finishes/expires | Abort stale edit, clear finished state -> Idle `HOME` |
| `REVIEW` | Create or Edit | `ESC`, `N`, `n` | Return to `SETUP` keeping current `draft` intact |
| `REVIEW` | Create or Edit | `ENTER`, `Y`, `y` | 1) If editing and original `editing_schedule_id` is no longer live: abort edit, clear finished state -> Idle `HOME`. 2) If editing with `time_modified=False`: keep `final_target = draft.original_target`; if `final_target <= now` while original schedule is still live: abort stale edit -> Active `HOME`. 3) If Relative (`create` or `time_modified=True`): anchor `final_target = now + duration_seconds`. 4) If Exact (`create` or `time_modified=True`) and `final_target <= now`: roll `final_target += 1 day`, show `Tomorrow at [Time]` rollover notice on `REVIEW`, require second confirm. 5) If create and live schedule exists: -> `CONFLICT`. 6) If edit: replace existing worker/schedule atomically. 7) Save state, spawn hidden worker, show `< 1s` arming confirmation cue -> Active `HOME`. |
| `CONFLICT` | Live schedule detected | `E`, `e` | Load live schedule into Edit `SETUP` |
| `CONFLICT` | Live schedule detected | `C`, `c` | Load live schedule -> `CONFIRM_CANCEL` |
| `CONFLICT` | Live schedule detected | `V`, `v`, `ESC` | Load live schedule -> Active `HOME` |
| `CONFIRM_CANCEL` | Active schedule | `Y`, `y`, `ENTER` | Abort action, terminate worker, clear state, show confirmation -> Idle `HOME` |
| `CONFIRM_CANCEL` | Active schedule | `N`, `n`, `ESC` | Return -> Active `HOME` (non-recursive) |
| Any screen | Any state | `Ctrl+C` (`KeyboardInterrupt` or `"\x03"`) | Cleanly exit TUI with return code `0` without disturbing background worker |

## 2. `SETUP` Per-Section Key Contract (`src/smart_power/tui/composer.py`)

| Focused Section | Key | Behavior |
|---|---|---|
| `TAB_BAR` | `LEFT` / `RIGHT` | Switch tab `RELATIVE` <-> `EXACT` |
| `TAB_BAR` | `DOWN` | Move focus to `QUICK_PRESETS` (Relative) or `TIME_INPUT` (Exact) |
| `QUICK_PRESETS` (`Relative` only) | `LEFT` / `RIGHT` | Move highlight across `15m`, `30m`, `1h`, `1h 30m`, `2h` and immediately apply selected preset to `time_text` + `unit` (`time_modified=True`) |
| `QUICK_PRESETS` | Digit `0`–`9` | Immediately move focus to `TIME_INPUT`, replace/start `time_text` with that digit, clear error (`time_modified=True`) |
| `QUICK_PRESETS` | `DOWN` / `UP` | `DOWN` -> `TIME_INPUT`; `UP` -> `TAB_BAR` |
| `TIME_INPUT` | Digit `0`–`9` | Append digit (max sensible length: `5` chars e.g. `23:59`, no auto-advance!), clear error, set `time_modified=True` |
| `TIME_INPUT` | `:` | Append `:` if not already present and `time_text` has 1–2 digits (no auto-advance!), clear error, set `time_modified=True` |
| `TIME_INPUT` | `BACKSPACE` | Delete last character of `time_text`, clear error, set `time_modified=True` |
| `TIME_INPUT` | `RIGHT` | Move focus to `SELECTOR` if `is_selector_active(draft)` is `True` |
| `TIME_INPUT` | `UP` / `DOWN` | Step numeric value up/down within valid range (e.g., `+1`/`-1` minute or hour; in `H:MM` steps minutes by 1 with hour carry/borrow); if `time_text` is empty `""`, initialize to `"1"` (`min`) in `RELATIVE` or the next upcoming whole hour (e.g. `21:00` at `20:24`) in `EXACT`; set `time_modified=True` |
| `TIME_INPUT` | Any other letter (except `M`) | Ignored without error (`FR-009`) |
| `SELECTOR` | `UP` / `DOWN` | Toggle `"min"` <-> `"hr"` (Relative) or `"AM"` <-> `"PM"` (Exact, setting `period_touched=True`); set `time_modified=True` |
| `SELECTOR` | `LEFT` | Move focus back to `TIME_INPUT` |
| `ACTION_LIST` | `UP` / `DOWN` | Move selection across `Shutdown`, `Restart`, `Sleep`, `Lock` (wrapping) |

## 3. Module Boundary Contracts (`src/smart_power/tui/`)

- **`tui/theme.py`**:
  - MUST preserve all 10 existing palette constants (`BACKGROUND`, `BORDER_BLUE`, `ACCENT_BLUE`, `PRIMARY_TEXT`, `DIM_TEXT`, `TITLE_PURPLE`, `WARNING_ORANGE`, `SUCCESS_GREEN`, `ERROR_RED`, `COUNTDOWN_BIG`).
  - MAY add derived tints (`SURFACE_BG`, `BORDER_DIM`, `FOCUS_BG`, `MUTED_TEXT`) and paired Unicode/ASCII glyph dictionaries using `\uXXXX` escapes so the file remains pure 7-bit ASCII.
  - Exposes `supports_unicode(console) -> bool`.
- **`tui/composer.py`**:
  - Pure Python, zero `rich`/`msvcrt` imports.
  - Exposes `ComposerFocus`, `QuickPreset`, `QUICK_PRESETS`, `ComposerDraft`, `ComposerPreview`, `is_selector_active(draft)`, `parse_composer_time(draft, now)`, `draft_from_schedule(schedule, actions, now)`, `handle_composer_key(draft, key, actions_count, now)`.
- **`tui/components.py`**:
  - Exposes `CountdownVisualState`, `countdown_visual_state(schedule, remaining)`, `big_digits(text, style, unicode_ok)`, `progress_bar(ratio, width, frame, state, unicode_ok)`, `pulse_indicator(frame, state, unicode_ok)`, `screen_frame(body, title, hints, now, console_size, border_style, unicode_ok, compact_title)`.
  - Guarantees full black background (`on #000000`) across the frame and switches to compact fallback when `width < 80 or height < 24`.
- **`tui/views.py`**:
  - Exposes `home_idle_view`, `home_active_view`, `setup_view`, `review_view`, `conflict_view`, `confirm_cancel_view`, `arming_cue_view`, `status_view`, `error_view`.
  - Every error/failure view MUST display `Log file: <path>` (`FR-022`).
- **Untouched Core & Worker (`FR-025`)**:
  - `core/models.py`, `core/storage.py`, `core/timing.py`, `core/logging_utils.py`, `actions/*`, `worker.py`, `main.py` MUST NOT be altered.
  - Only `src/smart_power/__init__.py` bumps `__version__ = "0.2.0"`.
