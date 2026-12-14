# Tasks: TUI Polish, Input Discipline & UX Fixes (`v0.2.1`)

**Input**: Design documents from `/specs/004-tui-polish-ux-fixes/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/tui-v2-1-contracts.md](contracts/tui-v2-1-contracts.md), [quickstart.md](quickstart.md)

**Tests**: Included (TDD-first per project workflow: write failing tests first in each user story, then implement minimally until green under `SMART_POWER_DRY_RUN=1`).

**Organization**: Tasks are grouped by user story (`US1`–`US4`) in priority order so each increment is independently implementable and testable while keeping `src/smart_power/core/`, `src/smart_power/actions/`, `src/smart_power/worker.py`, and `src/smart_power/main.py` 100% untouched (`FR-015`).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (`[US1]`, `[US2]`, `[US3]`, `[US4]`) on user-story phase tasks only
- Exact repository file paths are included in every task description

## Path Conventions

- **Source**: `src/smart_power/` (`__init__.py` and `tui/{theme,components,composer,views,app}.py`)
- **Tests**: `tests/` (`test_entrypoints.py`, `test_tui_components.py`, `test_tui_composer.py`, `test_tui_views.py`, `test_tui_app.py`)
- **Docs**: `README.md`, `CHANGELOG.md`, `specs/004-tui-polish-ux-fixes/`

---

## Phase 1: Setup (Baseline & Release Version)

**Purpose**: Confirm the existing 220-test `0.2.0` baseline is green and bump the package version to `0.2.1` before making behavioral changes.

- [x] T001 Run baseline suite `SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v` and confirm `src/smart_power/core/`, `src/smart_power/actions/`, `src/smart_power/worker.py`, and `src/smart_power/main.py` are clean and unmodified (`FR-015`)
- [x] T002 Bump `__version__ = "0.2.1"` in `src/smart_power/__init__.py` and update the version assertion in `tests/test_entrypoints.py` (`FR-015`)

---

## Phase 2: Foundational (Shared Visual Contrast & Icon Tokens)

**Purpose**: Prepare the shared palette contrast tokens and upgraded recognizable action icons in `src/smart_power/tui/theme.py` so every subsequent TUI view and test runs on the final `0.2.1` visual vocabulary.

**⚠️ CRITICAL**: Complete before User Story 4 UI rendering tasks; User Stories 1–3 have zero backend/schema blockers because `ActiveSchedule` and `state.json` remain unchanged (`FR-015`).

- [x] T003 [P] Add unit tests verifying high-contrast selection tokens (`FOCUS_BG`, `ACTIVE_PILL_BG`, `ACTIVE_PILL_FG`) and upgraded `UNICODE_GLYPHS` action icons (`\u23fb`, `\u21bb`, `\u263e`, `\U0001f512`) alongside unchanged `ASCII_GLYPHS` and existing 10 core palette constants in `tests/test_tui_components.py` (`FR-012`, `FR-013`)
- [x] T004 Update `src/smart_power/tui/theme.py` with `theme.FOCUS_BG`, `theme.ACTIVE_PILL_BG`, `theme.ACTIVE_PILL_FG`, `theme.UNICODE_GLYPHS["action_shutdown"]`, `theme.UNICODE_GLYPHS["action_restart"]`, `theme.UNICODE_GLYPHS["action_sleep"]`, and `theme.UNICODE_GLYPHS["action_lock"]` per `data-model.md` (`Theme Contrast & Icon Tokens`) using pure 7-bit ASCII `\uXXXX`/`\UXXXXXXXX` escapes (`FR-012`, `FR-013`)

**Checkpoint**: Baseline verified, version bumped to `0.2.1`, and shared `theme.py` tokens/icons ready.

---

## Phase 3: User Story 1 - Strict Keyboard Focus & Layout-Independent Shortcuts (Priority: P1) 🎯 MVP

**Goal**: Enforce strict `Tab`/`Space`/`Shift+Tab` cycling across main sections only (excluding `SELECTOR`, which is entered/exited exclusively via `Right`/`Left`), disable `Up`/`Down` cross-section jumps from `TAB_BAR` and `QUICK_PRESETS`, and make all letter shortcuts (`N`, `Q`, `E`, `C`, `M`, `Y`, `V`) and localized digits (`۰`–`۹`) work regardless of active OS keyboard layout (`FR-001`–`FR-003`).

**Independent Test**: Run `SMART_POWER_DRY_RUN=1 python -m unittest tests.test_tui_composer tests.test_tui_app -v` and confirm 100% of main-section moves use `Tab`/`Space`/`Shift+Tab`, `Up`/`Down` never jump out of `TAB_BAR`/`QUICK_PRESETS`, `SELECTOR` is reachable only via `Right`/`Left`, and Persian shortcuts/digits trigger identical behavior to English.

### Tests for User Story 1 (TDD — Write FIRST, ensure they FAIL)

- [x] T005 [P] [US1] Update existing focus-cycle assertions and add strict navigation tests (`TAB`/`SPACE`/`SHIFT_TAB` skipping `SELECTOR`, `TAB`/`SPACE`/`SHIFT_TAB` leaving `SELECTOR` cleanly to `ACTION_LIST` or `QUICK_PRESETS`/`TAB_BAR`, `UP`/`DOWN` no-ops on `TAB_BAR` and `QUICK_PRESETS`, and `RIGHT`/`LEFT` exclusive entry/exit for active `SELECTOR`) in `tests/test_tui_composer.py` (`FR-001`, `FR-002`)
- [x] T006 [P] [US1] Add unit and integration tests for `normalize_key_char()` (ASCII passthrough, Persian/Arabic digits `۰`–`۹` -> `0`–`9`, Persian shortcuts `\u0636`->`Q`, `\u062b`->`E`, `\u0632`->`C`, `\u062f`->`N`, `\u0626`->`M`, `\u063a`->`Y`, `\u0631`->`V`, and Win32 `VkKeyScanExW` lookup) and update existing `0.2.0` single-`TAB` `TIME_INPUT` -> `ACTION_LIST` key sequences in `tests/test_tui_app.py` (`FR-002`, `FR-003`)

### Implementation for User Story 1

- [x] T007 [US1] Update `_focus_cycle()` and `handle_composer_key()` in `src/smart_power/tui/composer.py` to exclude `ComposerFocus.SELECTOR` from `ComposerDraft.focus` main-section cycling per `data-model.md` (`Focus Cycle Model`) and `contracts/tui-v2-1-contracts.md`, handle `TAB`/`SPACE`/`SHIFT_TAB` from `ComposerFocus.SELECTOR`, and make `UP`/`DOWN` no-ops on `TAB_BAR` and `QUICK_PRESETS` (`FR-001`, `FR-002`)
- [x] T008 [US1] Implement pure `normalize_key_char()` (ASCII fast-path, `unicodedata.digit`, 64-bit Win32 `user32.VkKeyScanExW` across foreground + `GetKeyboardLayoutList()` HKLs with deterministic Persian fallback) and invoke it in `_read_key()` in `src/smart_power/tui/app.py` per `research.md` and `contracts/tui-v2-1-contracts.md` (`FR-003`)

**Checkpoint**: User Story 1 (MVP) is complete and independently verifiable under both English and Persian keyboard layouts.

---

## Phase 4: User Story 2 - Reliable Quick Presets & 4-Digit Exact Time Shorthand (Priority: P1)

**Goal**: Make `Enter` on `QUICK_PRESETS` immediately apply the highlighted preset when `Duration` is empty while preserving a manually typed custom duration, avoid misleading active preset highlights when `Duration` does not match a preset, and accept 4-digit colonless `HHMM` input in `Exact` mode only (rejecting ambiguous 3-digit `Exact` inputs while keeping `Relative` plain numeric minutes unambiguous) (`FR-004`–`FR-007`).

**Independent Test**: Run `SMART_POWER_DRY_RUN=1 python -m unittest tests.test_tui_composer tests.test_tui_views -v` and confirm clearing `Duration` + `Enter` on `15m` submits immediately, custom `"25"` is preserved when returning to `Quick` without toggling, `Exact` accepts `1234`/`0930`/`1630`/`0015`/`0000` and rejects `143`/`030`/`2500`/`1275`, and `Relative` `1200` + `min` remains `20h`.

### Tests for User Story 2 (TDD — Write FIRST, ensure they FAIL)

- [x] T009 [P] [US2] Add unit tests for smart `Enter` on `QUICK_PRESETS` (empty `time_text` applies highlighted preset e.g. `15m` and returns `"SUBMIT"`; non-empty custom `"25"` is preserved on `Enter`), `Exact` 4-digit `HHMM` (`1234`, `0930`, `1630`, `0015`, `0000`), `Exact` 4-digit `UP`/`DOWN` stepping (`1234 + UP -> 12:35`, `1159 + UP -> 12:00` with `AM`/`PM` flip), 3-digit `Exact` rejection (`143`, `030`), invalid 4-digit bounds (`2500`, `1275`), and `Relative` 4-digit plain minutes (`1200` + `min` = `20h`) in `tests/test_tui_composer.py` (`FR-004`, `FR-006`, `FR-007`)
- [x] T010 [P] [US2] Add unit tests confirming `setup_view()` renders no active preset highlight on `Quick` when `Duration` is empty or manually set to a non-preset value while focus is away from `Quick`, and highlights the focused preset when focus returns to `Quick` in `tests/test_tui_views.py` (`FR-005`)

### Implementation for User Story 2

- [x] T011 [US2] Update `handle_composer_key()`, `is_selector_active()`, `parse_composer_time()`, and `_step_time_value()` in `src/smart_power/tui/composer.py` to implement smart `Enter` on `QUICK_PRESETS` (`FR-004`) and enforce `ComposerDraft.time_text` and `ComposerPreview.selector_active` rules per `data-model.md` (`Exact Four-Digit HHMM Validation Matrix`) including 4-digit `Exact` parsing/stepping, 3-digit `Exact` rejection hint, and max-4-digit colonless input (`FR-006`, `FR-007`)
- [x] T012 [US2] Refine `QUICK_PRESETS` highlight rendering in `setup_view()` in `src/smart_power/tui/views.py` so cleared or non-matching custom durations never display a stale active preset highlight while focus is elsewhere (`FR-005`)

**Checkpoint**: User Stories 1 and 2 both pass independently with full quick-preset recovery and 4-digit `Exact` shorthand.

---

## Phase 5: User Story 3 - Readable Confirmation & Persistent Post-Action Messages (Priority: P1)

**Goal**: Keep the `Armed` confirmation screen visible for 2 full seconds (while allowing immediate dismissal on any keypress) and keep every post-action, finished, cancelled, and error status screen visible indefinitely until the user presses a key (`FR-008`, `FR-009`).

**Independent Test**: Run `SMART_POWER_DRY_RUN=1 python -m unittest tests.test_tui_app tests.test_tui_views -v` and verify `Armed` waits via `_read_key(timeout=2.0)` (auto-continuing at 2s or immediately on keypress) and finished/ended/cancelled/error screens remain visible across empty timeouts until a key is pressed (with clean `Ctrl+C` exit).

### Tests for User Story 3 (TDD — Write FIRST, ensure they FAIL)

- [x] T013 [P] [US3] Add integration tests for default `arming_cue_seconds == 2.0`, `_read_key(timeout=2.0)` wait on `Armed` (both full-timeout auto-transition and early keypress skip), and indefinite `_wait_for_keypress()` loop (ignoring empty timeouts until a keypress, and returning `0` cleanly on `KeyboardInterrupt`) across `_show_finished_schedule()`, `SCHEDULE ENDED`, `CANCELLED`, `spawn_worker()` error, and `run()` error screens (updating any existing test stubs that hit status screens to supply a dismiss key) in `tests/test_tui_app.py` (`FR-008`, `FR-009`)
- [x] T014 [P] [US3] Add unit tests verifying `arming_cue_view()` displays a keypress-skip hint and `status_view()` displays `"Press any key to continue."` in `tests/test_tui_views.py` (`FR-008`, `FR-009`)

### Implementation for User Story 3

- [x] T015 [US3] Update `SmartPowerApp` in `src/smart_power/tui/app.py` to set default `arming_cue_seconds = 2.0`, replace `time.sleep(min(0.9, ...))` with `_read_key(timeout=self.arming_cue_seconds)` on `Armed`, add `_wait_for_keypress()` polling `_read_key(timeout=0.5)`, and use `_wait_for_keypress()` in `_show_finished_schedule()`, `SCHEDULE ENDED`, `_stop_schedule(show_panel=True)`, `spawn_worker()`, and `run()` per `contracts/tui-v2-1-contracts.md` (`FR-008`, `FR-009`)
- [x] T016 [US3] Update `arming_cue_view()` footer hint in `src/smart_power/tui/views.py` to indicate the countdown starts automatically or immediately on any keypress (`FR-008`)

**Checkpoint**: All P1 user stories (`US1`–`US3`) are complete and independently verified.

---

## Phase 6: User Story 4 - Mature Minimal Layout, Meaningful Icons, High-Contrast Selection & Continuous Edit Progress (Priority: P2)

**Goal**: Give standard `>= 80x24` terminals a vertically balanced frame height, remove the redundant `Remaining` readout on active `Home`, remove ONLY the `[power]`/`[safe]` tags on `Setup / Edit` while keeping helpful guidance labels intact, increase selection contrast/padding, align upgraded action icons in a fixed 2-cell column, and preserve continuous progress on action-only edits (`FR-010`–`FR-014`).

**Independent Test**: Run `SMART_POWER_DRY_RUN=1 python -m unittest tests.test_tui_components tests.test_tui_views tests.test_tui_app -v` and confirm `>= 22`-row balanced frame at `80x24`, compact `< 80x24` fallback intact, zero `Remaining` duplicate, `[power]`/`[safe]` removed while `(M to switch)`/`(min/hr)`/hints remain, aligned 2-cell action icons, high-contrast selection styles, and `~40%` progress continuity when editing only the action.

### Tests for User Story 4 (TDD — Write FIRST, ensure they FAIL)

- [x] T017 [P] [US4] Add unit tests verifying `screen_frame()` produces a vertically balanced height (`22` rows at `80x24`, up to `28` rows on taller terminals) with single-line non-wrapping horizontal dividers (`inner_width = card_width - 6` for `padding=(1, 2)`) while preserving compact `< 80x24` fallback without broken borders in `tests/test_tui_components.py` (`FR-010`)
- [x] T018 [P] [US4] Add unit tests verifying `home_active_view()` omits redundant `Remaining` text, `setup_view()` removes ONLY `[power]`/`[safe]` tags while keeping helpful guidance labels (`(M to switch)`, `(min/hr)`/`(H:MM)`/`(24h)`, input hints, action descriptions, footer hints), renders high-contrast padded selected tabs/presets/controls (`ACTIVE_PILL_BG`/`ACTIVE_PILL_FG`/`FOCUS_BG`), and aligns `⏻`/`↻`/`☾`/`🔒` icons in a fixed 2-cell column in `tests/test_tui_views.py` (`FR-011`, `FR-012`, `FR-013`)
- [x] T019 [P] [US4] Add integration tests verifying editing only the power action on a 40%-elapsed active schedule preserves `ActiveSchedule.created_at_iso` (keeping `~40%` progress continuity), whereas editing time resets `ActiveSchedule.created_at_iso` to `now` (`0%` progress) in `tests/test_tui_app.py` (`FR-014`)

### Implementation for User Story 4

- [x] T020 [US4] Update `screen_frame()` in `src/smart_power/tui/components.py` to use balanced vertical frame sizing (`card_height = min(max(22, size.height - 2), 28)`, `padding=(1, 2)`, `inner_width = card_width - 6` for single-line dividers, and vertically centered body via `Align.center(..., vertical="middle")`) for `>= 80x24` terminals while preserving `< 80x24` compact fallback (`FR-010`)
- [x] T021 [US4] Update `home_active_view()`, `setup_view()`, `review_view()`, and action-icon rendering in `src/smart_power/tui/views.py`: drop redundant `Remaining` text (`FR-011`), remove ONLY `[power]`/`[safe]` tags while preserving helpful guidance labels (`(M to switch)`, `(min/hr)`/`(H:MM)`/`(24h)`, input hints, action descriptions, footer hints) (`FR-012`), add clean blank-line section separation and high-contrast padded selected pills/bars using `theme.FOCUS_BG`, `theme.ACTIVE_PILL_BG`, and `theme.ACTIVE_PILL_FG` (`FR-013`), and pad action icons into a fixed 2-cell slot via `rich.cells.cell_len` (`FR-012`)
- [x] T022 [US4] Update `SmartPowerApp._loop()` confirmation branch in `src/smart_power/tui/app.py` to preserve `ActiveSchedule.created_at_iso` alongside `ActiveSchedule.target_time_iso` on action-only edits (`draft.editing_schedule_id is not None and not draft.time_modified and live_existing is not None`) per `data-model.md` (`Continuous Progress Baseline`), resetting `ActiveSchedule.created_at_iso` to `now` on new schedules or time-modified edits (`FR-014`)

**Checkpoint**: All four user stories (`US1`–`US4`) are implemented and independently tested.

---

## Phase 7: Polish & Cross-Cutting Verification

**Purpose**: Sync user-facing documentation for `0.2.1` and run full regression, ASCII hygiene, scope-protection, and quickstart verification.

- [x] T023 [P] Update `README.md` and `CHANGELOG.md` for release `0.2.1` documenting strict `Tab`/`Space` + `Right`/`Left` selector navigation, Persian/non-English layout support, 4-digit `Exact` `HHMM` shorthand, 2-second skippable `Armed` screen, indefinite post-action status wait, upgraded icons, high-contrast selection, and continuous edit progress
- [x] T024 Run full verification suite (`SMART_POWER_DRY_RUN=1 python -m unittest discover tests -v`), verify 0 failures/errors/skips and 100% pure 7-bit ASCII `.py` files, confirm `git diff --name-only` leaves `src/smart_power/core/`, `src/smart_power/actions/`, `src/smart_power/worker.py`, and `src/smart_power/main.py` untouched (`FR-015`), and verify all checks in `specs/004-tui-polish-ux-fixes/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — starts immediately (`T001` -> `T002`).
- **Phase 2 (Foundational)**: Depends on Phase 1 (`T003` -> `T004`).
- **Phase 3 (US1 — P1 MVP)**: Depends on Phase 1 (can run independently of Phase 2; `T005` & `T006` in parallel -> `T007` & `T008`).
- **Phase 4 (US2 — P1)**: Depends on Phase 3 (`T007` in `composer.py`) to avoid merge overlap on `handle_composer_key()` (`T009` & `T010` in parallel -> `T011` & `T012`).
- **Phase 5 (US3 — P1)**: Depends on Phase 3 (`T008` in `app.py`) to avoid overlap on `_read_key()` (`T013` & `T014` in parallel -> `T015` & `T016`).
- **Phase 6 (US4 — P2)**: Depends on Phase 2 (`theme.py`), Phase 4 (`views.py`), and Phase 5 (`app.py`, `views.py`) (`T017`, `T018`, `T019` in parallel -> `T020`, `T021`, `T022`).
- **Phase 7 (Polish)**: Depends on all user stories (`T023` -> `T024`).

