# Interface Contracts: TUI v0.2.1 Input Discipline, Layout & Persistence

**Feature**: `004-tui-polish-ux-fixes` | **Date**: 2026-12-14

## 1. Strict `SETUP` Navigation & Key Contract (`src/smart_power/tui/composer.py`)

| Focused Section | Key | Contracted Behavior |
|---|---|---|
| Any focus | `TAB`, `SPACE` | Advance through main sections ONLY (`TAB_BAR` -> `QUICK_PRESETS` [Relative] -> `TIME_INPUT` -> `ACTION_LIST` -> `TAB_BAR`). Never stops on `SELECTOR`. If currently on `SELECTOR`, advances to `ACTION_LIST`. |
| Any focus | `SHIFT_TAB` | Step backward through the same main section cycle. If currently on `SELECTOR`, steps back to `QUICK_PRESETS` (Relative) or `TAB_BAR` (Exact). |
| Any focus | `M` / `m` (any OS layout) | Switch tab `RELATIVE` <-> `EXACT` (`FR-003`). |
| `TAB_BAR` | `LEFT` / `RIGHT` | Switch tab `RELATIVE` <-> `EXACT`. |
| `TAB_BAR` | `UP` / `DOWN` | **No-op** (MUST NOT leave `TAB_BAR` per `FR-001`). |
| `QUICK_PRESETS` | `LEFT` / `RIGHT` | Move preset highlight across `15m`, `30m`, `1h`, `1h 30m`, `2h` and immediately apply selected preset to `time_text` + `unit` (`time_modified=True`). |
| `QUICK_PRESETS` | `UP` / `DOWN` | **No-op** (MUST NOT jump to `TAB_BAR` or `TIME_INPUT` per `FR-001`). |
| `QUICK_PRESETS` | Digit `0`–`9` (or localized `۰`–`۹`) | Immediately move focus to `TIME_INPUT`, set `time_text = digit`, set `time_modified=True`. |
| `QUICK_PRESETS` | `ENTER` | If `not draft.time_text.strip()`: apply `QUICK_PRESETS[draft.preset_index]` (`time_text`, `unit`, `time_modified=True`) then validate & submit -> `REVIEW`. If `draft.time_text.strip()` is non-empty (e.g. custom `"25"`): preserve custom duration and validate & submit -> `REVIEW` (`FR-004`). |
| `TIME_INPUT` | `RIGHT` | Move focus to `SELECTOR` iff `is_selector_active(draft)` is `True`; else no-op (`FR-002`). |
| `TIME_INPUT` | `UP` / `DOWN` | Step numeric value cleanly within range (including 4-digit `Exact` `"1234"` -> `"12:35"` with `11:59 <-> 12:00` `AM`/`PM` flip). Never leaves `TIME_INPUT`. |
| `TIME_INPUT` | Digits `0`–`9` (or localized `۰`–`۹`) | Append digit: in `EXACT` without `:`, max 4 digits (`HHMM`); with `:`, max 5 chars (`HH:MM`). In `RELATIVE` without `:`, max 4 digits (`1440`); with `:`, max 5 chars (`24:00`). |
| `SELECTOR` | `UP` / `DOWN` | Toggle `min`/`hr` or `AM`/`PM` (`period_touched=True`, `time_modified=True`). |
| `SELECTOR` | `LEFT` | Return focus to `TIME_INPUT` (`FR-002`). |
| `ACTION_LIST` | `UP` / `DOWN` | Move power action selection (`Shutdown`, `Restart`, `Sleep`, `Lock`) wrapping within `ACTION_LIST`. |

## 2. Layout-Independent Input Contract (`src/smart_power/tui/app.py`)

- `normalize_key_char(ch: str) -> str`:
  - ASCII chars (`ord(ch) < 128`) -> returned as-is.
  - Unicode decimal digits (`۰`–`۹`, `٠`–`٩`) -> normalized to ASCII `"0"`–`"9"`.
  - Non-ASCII letters -> mapped to uppercase ASCII Latin shortcut via Win32 `VkKeyScanExW` across active foreground HKL and installed `GetKeyboardLayoutList()` HKLs, with deterministic Persian fallback (`\u0636->Q`, `\u062b->E`, `\u0632->C`, `\u062f->N`, `\u0626->M`, `\u063a->Y`, `\u0631->V`).
  - `_read_key()` invokes `normalize_key_char()` on all non-control characters so `N`, `Q`, `E`, `C`, `M`, `Y`, `V` and digits work identically on English and Persian/non-Latin layouts (`FR-003`).

