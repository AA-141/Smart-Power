# Tasks: TUI Redesign & Effortless Time Input (`v0.2.0`)

**Input**: Design documents from `/specs/003-tui-redesign-easy-time-input/`
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/tui-v2-contracts.md`, `quickstart.md`

**Tests**: TDD is required by the channel workflow and Constitution VII — write/update tests FIRST in each phase, verify they fail before implementation, then implement and verify green under `SMART_POWER_DRY_RUN=1`.

**Organization**: Tasks are grouped by user story (`US1`–`US4`) in priority order so each slice is independently testable while leaving `core/`, `actions/`, `worker.py`, and `main.py` untouched (`FR-025`).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (`[US1]`, `[US2]`, `[US3]`, `[US4]`) for story phases only
- Exact repository-relative file paths are included in every task

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Prepare version metadata and confirm baseline non-TUI test suite stability before rewriting `src/smart_power/tui/`.

- [X] T001 Bump `__version__` from `"0.1.1"` to `"0.2.0"` in `src/smart_power/__init__.py` (keep `.specify/memory/constitution.md` untouched)
- [X] T002 Verify baseline non-TUI tests (`tests/test_models.py`, `tests/test_storage.py`, `tests/test_timing.py`, `tests/test_actions.py`, `tests/test_logging_utils.py`, `tests/test_worker_flow.py`) pass under `SMART_POWER_DRY_RUN=1` as the `FR-025` invariance guard

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Upgrade the shared TUI theme and build the reusable visual frame and animation primitives that every user story depends on.

**CRITICAL**: No user story phase can begin until `tui/theme.py` and `tui/components.py` are complete.

- [X] T003 [P] Write unit tests for preserved palette constants, derived tints, `supports_unicode()`, and Unicode/ASCII glyph tables in `tests/test_tui_components.py`
- [X] T004 [P] Write unit tests for `CountdownVisualState`, `big_digits()`, `progress_bar()`, `pulse_indicator()`, and `screen_frame()` (including `80x24` full layout, `160x45` centered scaling, `< 80x24` compact fallback, black `#000000` background, and ASCII fallback) per `data-model.md` (`CountdownVisualState`, `ScreenSize`) in `tests/test_tui_components.py`
- [X] T005 Upgrade `src/smart_power/tui/theme.py` preserving all 10 existing palette constants (`BACKGROUND`, `BORDER_BLUE`, `ACCENT_BLUE`, `PRIMARY_TEXT`, `DIM_TEXT`, `TITLE_PURPLE`, `WARNING_ORANGE`, `SUCCESS_GREEN`, `ERROR_RED`, `COUNTDOWN_BIG`), adding derived tints (`SURFACE_BG`, `BORDER_DIM`, `FOCUS_BG`, `MUTED_TEXT`), paired Unicode/ASCII glyph maps using `\uXXXX` escapes (pure 7-bit ASCII source), and `supports_unicode(console)` per `contracts/tui-v2-contracts.md`
- [X] T006 Implement `CountdownVisualState`, `countdown_visual_state()`, `big_digits()`, `progress_bar()`, `pulse_indicator()`, and `screen_frame()` in `src/smart_power/tui/components.py` citing `data-model.md` (`CountdownVisualState`, `ScreenSize`) and `contracts/tui-v2-contracts.md` (depends on T005)
- [X] T007 Run `python -m unittest tests.test_tui_components -v` under `SMART_POWER_DRY_RUN=1` and verify all foundational component tests pass

**Checkpoint**: Shared theme, full-bleed black frame, responsive 80x24 / compact fallback, big digits, progress bar, and pulse primitives are ready.

---

## Phase 3: User Story 1 - Effortless Dynamic Time Entry Without Typing Units (Priority: P1) 🎯 MVP

**Goal**: Deliver unitless dynamic time entry (`Quick` presets `15m`/`30m`/`1h`/`1h 30m`/`2h` above `Duration`, auto-dimming `min`/`hr` on `H:MM`, auto-dimming `AM`/`PM` on 24-hour `0`/`13`–`23`, hour-only shorthand `4` -> `4:00`, no auto-advance, live preview, and inline validation).

