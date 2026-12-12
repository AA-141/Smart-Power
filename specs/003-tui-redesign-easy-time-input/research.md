# Phase 0 Research: TUI Redesign & Effortless Time Input (`v0.2.0`)

**Feature**: `003-tui-redesign-easy-time-input` | **Date**: 2026-12-12

## 1. Visual Richness & Zero-Flicker Rendering Without New Dependencies

- **Decision**: Keep `rich` as the sole third-party UI library and render all screens through a shared `screen_frame()` builder and a flicker-free `rich.live.Live(..., auto_refresh=False)` loop (replacing repeated `console.clear()` calls).
- **Rationale**:
  - Constitution IV forbids unnecessary third-party dependencies (`textual`, `prompt_toolkit`, `pyfiglet`, etc. would bloat install size and break the lightweight single-dependency footprint).
  - The main reason the 0.1.1 TUI looked "plain and dry" was not a limitation of `rich`, but minimal usage: plain `Table.grid` inside a small uncentered `Panel` with `console.clear()` on every keystroke, no full-frame black backdrop, no big block digits, no progress bar, no tabs, and no icons.
  - `rich` natively supports full-bleed styled frames (`style="on #000000"`), rounded/heavy box borders, multi-column grids, aligned cards, custom 3-line/5-line block-digit rendering via `Text`, and flicker-free in-place updates via `Live(auto_refresh=False)`.
- **Alternatives considered**:
  - Adopting `textual`: Rejected — introduces a large async framework dependency, changes the synchronous `msvcrt` test harness completely, and violates Constitution IV (Dependency Economy).
  - Adding `pyfiglet` for large countdown digits: Rejected — unnecessary external dependency for only 11 characters (`0`–`9` and `:`). A 35-line pure-Python glyph map in `tui/components.py` gives crisp block digits with an automatic ASCII fallback.

## 2. Subtle Countdown Animation & Low Idle Resource Usage

- **Decision**: Drive the active `Home` countdown dashboard with a 4 Hz (250 ms) animation tick combined with 1-second `math.ceil()` countdown tracking, redrawing only when the displayed second changes, the animation frame index advances, or a key is pressed.
- **Rationale**:
  - Keeps 0.1.1's zero-second-skip guarantee (`math.ceil(max(0.0, remaining))`) intact (`FR-013`, `SC-004`).
  - 4 Hz (4 lightweight redraws/sec) is smooth enough for a subtle breathing pulse dot (`● ◉ ○ ◉`), a gentle progress bar active-edge shimmer, and final-minute/grace-period emphasis, while keeping idle CPU negligible (`FR-015`, Constitution VI).
  - Uses `_read_key(timeout=0.05)` (sleeping in 20 ms chunks inside `msvcrt.kbhit()` loop) so key response feels instant without busy-waiting.
- **Alternatives considered**:
  - 30–60 FPS animation loop: Rejected — unnecessary CPU wakeups and terminal I/O bandwidth for a background power timer; violates Constitution VI.
  - 1 Hz animation only: Rejected — feels stiff/jerky for a spinner or pulse; 4 Hz is the sweet spot between "alive" and "calm".

## 3. Windows Keyboard Input (`Tab`, `Space`, `Shift+Tab`, `M`, `Ctrl+C`)

- **Decision**: Extend `_read_key()` in `tui/app.py` to normalize:
  - `"\x03"` → `raise KeyboardInterrupt` (preserves 0.1.1 `F1` raw-mode guard)
  - `"\t"` → `"SHIFT_TAB"` if Win32 `GetKeyState(VK_SHIFT) & 0x8000` is set, else `"TAB"`
  - `" "` → `"SPACE"` (alias for next form section in `Setup / Edit`)
  - `"\x1b"` → check immediate ANSI CSI sequence `\x1b[Z` (Windows Terminal / ConPTY `Shift+Tab`) before returning `"ESC"`
  - `"\x08"` / `"\x7f"` → `"BACKSPACE"`
  - `"\x00"` / `"\xe0"` prefix → `"UP"`, `"DOWN"`, `"LEFT"`, `"RIGHT"`
- **Rationale**:
  - In Windows `msvcrt.getwch()`, `Shift+Enter` is indistinguishable from `Enter` (`"\r"`), which is why `Space` + `Tab` was chosen over `Shift+Enter`.
  - For `Shift+Tab`, checking Win32 `user32.GetKeyState(0x10)` via standard-library `ctypes` (plus `\x1b[Z` fallback) cleanly supports backward section navigation across CMD, PowerShell, and Windows Terminal without external libraries.
- **Alternatives considered**:
  - Switching to Win32 `ReadConsoleInputW`: Rejected — disproportionate complexity and harder to mock in unit tests compared to keeping `_read_key()` simple and testable.

## 4. Dynamic Time Entry Parsing & Pure Composer Separation

- **Decision**: Create a dedicated, I/O-free `src/smart_power/tui/composer.py` module for all `Setup / Edit` state, key handling, dynamic selector activation, and live preview parsing, while leaving `src/smart_power/core/timing.py` 100% untouched.
- **Rationale**:
  - `FR-025` requires zero changes to the core scheduling engine, and `tests/test_timing.py` verifies 0.1.1 core parsing contracts.
  - Separating composer logic from `app.py` and `views.py` keeps each module small, readable, and independently unit-testable (all edge cases—`7` vs `7:13`, `4` vs `16`, `0:15`, `24:01`, `time_modified=False` preserving `original_target`, digit typed while focused on `Quick`—can be verified directly in pure Python tests).
- **Alternatives considered**:
  - Modifying `core/timing.py` directly: Rejected — risks breaking 0.1.1 unit tests and couples TUI interactive draft state (`unit`, `period`, `period_touched`, `time_modified`) into the core layer (violates Constitution II layer separation).
  - Putting composer logic directly inside `tui/app.py`: Rejected — `app.py` is already 592 lines; adding composer state and parsing would turn it into an unmaintainable monolith.

## 5. Unicode vs. ASCII Fallback & Responsive 80x24 Layout

- **Decision**: Detect Unicode capability once per console (`encoding` UTF-8 check, overridable in tests) and provide paired `UNICODE_GLYPHS` / `ASCII_GLYPHS` tables in `tui/theme.py`. Enforce a minimum 80x24 full layout in `tui/components.py` with centered max-width (e.g., 78–84 cols) on large terminals and a clean compact fallback when `width < 80 or height < 24`.
- **Rationale**:
  - Windows Terminal and modern PowerShell support UTF-8 box drawing, block digits, and clean glyphs (`●`, `▸`, `━`), while legacy CMD / `cp1252` / `cp437` consoles can garble Unicode. Automatic ASCII fallback guarantees readability everywhere (`FR-023`, `Edge Cases`) and preserves `test_source_files_are_ascii_only` by encoding any Unicode glyphs via `\uXXXX` escapes in Python source files!
  - **Key takeaway for ASCII hygiene**: Keeping all `.py` source files pure 7-bit ASCII (using `\u2588`, `\u2501`, `\u25cf`, etc. inside `theme.py` / `components.py`) satisfies both rich Unicode rendering at runtime AND the existing `test_source_files_are_ascii_only` repository hygiene test!
