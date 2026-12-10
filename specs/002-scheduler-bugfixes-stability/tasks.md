---

description: "Actionable, dependency-ordered task list for Core Scheduler Bugfixes & Reliability Hardening"
---

# Tasks: Core Scheduler Bugfixes & Reliability Hardening

**Input**: Design documents from `/specs/002-scheduler-bugfixes-stability/`

**Prerequisites**: `plan.md` (required), `spec.md` (required for user stories), `research.md`, `data-model.md`, `contracts/navigation-and-worker-contracts.md`, `quickstart.md`

**Tests**: Included as TDD-first tasks within each user story phase per Constitution Principle VII and channel implementation workflow (`unittest` + `SMART_POWER_DRY_RUN=1`).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (`US1`–`US5`)
- Include exact file paths in descriptions

## Path Conventions

- Single project layout: `src/smart_power/` and `tests/` at repository root
- All Python files under `src/smart_power/` MUST remain strictly ASCII-only (enforced by `tests/test_entrypoints.py`)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm baseline test harness isolation and preserve `ActiveSchedule` v1 schema compatibility

- [X] T001 Add isolated temporary `LOCALAPPDATA` / diagnostic log path helper for tests in `tests/helpers.py`
- [X] T002 [P] Verify `ActiveSchedule` schema v1 serialization and validation compatibility in `src/smart_power/core/models.py` for `ActiveSchedule.version`, `ActiveSchedule.schedule_id`, `ActiveSchedule.action`, `ActiveSchedule.mode`, `ActiveSchedule.target_time_iso`, `ActiveSchedule.created_at_iso`, `ActiveSchedule.status`, `ActiveSchedule.grace_period_granted`, `ActiveSchedule.original_target_iso`, `ActiveSchedule.worker_pid`, and `ActiveSchedule.error_message` per `specs/002-scheduler-bugfixes-stability/data-model.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared stdlib diagnostic logging and error-panel log-path rendering needed by US1, US2, US4, and US5

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T003 Create unit tests for rotating diagnostic logging (`default_log_path`, `log_exception`, `log_error`, UTF-8 rotating file under `LOCALAPPDATA` with home fallback) in `tests/test_logging_utils.py`
- [X] T004 Implement stdlib rotating diagnostic logger (`default_log_path`, `log_exception`, `log_error`, 512 KB max / 2 backups at `%LOCALAPPDATA%\SmartPower\smart_power.log`) in `src/smart_power/core/logging_utils.py` per `specs/002-scheduler-bugfixes-stability/data-model.md` and `specs/002-scheduler-bugfixes-stability/contracts/navigation-and-worker-contracts.md`
- [X] T005 Update `error_panel()` and failure `info_panel()` rendering to display `Log file: <path>` cleanly within 80x24 width in `src/smart_power/tui/views.py` and add unit tests in `tests/test_tui_views.py`

**Checkpoint**: Foundation ready — user story implementation can now begin

---

## Phase 3: User Story 1 - Reliable Background Schedule Persistence & Invisible Execution (Priority: P1) 🎯 MVP

**Goal**: Reliably detect live background workers across restarts, launch the worker completely invisibly with zero CMD/console windows, and catch worker crashes so schedules never stay stuck as `ARMED`.

**Independent Test**: Verify `process_is_running()` returns `True` for a live PID even without `rich` pre-imported; verify worker spawn uses `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP` (without `DETACHED_PROCESS`), `DEVNULL` stdio, and prefers `pythonw.exe`; simulate an unhandled worker exception and verify state transitions to `FAILED` with error message and log entry.

### Tests for User Story 1 ⚠️

> **NOTE: Write/update these tests FIRST, ensure they FAIL before implementation**

- [X] T006 [P] [US1] Add/update isolated Win32 `ctypes.wintypes` process-liveness tests (verifying live subprocess PID without `rich` pre-loaded and dead/invalid PIDs) in `tests/test_storage.py`
- [X] T007 [P] [US1] Add hidden worker spawn tests asserting `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP`, absence of `DETACHED_PROCESS`, `DEVNULL` stdin/stdout/stderr, `close_fds=True`, and `pythonw.exe` preference when present in `tests/test_tui_app.py`
- [X] T008 [P] [US1] Add worker crash-boundary tests confirming unhandled exceptions log to `smart_power.log`, set schedule status to `FAILED` with clear English `error_message`, and return non-zero exit code in `tests/test_worker_flow.py`

### Implementation for User Story 1

- [X] T009 [P] [US1] Fix `process_is_running()` in `src/smart_power/core/storage.py` with explicit `import ctypes.wintypes` and typed 64-bit Win32 `argtypes`/`restype` for `OpenProcess`, `GetExitCodeProcess`, and `CloseHandle` validating `ActiveSchedule.worker_pid` per `specs/002-scheduler-bugfixes-stability/data-model.md`
- [X] T010 [P] [US1] Add top-level crash boundary in `worker_main()` in `src/smart_power/worker.py` to log unexpected exceptions via `logging_utils.log_exception`, update `ActiveSchedule.status` to `FAILED` and `ActiveSchedule.error_message` per `specs/002-scheduler-bugfixes-stability/data-model.md`, persist state, and exit non-zero
- [X] T011 [US1] Update `spawn_worker()` and `cancel_schedule()` in `src/smart_power/tui/app.py` and child `subprocess.run()` calls in `src/smart_power/actions/windows_ops.py` to execute invisibly on Windows (`pythonw.exe` preference, `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP`, `DEVNULL` stdio, `close_fds=True`, `CREATE_NO_WINDOW` on `shutdown.exe`/`taskkill`) per `specs/002-scheduler-bugfixes-stability/contracts/navigation-and-worker-contracts.md`

**Checkpoint**: User Story 1 (MVP) is independently functional and verifiable

---

## Phase 4: User Story 2 - Consistent Navigation Loop, Schedule Editing & Single-Schedule Enforcement (Priority: P1)

**Goal**: Rewrite TUI navigation into a flat, non-recursive state machine with step-by-step Back navigation, in-place invalid time editing, an intermediate Edit menu (`Change time` with free Relative/Exact choice, or `Change power action`), clean return to Main Menu after cancel/finish, explicit exit keys, and duplicate-schedule conflict protection across concurrent windows.

**Independent Test**: Walk forward and backward through every screen (Main Menu, Time Input, Action Selection, Review, Active Countdown, Edit Menu, Edit Mode Select, Confirm Cancel, Conflict) verifying zero unintended exits, zero recursion, preserved inline input on invalid time, intact active schedule on edit abort, and conflict blocking when a second window tries to confirm over an active schedule.

### Tests for User Story 2 ⚠️

- [X] T012 [P] [US2] Add pure rendering tests for `edit_menu()`, `edit_mode_menu()`, `conflict_panel()`, and updated Active Countdown key hints (`E` Edit, `C/Esc` Cancel, `Q` Hide) within 80x24 bounds in `tests/test_tui_views.py`
- [X] T013 [P] [US2] Add state-machine navigation tests covering step-by-step `Esc` back (Review -> Action -> Time -> Main Menu), inline invalid time editing (`FR-018`), non-recursive cancel decline, post-cancel/post-finish return to Main Menu, Edit menu flows (`Change time` with Relative/Exact switch, `Change power action`, abort preserving existing timer, and auto-return to Main Menu if original schedule finishes/expires mid-edit), explicit exit paths (`Exit`/`Q`/`Esc`/`Ctrl+C`), and two-window duplicate conflict guard in `tests/test_tui_app.py`

### Implementation for User Story 2

- [X] T014 [P] [US2] Implement `edit_menu()`, `edit_mode_menu()`, `conflict_panel()`, and updated Active Countdown hints in `src/smart_power/tui/views.py` per `specs/002-scheduler-bugfixes-stability/contracts/navigation-and-worker-contracts.md`
- [X] T015 [US2] Define `Screen` enum (`Screen.MAIN_MENU`, `Screen.EDIT_MENU`, `Screen.EDIT_MODE_SELECT`, `Screen.TIME_INPUT`, `Screen.ACTION_SELECT`, `Screen.REVIEW`, `Screen.CONFLICT`, `Screen.ACTIVE`, `Screen.CONFIRM_CANCEL`, `Screen.EXIT`) and `PendingScheduleDraft` (`PendingScheduleDraft.mode`, `PendingScheduleDraft.duration_seconds`, `PendingScheduleDraft.exact_target`, `PendingScheduleDraft.action`, `PendingScheduleDraft.editing_schedule_id`, `PendingScheduleDraft.edit_kind`, `PendingScheduleDraft.rollover_notice`) in `src/smart_power/tui/app.py` per `specs/002-scheduler-bugfixes-stability/data-model.md`
- [X] T016 [US2] Rewrite `SmartPowerApp` in `src/smart_power/tui/app.py` into a flat, non-recursive `Screen` state-machine loop implementing the complete TUI key contract (removing dead `confirm_cancel` variable and recursive `active_loop()` calls, preserving inline Time Input editing on error, and returning to `Screen.MAIN_MENU` after cancellation or schedule completion/failure acknowledgment)
- [X] T017 [US2] Implement pre-confirmation live-state re-check (`storage.prune_stale_state()`), `Screen.CONFLICT` handling, and mid-edit expiration guard in `src/smart_power/tui/app.py`: block duplicate schedules across concurrent windows (routing to Edit/Cancel/View), automatically abort Edit and return to `Screen.MAIN_MENU` (clearing finished state) whenever `PendingScheduleDraft.editing_schedule_id` is no longer live during any Edit screen or at Confirm, and cleanly replace `ActiveSchedule.schedule_id` and previous worker when a valid edit is confirmed per `specs/002-scheduler-bugfixes-stability/data-model.md`

**Checkpoint**: User Stories 1 and 2 both work independently with zero navigation regressions

---

## Phase 5: User Story 3 - Accurate Relative Timing, Smooth Countdown & Clear Rollover Formatting (Priority: P2)

**Goal**: Anchor relative durations only at final confirmation, roll expired exact times on Review forward to tomorrow with re-confirmation, format rollover notices as `Tomorrow at [Time]`, and render smooth second-by-second countdowns without visually skipping seconds.

**Independent Test**: Enter `25m`, simulate 60s delay before Review, verify Review still displays `25 minutes` and `target_time_iso` is computed at Confirm; enter an exact clock time that passes before Confirm and verify rollover to `Tomorrow at [Time]` with a required second confirmation; verify `Live(auto_refresh=False)` + `math.ceil` displays every consecutive second without skipping.

### Tests for User Story 3 ⚠️

- [X] T018 [P] [US3] Add unit tests for `format_clock_time()` (`03:30 PM`) and `math.ceil` `format_countdown()` boundary values (`1500.0`, `1499.1`, `0.2`, `0.0`, `-5.0`) in `tests/test_timing.py`
- [X] T019 [P] [US3] Add tests for deferred relative-duration anchoring at Confirm, `Tomorrow at [Time]` initial rollover message, Review exact-time expiry rollover requiring second confirm, and zero-skip `Live(auto_refresh=False)` second-change redraws in `tests/test_tui_app.py` and `tests/test_tui_views.py`

### Implementation for User Story 3

- [X] T020 [P] [US3] Add `format_clock_time()` and update `format_countdown()` to use `math.ceil(max(0.0, total_seconds))` in `src/smart_power/core/timing.py` per `specs/002-scheduler-bugfixes-stability/contracts/navigation-and-worker-contracts.md`
- [X] T021 [P] [US3] Update `review_panel()` in `src/smart_power/tui/views.py` to display optional `PendingScheduleDraft.rollover_notice` (per `specs/002-scheduler-bugfixes-stability/data-model.md`) and full requested relative duration cleanly
- [X] T022 [US3] Update `Screen.TIME_INPUT` and `Screen.REVIEW` handlers in `src/smart_power/tui/app.py` to keep `PendingScheduleDraft.duration_seconds` unanchored until Confirm (computing `ActiveSchedule.target_time_iso` and `ActiveSchedule.created_at_iso` at final confirmation per `specs/002-scheduler-bugfixes-stability/data-model.md`), format initial rollover notices as `Tomorrow at [Time]`, and roll expired `PendingScheduleDraft.exact_target` forward to tomorrow on Review with a second confirmation prompt
- [X] T023 [US3] Update `Screen.ACTIVE` countdown loop in `src/smart_power/tui/app.py` to use `Live(..., auto_refresh=False)` with short non-blocking key polling (~0.08s) and explicit `live.update(..., refresh=True)` only when displayed whole seconds or `ActiveSchedule.status` changes

**Checkpoint**: User Stories 1, 2, and 3 are independently verified

---

## Phase 6: User Story 4 - Cause-Specific Grace Period & Forced Retry for Destructive Actions (Priority: P2)

**Goal**: On first failure of Shutdown or Restart, distinguish application-blocked vs. non-blocking failures (e.g., access denied), record a cause-specific English message, grant the 2-minute grace period, display that exact message on the countdown screen, and retry with `force=True` when the grace period ends (marking `FAILED` with the specific error message if forced retry still fails).

**Independent Test**: Simulate both a blocked failure (`blocked=True`) and a non-blocking failure (`blocked=False`, e.g., access denied) in `worker_main()`; verify both enter `GRACE_PERIOD` (+120s) with distinct accurate messages, render the dynamic message in `countdown_panel()`, then execute `force=True` and record `COMPLETED` or `FAILED` with the exact error reason.

### Tests for User Story 4 ⚠️

- [X] T024 [P] [US4] Add/update tests for blocked vs. non-blocking destructive failures (verifying distinct cause-specific grace messages, +120s extension, forced retry execution, and final `COMPLETED` / `FAILED` + log recording even under `SMART_POWER_DRY_RUN=1` with mocked actions) in `tests/test_worker_flow.py`
- [X] T025 [P] [US4] Add view test confirming `countdown_panel()` displays `ActiveSchedule.error_message` dynamically during `GRACE_PERIOD` (showing non-blocking error text instead of hardcoded "Blocked apps detected") in `tests/test_tui_views.py`

### Implementation for User Story 4

- [X] T026 [US4] Update destructive-action execution in `src/smart_power/worker.py` to check `if first.success:` uniformly (removing the separate dry-run bypass), populate cause-specific `ActiveSchedule.error_message`, `ActiveSchedule.grace_period_granted`, `ActiveSchedule.original_target_iso`, `ActiveSchedule.target_time_iso`, and `ActiveSchedule.status` per `specs/002-scheduler-bugfixes-stability/data-model.md`, and log final forced-retry failures via `logging_utils.log_error`
- [X] T027 [US4] Update `countdown_panel()` in `src/smart_power/tui/views.py` to render `ActiveSchedule.error_message` (per `specs/002-scheduler-bugfixes-stability/data-model.md`) during `GRACE_PERIOD`, falling back to a default grace-period notice only when empty

**Checkpoint**: User Stories 1 through 4 are independently verified

---

## Phase 7: User Story 5 - Safe Simulation Mode, Corrupted State Resilience & Clean Error Boundaries (Priority: P3)

**Goal**: Ensure zero OS privilege/power calls in dry-run mode, recover cleanly from invalid UTF-8 or transiently locked state files, and eliminate raw tracebacks from user output while logging full details and displaying the log path.

**Independent Test**: Run all 4 actions with `dry_run=True` and mock `_enable_shutdown_privilege` to assert 0 calls; write invalid UTF-8 bytes to `state.json` and assert `load_state()` returns `None` without raising; trigger an unhandled error in `main()` and assert clean English message + `Log file: <path>` with zero `"Traceback"` in stdout/stderr and full traceback recorded in `smart_power.log`.

### Tests for User Story 5 ⚠️

- [X] T028 [P] [US5] Add/verify dry-run isolation tests asserting `_enable_shutdown_privilege()` is never invoked when `dry_run` is enabled for Shutdown and Restart in `tests/test_actions.py`
- [X] T029 [P] [US5] Add/verify invalid UTF-8 byte sequence handling and transient `PermissionError` retry tolerance tests for `load_state()` in `tests/test_storage.py`
- [X] T030 [P] [US5] Add/verify top-level error boundary tests confirming `main()` prints clean English error + `Log file: <path>`, omits `"Traceback"`, and writes full traceback to `smart_power.log` in `tests/test_entrypoints.py`

### Implementation for User Story 5

- [X] T031 [P] [US5] Guard `_ShutdownAction.execute()` and `_RestartAction.execute()` in `src/smart_power/actions/windows_ops.py` so `dry_run_enabled(dry_run)` returns immediately before `_enable_shutdown_privilege()` is called
- [X] T032 [P] [US5] Catch `UnicodeDecodeError` and add brief retry tolerance (up to 3 retries with 20ms backoff on transient `PermissionError`) in `load_state()` in `src/smart_power/core/storage.py`
- [X] T033 [US5] Replace `traceback.print_exc()` in `src/smart_power/main.py` with `logging_utils.log_exception("main", exc)` and print clean English error + `Log file: <path>`; update `SmartPowerApp.run()` exception boundary in `src/smart_power/tui/app.py` to log and pass log path to `views.error_panel()`

**Checkpoint**: All 5 user stories are independently functional and verified

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Align out-of-scope legacy tests, verify code hygiene, and run end-to-end verification

- [X] T034 [P] Audit all test files under `tests/` after implementation to fix any stale assertions or add missing test files/cases: remove obsolete `quickstart: python src/smart_power/main.py` case in `tests/test_entrypoints.py` (Issue #9 already resolved in `quickstart.md`) and mark `test_screens_paint_the_black_background` in `tests/test_tui_views.py` with `@unittest.skip("Deferred to future UI redesign (Issue #10)")`
- [X] T035 Verify pure ASCII compliance (`SourceHygieneTests`), PEP 8 formatting, type annotations, zero new third-party dependencies, and minimal diff discipline across `src/smart_power/`
- [X] T036 Run full automated verification suite (`$env:SMART_POWER_DRY_RUN="1"; python -m unittest discover tests -v`) and validate end-to-end scenarios in `specs/002-scheduler-bugfixes-stability/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — starts immediately.
- **Phase 2 (Foundational)**: Depends on Phase 1 — **BLOCKS** all User Stories (`core/logging_utils.py` and log-path error panel rendering are shared across US1, US2, US4, US5).
- **Phase 3 (US1 - P1 MVP)**: Depends on Phase 2.
- **Phase 4 (US2 - P1)**: Depends on Phase 2 (edits `tui/app.py`, so run after US1's `spawn_worker` updates or coordinate cleanly in `tui/app.py`).
- **Phase 5 (US3 - P2)**: Depends on Phase 4 (builds on `Screen` state machine and `PendingScheduleDraft` in `tui/app.py`).
- **Phase 6 (US4 - P2)**: Depends on Phase 2 (independent of US2/US3 except minor `tui/views.py` coordination).
- **Phase 7 (US5 - P3)**: Depends on Phase 2 (mostly independent files: `windows_ops.py`, `storage.py`, `main.py`).
- **Phase 8 (Polish)**: Depends on all desired user stories being complete.

### User Story Dependencies

- **US1 (P1)**: Starts immediately after Phase 2 — delivers core reliability MVP.
- **US2 (P1)**: Starts after Phase 2 (coordinates with US1 on `tui/app.py`).
- **US3 (P2)**: Builds on US2's `PendingScheduleDraft` and `Screen` loop in `tui/app.py`; its `timing.py` tasks (`T018`, `T020`) are independent.
- **US4 (P2)**: Independent of US2/US3 in `worker.py`; shares `tui/views.py` only in `countdown_panel()`.
- **US5 (P3)**: Independent across `windows_ops.py`, `storage.py`, and `main.py` (only `T033` touches `SmartPowerApp.run()` in `tui/app.py`).

### Parallel Opportunities

- **Within Phase 3 (US1)**: `T006`, `T007`, `T008` (all tests) run in parallel; `T009` (`storage.py`) and `T010` (`worker.py`) run in parallel.
- **Within Phase 4 (US2)**: `T012` (`test_tui_views.py`) and `T013` (`test_tui_app.py`) run in parallel; `T014` (`views.py`) runs in parallel with `T015` (`app.py` types).
- **Within Phase 5 (US3)**: `T018` (`test_timing.py`) and `T019` (`test_tui_app.py`/`test_tui_views.py`) run in parallel; `T020` (`timing.py`) and `T021` (`views.py`) run in parallel.
- **Within Phase 6 (US4)**: `T024` (`test_worker_flow.py`) and `T025` (`test_tui_views.py`) run in parallel.
- **Within Phase 7 (US5)**: `T028`, `T029`, `T030` (tests) run in parallel; `T031` (`windows_ops.py`) and `T032` (`storage.py`) run in parallel.

---

## Parallel Example: User Story 1

```text
# Write all US1 tests in parallel first (TDD red phase):
T006: Win32 ctypes.wintypes liveness tests in tests/test_storage.py
T007: Hidden worker spawn flag tests in tests/test_tui_app.py
T008: Worker crash boundary tests in tests/test_worker_flow.py

# Implement independent modules in parallel:
T009: Fix process_is_running() in src/smart_power/core/storage.py
T010: Add worker crash boundary in src/smart_power/worker.py
# Then T011: Invisible worker spawn in src/smart_power/tui/app.py + src/smart_power/actions/windows_ops.py
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 (Setup) and Phase 2 (Foundational diagnostic logging & error panel log path).
2. Complete Phase 3 (User Story 1: Win32 `ctypes.wintypes` liveness, invisible worker spawn, worker crash recovery).
3. **STOP and VALIDATE**: Run `test_storage.py`, `test_worker_flow.py`, and US1 tests in `test_tui_app.py`.

### Incremental Delivery

1. Setup + Foundational (`T001`–`T005`) -> Shared logging & error display ready.
2. Add US1 (`T006`–`T011`) -> Core persistence, invisible worker, crash recovery (MVP).
3. Add US2 (`T012`–`T017`) -> Flat state-machine loop, Edit menu, inline error editing, conflict protection.
4. Add US3 (`T018`–`T023`) -> Deferred relative anchoring, Review rollover, `Tomorrow at [Time]`, zero-skip countdown.
5. Add US4 (`T024`–`T027`) -> Cause-specific grace period + forced retry.
6. Add US5 (`T028`–`T033`) -> Dry-run privilege isolation, invalid UTF-8 recovery, clean top-level error boundary.
7. Polish (`T034`–`T036`) -> Align deferred/resolved legacy tests, ASCII hygiene check, full `unittest` green pass.

---

## Notes

- `[P]` tasks touch distinct files with no dependency on incomplete tasks.
- Every task includes exact file paths and cites `data-model.md` for all constrained entity fields.
- Verify new/updated tests fail before implementing each story, then pass with `SMART_POWER_DRY_RUN=1`.
- Do NOT introduce new third-party dependencies or modify out-of-scope UI theme styling (Issue #10).


---

## Phase 9: Convergence

- [ ] T037 Handle Windows `msvcrt.getwch()` `Ctrl+C` byte (`\x03`) by raising `KeyboardInterrupt` inside `_read_key()` in `src/smart_power/tui/app.py` and add a unit test in `tests/test_tui_app.py` per FR-009 / contracts/navigation-and-worker-contracts.md (partial)
- [ ] T038 Reset `PendingScheduleDraft` from the active schedule when choosing `Change time` or `Change power action` in `Screen.EDIT_MENU` in `src/smart_power/tui/app.py` so backing out of one edit branch and choosing the other preserves the original target time and action, and ensure `Screen.REVIEW` confirm during edit-action returns to `Screen.ACTIVE` (never `Screen.MAIN_MENU`) if `final_target <= now` while the original schedule is still live; add regression tests for both in `tests/test_tui_app.py` per FR-010 / US2/AC4 / contracts/navigation-and-worker-contracts.md (partial)
- [ ] T039 Validate ISO-8601 `target_time_iso` and `created_at_iso` in `ActiveSchedule.from_dict()` in `src/smart_power/core/models.py` so corrupted timestamps in `state.json` cause `storage.load_state()` to return `None` safely instead of raising later, and add unit tests in `tests/test_models.py` and `tests/test_storage.py` per FR-005 / Constitution V (partial)