### User Story Dependencies

- **US1 (P1)**: Independent MVP — modifies `composer.py` focus/key discipline and `app.py` `normalize_key_char()`.
- **US2 (P1)**: Builds cleanly on US1's `composer.py` key handler; independently testable via `test_tui_composer.py` and `test_tui_views.py`.
- **US3 (P1)**: Builds cleanly on US1's `_read_key()` in `app.py`; independently testable via `test_tui_app.py` and `test_tui_views.py`.
- **US4 (P2)**: Uses Phase 2 `theme.py` tokens across `components.py` and `views.py`, plus `created_at_iso` preservation in `app.py`; independently testable across components, views, and app suites.

### Parallel Opportunities

- **Within US1**: `T005` (`tests/test_tui_composer.py`) and `T006` (`tests/test_tui_app.py`) run in parallel; `T007` (`composer.py`) and `T008` (`app.py`) touch different files and can run in parallel once their respective tests are written.
- **Within US2**: `T009` (`tests/test_tui_composer.py`) and `T010` (`tests/test_tui_views.py`) run in parallel; `T011` (`composer.py`) and `T012` (`views.py`) touch different files.
- **Within US3**: `T013` (`tests/test_tui_app.py`) and `T014` (`tests/test_tui_views.py`) run in parallel; `T015` (`app.py`) and `T016` (`views.py`) touch different files.
- **Within US4**: `T017` (`tests/test_tui_components.py`), `T018` (`tests/test_tui_views.py`), and `T019` (`tests/test_tui_app.py`) run in parallel; `T020` (`components.py`), `T021` (`views.py`), and `T022` (`app.py`) touch different files.