**Independent Test**: Run `tests/test_tui_composer.py` and `setup_view` rendering tests in `tests/test_tui_views.py` to verify all relative/exact inputs, presets, dynamic selector dimming, and live previews without touching the worker.

### Tests for User Story 1 (TDD First)

- [X] T008 [P] [US1] Write unit tests in `tests/test_tui_composer.py` covering `QUICK_PRESETS` (`15m`, `30m`, `1h`, `1h 30m`, `2h`), `is_selector_active()`, `parse_composer_time()` for plain relative (`25` + `min`, `2` + `hr`), colon relative (`1:30`, `7:13`, `0:00`, `24:01`, `1:65`), 12h exact (`4`, `9:30` + nearest-future `AM`/`PM`), 24h exact (`0`, `0:15`, `16`, `16:30`, `24:00`), and live rollover preview per `data-model.md` (`QuickPreset`, `ComposerDraft`, `ComposerPreview`)
- [X] T009 [P] [US1] Write unit tests in `tests/test_tui_composer.py` covering `handle_composer_key()` for no auto-advance, `Tab`/`Space`/`Shift+Tab` focus cycling (skipping dimmed `SELECTOR` and skipping `QUICK_PRESETS` on `EXACT`), `M` tab switching, digit typed on `QUICK_PRESETS` shifting focus to `TIME_INPUT`, `Left`/`Right` between `TIME_INPUT` and active `SELECTOR`, `Up`/`Down` value stepping and selector toggling, ignored letters (`FR-009`), and `time_modified` tracking per `contracts/tui-v2-contracts.md`
- [X] T010 [P] [US1] Write view tests in `tests/test_tui_views.py` for `setup_view()` verifying browser-style `Relative`/`Exact` tabs, `Quick` row rendered above `Duration`, dimmed vs. active selector styling, live preview text, inline error highlight, and iconized destructive/non-destructive power action list

### Implementation for User Story 1

- [X] T011 [US1] Create `src/smart_power/tui/composer.py` implementing `ComposerFocus` (`TAB_BAR`, `QUICK_PRESETS`, `TIME_INPUT`, `SELECTOR`, `ACTION_LIST`), `QuickPreset` (`QuickPreset.label`, `QuickPreset.seconds`, `QuickPreset.text`, `QuickPreset.unit`), `QUICK_PRESETS`, `ComposerDraft` (`ComposerDraft.mode`, `ComposerDraft.time_text`, `ComposerDraft.unit`, `ComposerDraft.period`, `ComposerDraft.period_touched`, `ComposerDraft.preset_index`, `ComposerDraft.action_index`, `ComposerDraft.focus`, `ComposerDraft.editing_schedule_id`, `ComposerDraft.original_target`, `ComposerDraft.time_modified`, `ComposerDraft.rollover_notice`, `ComposerDraft.error`), and `ComposerPreview` (`ComposerPreview.valid`, `ComposerPreview.selector_active`, `ComposerPreview.effective_period`, `ComposerPreview.duration_seconds`, `ComposerPreview.exact_target`, `ComposerPreview.rolled_over`, `ComposerPreview.preview_text`, `ComposerPreview.error_text`) per `data-model.md`
- [X] T012 [US1] Implement `is_selector_active()`, `parse_composer_time()`, `draft_from_schedule()`, and `handle_composer_key()` in `src/smart_power/tui/composer.py` per `data-model.md` validation rules and `contracts/tui-v2-contracts.md` (depends on T011)
- [X] T013 [US1] Implement `setup_view()` in `src/smart_power/tui/views.py` using `tui/components.py` and `tui/theme.py` per `FR-001`–`FR-009`, `FR-019`, and `contracts/tui-v2-contracts.md` (depends on T006, T012)

**Checkpoint**: User Story 1 (`composer.py` + `setup_view()`) passes all unit and view tests independently.

---

## Phase 4: User Story 2 - Living, Animated Home Countdown Dashboard (Priority: P1)

**Goal**: Deliver the unified `Home` dashboard (Idle view with `New Schedule`/`Exit` and Active Countdown view with big block digits, animated progress bar, subtle 4 Hz pulse, zero-skip `math.ceil` seconds, and distinct `NORMAL` / `FINAL_MINUTE` / `GRACE_PERIOD` states).