## 3. Confirmation, Status Persistence & Progress Contract (`src/smart_power/tui/app.py`)

- **`Armed` cue (`FR-008`)**:
  - Default `arming_cue_seconds = 2.0` (no `0.9s` cap).
  - Waits via `_read_key(timeout=self.arming_cue_seconds)`: remains visible for 2 full seconds when idle, and transitions immediately to Active `HOME` if any key is pressed.
- **Post-action & finished status screens (`FR-009`)**:
  - `_wait_for_keypress()` polls `_read_key(timeout=0.5)` until a non-empty key is received (or `Ctrl+C` raises `KeyboardInterrupt`).
  - Used by `_show_finished_schedule()`, `SCHEDULE ENDED`, `_stop_schedule(show_panel=True)` (`CANCELLED`), `spawn_worker` error panel, and top-level `run()` error panel.
- **Edit progress continuity (`FR-014`)**:
  - Action-only edit (`draft.editing_schedule_id is not None and not draft.time_modified and live_existing is not None`) persists `created_at_iso = live_existing.created_at_iso`.
  - Create or time-modified edit persists `created_at_iso = now.isoformat(timespec="seconds")`.

## 4. Layout, Declutter & Visual Contrast Contract (`tui/components.py`, `tui/views.py`, `tui/theme.py`)

- **`components.screen_frame()` (`FR-010`)**:
  - For `width >= 80` and `height >= 24`: renders a vertically balanced frame (`card_height = min(max(22, size.height - 2), 28)`, `padding=(1, 2)`, `inner_width = card_width - 6` so horizontal dividers never wrap or clip) with body content centered **both horizontally and vertically** (`Align.center(body, vertical="middle", height=body_height, style=base_style)` — never `Align(body, ...)` which defaults to `align="left"`).
  - **Session-level alternate screen (`app.py`)**: `_loop()` MUST maintain a single persistent `Live(..., auto_refresh=False, screen=True)` session across all screens (`Idle Home`, `Active Home`, `Setup`, `Review`, `Armed`, `Conflict`, `Confirm Cancel`, `Status / Error`) so Rich always overwrites in-place via `Control.home()` (eliminating `LiveRender.position_cursor()`'s destructive bottom-to-top `ERASE_IN_LINE` lower-half flicker AND avoiding alt-screen exit/re-enter blinks between screens). Repeated `console.clear()` calls on keypresses and screen transitions MUST be removed; clear ONLY once when terminal dimensions change (`resize`) so no stale frame artifacts remain, and restore the user's terminal cleanly on exit (`Q` or `Ctrl+C`).
  - Below `80x24`: preserves compact fallback without broken borders.
- **`views.home_active_view()` (`FR-011`)**:
  - MUST NOT include the redundant `Remaining HH:MM:SS` text; large `big_digits` countdown is the sole remaining-time display.
- **`views.setup_view()` (`FR-012`, `FR-013`)**:
  - Clean blank-line separation between Tab Bar, Quick row, Time/Preview block, and Action list.
  - Removes ONLY the `[power]`/`[safe]` tags (and no misleading active highlight on `Quick` when `Duration` does not match per `FR-005`), while preserving helpful guidance labels (`(M to switch)` beside tabs, `(min/hr)`/`(H:MM)`/`(24h)` on the selector, input hints, action descriptions, and footer hints).
  - High-contrast padded pills/bars using `ACTIVE_PILL_BG`/`ACTIVE_PILL_FG` and `FOCUS_BG` vs. `MUTED_TEXT`.
  - Renders `⏻`, `↻`, `☾`, `🔒` (with ASCII fallback `[X]`, `[R]`, `[Z]`, `[L]`) in a fixed 2-cell aligned icon column.
- **Untouched Core (`FR-015`)**: `core/*`, `actions/*`, `worker.py`, `main.py` remain 100% unmodified; `__version__` bumped to `"0.2.1"`.