---

## Parallel Example: User Story 4

```text
# Write all US4 tests in parallel first (TDD red phase):
T017 [P] [US4] Frame vertical balance tests in tests/test_tui_components.py
T018 [P] [US4] Active/Setup view declutter, contrast & icon tests in tests/test_tui_views.py
T019 [P] [US4] Action-only edit progress continuity tests in tests/test_tui_app.py

# Implement across separate files once tests fail as expected (TDD green phase):
T020 [US4] Balanced screen_frame() height in src/smart_power/tui/components.py
T021 [US4] Active/Setup view updates in src/smart_power/tui/views.py
T022 [US4] Continuous created_at_iso preservation in src/smart_power/tui/app.py
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 (`T001`–`T002`) and verify baseline.
2. Complete Phase 3 (`T005`–`T008`) — strict navigation discipline + Persian/non-Latin keyboard layout support.
3. **STOP and VALIDATE**: Run `tests.test_tui_composer` and `tests.test_tui_app` to confirm US1 passes independently.

### Incremental Delivery

1. Phase 1 + Phase 2 (`T001`–`T004`) -> Baseline, `0.2.1` version bump, shared theme tokens/icons.
2. Phase 3 (`US1`: `T005`–`T008`) -> Strict focus & international keyboard layouts (MVP).
3. Phase 4 (`US2`: `T009`–`T012`) -> Smart `Quick` `Enter` & 4-digit `Exact` `HHMM` shorthand.
4. Phase 5 (`US3`: `T013`–`T016`) -> 2-second skippable `Armed` & indefinite post-action status wait.
5. Phase 6 (`US4`: `T017`–`T022`) -> Balanced vertical layout, `[power]`/`[safe]`-only declutter (preserving helper labels), high-contrast selection, aligned icons & continuous edit progress.
6. Phase 7 (`T023`–`T024`) -> Docs update (`README.md`, `CHANGELOG.md`), full dry-run verification, ASCII hygiene & untouched-core gate.

---

## Notes

- Every `[P]` task operates on a separate file with no unfinished dependencies.
- Keep all `.py` source and test files 100% pure 7-bit ASCII (use `\uXXXX` / `\UXXXXXXXX` escapes for Unicode glyphs and Persian test characters).
- Never modify `src/smart_power/core/*`, `src/smart_power/actions/*`, `src/smart_power/worker.py`, or `src/smart_power/main.py` (`FR-015`).
- Do NOT remove helpful guidance labels (`(M to switch)`, `(min/hr)`/`(H:MM)`/`(24h)`, input hints, action descriptions, footer hints) — remove ONLY `[power]`/`[safe]` tags on `Setup / Edit` (`FR-012`) and redundant `Remaining` text on active `Home` (`FR-011`).

---

## Phase 8: Convergence

- [x] T025 Normalize localized decimal digits (`۰`–`۹`, `٠`–`٩`) to ASCII `"0"`–`"9"` and reject non-decimal superscript characters (e.g. `\u00b2`) in `handle_composer_key()` in `src/smart_power/tui/composer.py` per `contracts/tui-v2-1-contracts.md` (`Sec. 1`) and `Constitution V/VIII` (`partial`)
- [x] T026 Add edge-case convergence tests in `tests/test_tui_composer.py` and `tests/test_tui_app.py` covering `Exact` 4-digit stepping (`0000 + DOWN -> 23:59`, `1630 + UP -> 16:31`, `1200 + DOWN -> 11:59` with `PM -> AM` flip), direct localized digit normalization and superscript rejection in `handle_composer_key()`, `Quick` `Enter` preserving `time_modified=False` during schedule edit, end-to-end Persian `SmartPowerApp.run()` via `msvcrt`, and `Ctrl+C` clean exit during the 2-second `Armed` screen per `FR-003`, `FR-004`, `FR-006`, `FR-008`, and `spec.md` Edge Cases (`partial`)

---

## Phase 9: Live-Terminal Polish Fixes (Centering & Flicker-Free Redraw)

**Purpose**: Resolve two visual issues observed during live Windows terminal testing without modifying any core/worker code (`FR-010`, `FR-015`). Pending user go-ahead before implementation.

- [ ] T027 [P] [US4] Add unit tests verifying `screen_frame()` horizontally and vertically centers interior content across views (`home_idle_view`, `home_active_view`, `setup_view`, `review_view`, `confirm_cancel_view`, `status_view`) so content is balanced inside the `80x24` frame rather than pinned flush-left in `tests/test_tui_components.py` and `tests/test_tui_views.py` (`FR-010`)
- [ ] T028 [US4] Fix horizontal body centering in `screen_frame()` in `src/smart_power/tui/components.py` by replacing `Align(body, vertical="middle", ...)` (which defaults to `align="left"`) with `Align.center(body, vertical="middle", height=body_height, style=base_style)`, and center message rows (`justify="center"`) in `confirm_cancel_view()` and `status_view()` in `src/smart_power/tui/views.py` so every screen renders cleanly centered (`FR-010`)
- [ ] T029 [P] [US4] Add integration tests verifying `SmartPowerApp` runs a single persistent session-level `Live(..., auto_refresh=False, screen=True)` across `_loop()` (covering `Idle Home`, `Active Home`, `Setup`, `Review`, `Armed`, `Conflict`, `Confirm Cancel`, and `Status/Error` without exit/re-enter screen flashes), skips repeated `console.clear()` calls on keypresses and screen transitions while clearing once on terminal `resize`, and restores the terminal cleanly on exit (`Q` / `Ctrl+C`) in `tests/test_tui_app.py` (`FR-010`)
- [ ] T030 [US4] Eliminate lower-half flicker and screen-transition flashes in `src/smart_power/tui/app.py` by hosting a single persistent session-level `Live(..., auto_refresh=False, screen=True)` in `_loop()` (routing all screen updates—including `Idle Home`, `Active Home`, `Setup`, `Review`, `Armed`, `Conflict`, `Confirm Cancel`, and `Status/Error`—through `live.update(..., refresh=True)` via `Control.home()` overwrite) and removing repeated `console.clear()` calls so clearing occurs ONLY once when terminal dimensions change (`resize`) (`FR-010`)