**Independent Test**: Run `tests/test_tui_views.py` for `home_idle_view` / `home_active_view` and countdown loop tests in `tests/test_tui_app.py` under `SMART_POWER_DRY_RUN=1`.

### Tests for User Story 2 (TDD First)

- [X] T014 [P] [US2] Write view tests in `tests/test_tui_views.py` for `home_idle_view()` (idle status, `N` New Schedule, `Q` Exit, header clock/version `0.2.0`) and `home_active_view()` across `NORMAL`, `FINAL_MINUTE` (<60s), and `GRACE_PERIOD` (cause-specific message + warning emphasis), verifying big digits, progress bar, pulse indicator, target time, and `E`/`C`/`Q` footer hints
- [X] T015 [P] [US2] Write countdown loop tests in `tests/test_tui_app.py` verifying `Live(auto_refresh=False)` redraws on second change and 4 Hz animation tick with zero skipped seconds, low-overhead polling, and clean completion/failure transition back to Idle `HOME`

### Implementation for User Story 2

- [X] T016 [US2] Implement `home_idle_view()` and `home_active_view()` in `src/smart_power/tui/views.py` using `screen_frame()`, `big_digits()`, `progress_bar()`, and `pulse_indicator()` from `src/smart_power/tui/components.py` per `FR-010`–`FR-017`
- [X] T017 [US2] Implement the flicker-free `Live(auto_refresh=False)` active `HOME` countdown loop (4 Hz animation frame tick + `math.ceil` second boundary redraw + `E`/`C`/`ESC`/`Q` keys) in `src/smart_power/tui/app.py` per `FR-010`–`FR-015` and `contracts/tui-v2-contracts.md` (depends on T016)

**Checkpoint**: User Stories 1 and 2 are both independently functional and verified.

---

## Phase 5: User Story 3 - Streamlined 3-Screen Hub & Unified Setup/Edit Flow (Priority: P2)

**Goal**: Replace the 10-screen 0.1.1 loop with the unified 6-screen hub (`HOME`, `SETUP`, `REVIEW`, `CONFLICT`, `CONFIRM_CANCEL`, `EXIT`), wiring `Tab`/`Space`/`Shift+Tab`/`M`/`Enter`, edit pre-population with `time_modified=False` live-ticking Review, edit-expiration guards, rollover re-confirmation, and two-window conflict protection.

**Independent Test**: Run `tests/test_tui_app.py` end-to-end across all create, edit (time-only, action-only, both), rollover, conflict, cancel, hide (`Q`), `Esc`, and `Ctrl+C` journeys.

### Tests for User Story 3 (TDD First)

- [X] T018 [P] [US3] Write unit tests in `tests/test_tui_app.py` for `_read_key()` handling `TAB`, `SPACE`, `SHIFT_TAB` (both Win32 `GetKeyState` and `\x1b[Z`), `BACKSPACE`, arrows, `ENTER`, `ESC`, and `"\x03"` -> `KeyboardInterrupt`
- [X] T019 [P] [US3] Update and expand integration tests in `tests/test_tui_app.py` for the 3-screen hub (`HOME` -> `SETUP` -> `REVIEW` -> `HOME`): idle shortcuts (`N`/`Q`/`Esc`), `SETUP` `Enter` from any valid section -> `REVIEW`, edit action-only preserving exact `original_target` with live-ticking `REVIEW`, edit time/both replacing worker atomically, `Esc` aborting edit safely, original schedule expiring during `SETUP`/`REVIEW` -> Idle `HOME`, live-schedule zero-remaining edit-action -> Active `HOME`, exact-time rollover re-confirmation, two-window `CONFLICT` (`E`/`C`/`V`/`Esc`), and `CONFIRM_CANCEL` (`Y`/`N`/`Esc`)

### Implementation for User Story 3

