# Phase 0 Research: TUI Polish, Input Discipline & UX Fixes (`v0.2.1`)

**Feature**: `004-tui-polish-ux-fixes` | **Date**: 2026-12-14

## 1. Layout-Independent Shortcuts & Localized Digits on Windows (`FR-003`)

- **Decision**: Add a pure helper `normalize_key_char(ch: str) -> str` invoked by `_read_key()` in `src/smart_power/tui/app.py` with a three-step pipeline:
  1. Fast path: ASCII characters (`ord(ch) < 128`) pass through untouched with zero OS overhead.
  2. Unicode decimal digits (e.g., Persian `U+06F0..U+06F9`, Arabic-Indic `U+0660..U+0669`): convert via `unicodedata.digit(ch, None)` to ASCII `"0"`–`"9"`.
  3. Non-ASCII letters (e.g., Persian `'ض'`/`'ث'`/`'ز'`/`'د'`/`'ئ'`/`'غ'`/`'ر'` or any other Windows non-Latin layout): call Win32 `user32.VkKeyScanExW(ch, hkl)` across `[foreground_hkl, *GetKeyboardLayoutList()]` with explicit 64-bit `argtypes`/`restype` (`c_void_p` for `HKL`), returning `chr(vk)` whenever `0x41 <= (vk & 0xFF) <= 0x5A`; fall back to a compact verified Persian shortcut dict (`\u0636: "Q"`, `\u062b: "E"`, `\u0632: "C"`, `\u062f: "N"`, `\u0626: "M"`, `\u063a: "Y"`, `\u0631: "V"`) so unit tests and restricted consoles stay 100% deterministic.
- **Empirical Verification (on this Windows 11 host)**:
  - `MapVirtualKeyExW(vk, 2, 0x4290429)` does NOT return Persian characters for the installed Persian layout (`0x4290429`), whereas `VkKeyScanExW` verified 7/7 exact virtual-key mappings: `0x0636 -> 'Q'`, `0x062b -> 'E'`, `0x0632 -> 'C'`, `0x062f -> 'N'`, `0x0626 -> 'M'`, `0x063a -> 'Y'`, `0x0631 -> 'V'`.
  - Scanning `GetKeyboardLayoutList()` after the foreground HKL protects against Windows Terminal / ConPTY reporting `0x409` on the console thread while the user types in Persian.
- **Alternatives considered**:
  - Replacing `msvcrt.getwch()` with `ReadConsoleInputW`: Rejected — higher complexity and heavier mocking surface when `VkKeyScanExW` + `unicodedata.digit` solves the problem cleanly in ~25 lines with zero new dependencies.
  - Hardcoding only Persian characters without `VkKeyScanExW`: Rejected — would fail on Russian, Arabic, Greek, or other non-Latin layouts.

## 2. Action Icons & Terminal Column Alignment (`FR-012`)

- **Decision**: Replace the generic geometric glyphs in `tui/theme.py` (`\u25a0`, `\u25c7`, `\u25c6`) with recognizable domain icons encoded as pure 7-bit ASCII `\uXXXX` / `\UXXXXXXXX` escapes, keeping `ASCII_GLYPHS` (`[X]`, `[R]`, `[Z]`, `[L]`) unchanged:
  - `action_shutdown`: `"\u23fb"` (`⏻`, IEC Power Symbol, verified `rich.cells.cell_len == 1`)
  - `action_restart`: `"\u21bb"` (`↻`, Clockwise Open Circle Arrow, verified `cell_len == 1`)
  - `action_sleep`: `"\u263e"` (`☾`, Last Quarter Moon, verified `cell_len == 1`)
  - `action_lock`: `"\U0001f512"` (`🔒`, Padlock, verified `cell_len == 2`)
- **Alignment Guarantee**: Render action icons in a fixed 2-cell slot (`icon + " " * max(0, 2 - cell_len(icon))`) inside `views.py` so `Shutdown`, `Restart`, `Sleep`, and `Lock` text labels align on the exact same vertical column regardless of whether the icon is 1 cell or 2 cells wide.
- **Alternatives considered**:
  - Using `\u26bf` (`⚿`, Squared Key, width 1) for Lock: Rejected — less immediately recognizable as a padlock than `🔒` in Windows Terminal, and 2-cell slot padding eliminates alignment drift cleanly.

## 3. High-Contrast Selection & Vertically Balanced Frame (`FR-010`, `FR-012`, `FR-013`)

- **Decision**:
  - **Vertical balance**: In `components.screen_frame()`, when `not size.is_compact` (`width >= 80` and `height >= 24`), compute a balanced frame height (`card_height = min(max(22, size.height - 2), 28)`) with `padding=(1, 2)` and vertically center the body inside the available interior (`Align.center(body, vertical="middle", height=body_height)`), while keeping `< 80x24` compact fallback unchanged.
  - **High-contrast selected controls**: In `theme.py`, retain all 10 core palette constants unchanged and upgrade derived selection tokens:
    - `FOCUS_BG = "#1d4ed8"` (vivid royal blue fill vs. old near-black `#172554`)
    - `ACTIVE_PILL_BG = "#38bdf8"` + `ACTIVE_PILL_FG = "#000000"` (high-contrast inverted sky-blue pill with bold black text for focused/selected tabs, presets, and inputs)
    - `MUTED_TEXT = "#64748b"` for unselected options (clear separation from selected bold white/inverted pills)
  - **Slightly larger visual presence**: Terminals cannot alter per-element pixel font size; render selected tabs/presets/selectors/rows with fuller horizontal padding (`"  Relative  "`, `" 15m "`), wider highlight bars, and clean blank separator rows between Setup sections, while removing ONLY the redundant `Remaining HH:MM:SS` readout on `home_active_view` and the `[power]`/`[safe]` tags on `Setup / Edit` (preserving helpful guidance labels such as `(M to switch)`, `(min/hr)`/`(H:MM)`/`(24h)`, input hints, action descriptions, and footer hints).

## 4. Armed 2-Second Pause vs. Indefinite Post-Action Status Wait (`FR-008`, `FR-009`)

- **Decision**:
  - Update `SmartPowerApp.__init__(..., arming_cue_seconds: float = 2.0)` (removing the `min(0.9, ...)` clamp) and wait using `_read_key(timeout=self.arming_cue_seconds)` instead of `time.sleep(...)`. This displays `Armed:` for 2 full seconds AND dismisses immediately if the user presses any key (or exits cleanly on `Ctrl+C`), while keeping unit tests fast via `arming_cue_seconds=0.0`.
  - Add `_wait_for_keypress()` (`while not _read_key(timeout=0.5): pass`) for `_show_finished_schedule()`, `SCHEDULE ENDED`, `CANCELLED` (`_stop_schedule(show_panel=True)`), and fatal/spawn error views so status screens never auto-vanish during Sleep/Lock or before the user reads them.

## 5. Continuous Progress Bar on Action-Only Edit (`FR-014`)

- **Decision**: Preserve `created_at_iso = live_existing.created_at_iso` in `SmartPowerApp._loop()` when `draft.editing_schedule_id is not None and not draft.time_modified and live_existing is not None`. When creating a new schedule or when `draft.time_modified` is `True`, continue using `now.isoformat(timespec="seconds")`.
- **Rationale**: Requires zero schema or core changes (`FR-015`), keeps `home_active_view()`'s existing `(now - created_datetime) / (target_datetime - created_datetime)` formula intact, and maintains smooth visual progress continuity (`40% -> 41%`) when only the power action is changed.