- [X] T020 [US3] Update `_read_key()` in `src/smart_power/tui/app.py` to normalize `TAB`, `SPACE`, `SHIFT_TAB` (via `ctypes` `user32.GetKeyState(0x10)` + `\x1b[Z`), `BACKSPACE`, arrows, `ENTER`, `ESC`, and `"\x03"` -> `KeyboardInterrupt` per `research.md` Section 3
- [X] T021 [US3] Rewrite `Screen` enum (`HOME`, `SETUP`, `REVIEW`, `CONFLICT`, `CONFIRM_CANCEL`, `EXIT` per `data-model.md`) and `SmartPowerApp._loop()` in `src/smart_power/tui/app.py` integrating `composer.py` for `SETUP` (create and edit), live-ticking `REVIEW` when `not draft.time_modified`, rollover re-confirmation, edit-expiration guards, `CONFLICT`, and `CONFIRM_CANCEL` per `contracts/tui-v2-contracts.md` (depends on T012, T013, T017, T020)
- [X] T022 [US3] Run `python -m unittest tests.test_tui_composer tests.test_tui_app -v` under `SMART_POWER_DRY_RUN=1` and verify all hub and behavioral invariance tests pass

**Checkpoint**: Full 3-screen hub and all 0.1.1 behavioral invariants work end-to-end.

---

## Phase 6: User Story 4 - Cohesive Professional Look Across All Screens (Priority: P2)

**Goal**: Ensure every secondary screen (`Review`, `Conflict`, `Confirm Cancel`, `< 1s` Arming Cue, Completion/Status, Failure, and Error panels) shares the redesigned framed black-background visual language, responsive 80x24 / compact fallback, ASCII fallback, and `Log file: <path>` display.

**Independent Test**: Render every view at `80x24`, `160x45`, and `60x18` (compact fallback) in `tests/test_tui_views.py` and verify zero broken borders, black background (`test_screens_paint_the_black_background` un-skipped), ASCII fallback, and `Log file:` presence on error/failure views.

### Tests for User Story 4 (TDD First)

- [X] T023 [P] [US4] Write/update tests in `tests/test_tui_views.py` for `review_view()`, `conflict_view()`, `confirm_cancel_view()`, `arming_cue_view()`, `status_view()`, and `error_view()` (verifying `Log file: <path>` on error/failure views, rollover notice on `review_view`, and header/footer consistency)
- [X] T024 [P] [US4] Un-skip and update `test_screens_paint_the_black_background` plus add `80x24`, `160x45`, `< 80x24` compact fallback, and ASCII-only console rendering tests across all views in `tests/test_tui_views.py`

### Implementation for User Story 4

- [X] T025 [US4] Implement `review_view()`, `conflict_view()`, `confirm_cancel_view()`, `arming_cue_view()`, `status_view()`, and `error_view()` in `src/smart_power/tui/views.py` using `screen_frame()` and `theme.py` per `FR-016`, `FR-021`–`FR-024`, and `contracts/tui-v2-contracts.md`
- [X] T026 [US4] Wire `arming_cue_view()` (brief `< 1s` non-blocking visual confirmation cue after arming, skippable/fast in tests via configurable `arming_cue_seconds` parameter) and updated secondary views (`review_view`, `conflict_view`, `confirm_cancel_view`, `status_view`, `error_view`) in `src/smart_power/tui/app.py` (depends on T025)
- [X] T027 [US4] Run `python -m unittest tests.test_tui_views tests.test_tui_components -v` under `SMART_POWER_DRY_RUN=1` and verify all view, responsive, and black-background tests pass

**Checkpoint**: Every screen shares one cohesive professional design with zero skipped tests.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Final test-suite audit, version/ASCII hygiene checks, and `FR-025` non-TUI invariance verification.

- [X] T028 [P] Update version assertion to `"0.2.0"` in `tests/test_entrypoints.py`
- [X] T029 Audit all test files in `tests/` (fixing any stale 0.1.1 view/screen imports) and verify via `git status --short` / `git diff --name-only` that `src/smart_power/core/`, `src/smart_power/actions/`, `src/smart_power/worker.py`, and `src/smart_power/main.py` are 100% untouched per `FR-025`
- [X] T030 Verify pure 7-bit ASCII source hygiene (`test_source_files_are_ascii_only`) across all new/modified `.py` files in `src/` and `tests/`
- [X] T031 Run the full test suite (`$env:SMART_POWER_DRY_RUN = "1"; python -m unittest discover tests -v`) and confirm `0` failures, `0` errors, and `0` skipped tests per `quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: Starts immediately (`T001`–`T002`).
- **Phase 2 (Foundational)**: Depends on Phase 1; BLOCKS all user story phases (`T003`–`T007`).
- **Phase 3 (US1 - P1 MVP)** & **Phase 4 (US2 - P1)**: Both depend on Phase 2; `composer.py` (US1) and `home_*_view` (US2) can progress in parallel before merging into `app.py`.
- **Phase 5 (US3 - P2)**: Depends on US1 (`T012`, `T013`) and US2 (`T017`) to assemble the complete 6-screen hub in `app.py`.
- **Phase 6 (US4 - P2)**: Depends on Phase 2 (`T006`); secondary views (`T025`) can be written in parallel with Phase 5 and wired in `T026`.
- **Phase 7 (Polish)**: Depends on Phases 3–6 completion.

### Parallel Opportunities

```text
# Phase 2 tests in parallel:
T003: theme tests in tests/test_tui_components.py
T004: component tests in tests/test_tui_components.py

# Phase 3 (US1) tests in parallel:
T008: dynamic parser & presets tests in tests/test_tui_composer.py
T009: key handler & focus tests in tests/test_tui_composer.py
T010: setup_view tests in tests/test_tui_views.py

# Phase 4 (US2) + Phase 6 (US4) view work in parallel once Phase 2 is green:
T014 + T016: home_idle_view / home_active_view
T023 + T024 + T025: review / conflict / confirm / arming cue / status / error views
```

---

## Implementation Strategy

### MVP First (Phases 1–4: US1 + US2)

1. Complete Phase 1 (version `0.2.0` + baseline check) and Phase 2 (`theme.py` + `components.py`).
2. Complete Phase 3 (`US1`: `composer.py` + `setup_view`) and Phase 4 (`US2`: `home_idle_view` + `home_active_view` + 4 Hz `Live` countdown).
3. **STOP and VALIDATE**: Confirm dynamic unitless time entry and the animated countdown dashboard pass all tests.

### Full Release (`v0.2.0`)

4. Complete Phase 5 (`US3`: 6-screen hub controller + `Shift+Tab`/`Space` + live-ticking Edit Review + all 0.1.1 behavioral invariants).
5. Complete Phase 6 (`US4`: all secondary views, `< 1s` arming cue, un-skipped black-background test, responsive & ASCII fallback tests).
6. Complete Phase 7 (full test audit, `FR-025` untouched-core check, pure ASCII check, 100% green `unittest` with `0` skips).

## Notes

- Keep every `.py` source file pure 7-bit ASCII (encode Unicode glyphs as `\uXXXX` escapes in `theme.py` / `components.py`).
- Do NOT modify `core/`, `actions/`, `worker.py`, `main.py`, or delete any `.bak` files.
- Apply TDD (`tests` fail first, then implement) and Ponytail minimal-diff discipline throughout.


---

## Phase 8: Convergence

- [ ] T032 Require exactly two minute digits (`len(m_str) == 2`) when `:` is present in `parse_composer_time()` in `src/smart_power/tui/composer.py` so incomplete inputs like `1:3` or `9:3` are blocked with an inline hint and preserved for editing, with TDD regression tests in `tests/test_tui_composer.py` per FR-003, FR-004, FR-008 (partial)
- [ ] T033 Toggle `AM`/`PM` (marking `period_touched=True`) when `_step_time_value()` in `src/smart_power/tui/composer.py` crosses the `11:59` <-> `12:00` boundary in 12-hour `EXACT` mode so stepping moves by 1 minute instead of jumping 12 hours, with TDD regression tests in `tests/test_tui_composer.py` per FR-006, contracts/tui-v2-contracts.md:L44 (partial)
- [ ] T034 Replace repeated per-keypress/per-tick `console.clear()` redraws in `Screen.SETUP` and `Screen.REVIEW` (especially live-ticking Edit Review) in `src/smart_power/tui/app.py` with `Live(auto_refresh=False)` in-place updates (clearing once on screen transition), with regression tests in `tests/test_tui_app.py` per plan.md:L74, research.md:Section 1 (partial)
