# Feature Specification: Core Scheduler Bugfixes & Reliability Hardening

**Feature Branch**: `002-scheduler-bugfixes-stability`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "Fix existing Smart Power bugs and reliability issues (Issues #1-#8, #11, plus newly discovered #2.1, #12, and #13; excluding #9 already resolved and #10 deferred to future UI redesign): reliable active schedule persistence across app restarts, completely hidden background task execution without visible console windows, resilient crash recovery for background tasks, strict simulation-mode isolation, safe handling of corrupted persisted state, clean user-facing error boundaries without raw technical traces, single-active-schedule enforcement with edit/cancel conflict handling, full rewrite of navigation and screen loop behavior, friendly next-day rollover messaging, cause-specific messaging with 2-minute grace period and forced retry for destructive actions, accurate relative duration anchoring at final confirmation, and smooth second-by-second countdown display without skipped seconds."

## Clarifications

### Session 2026-12-09

- Q: Where are diagnostic logs stored, and should the log path be shown in the interface? → A: Store diagnostic logs in the user's local application data folder alongside persisted schedule state (`%LOCALAPPDATA%\SmartPower\smart_power.log`, with home-folder fallback), and display the exact log file path in the interface whenever an error or failure occurs.
- Q: How should invalid time input behave during scheduling? → A: Stay on the Time Input screen, display the validation error, and keep the entered text editable in place without navigating backward or resetting the flow.
- Q: How does the user exit the application cleanly without getting trapped in a navigation loop? → A: Main Menu provides explicit Exit (`Exit` option, `Q`, or `Esc`), Active Countdown provides `Q` to exit/hide the interface while keeping the background task running, and `Ctrl+C` exits cleanly from any screen.
- Q: If the user pauses on the Review screen for an exact clock time until that time passes before pressing Confirm, what should happen? → A: Automatically roll the target forward to tomorrow (`Tomorrow at [Time]`), update the Review screen with a clear notice, and require the user to confirm once more before arming.
- Q: When the user selects Edit on the Active Countdown screen (or on a duplicate-schedule conflict), where should the edit flow begin? → A: Open an intermediate Edit menu offering "Change time" or "Change power action" (with Back returning to the active schedule unchanged). Choosing "Change time" lets the user pick either relative duration or exact clock time (not restricted to the original mode) while keeping the existing action; choosing "Change power action" lets the user pick a new action while keeping the existing target time. Both paths go through Review before replacing the active schedule.
- Q: What if the original active schedule reaches zero and executes (e.g., Lock or Sleep) while the user is still inside the Edit flow before confirming? → A: The original unedited action executes on time and editing is no longer allowed; the interface detects that the original schedule is no longer live (both during edit screens and at confirmation), clears the finished state, and returns cleanly to the Main Menu instead of staying on an edit screen or arming a stale edit.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reliable Background Schedule Persistence & Invisible Execution (Priority: P1)

A user schedules a power action and closes the Smart Power interface. The scheduled timer runs completely invisibly in the background with no extra window popping up on screen that the user could accidentally close. When the user reopens Smart Power later, the application reliably detects that the background task is still alive and resumes showing the active countdown instead of clearing the schedule. If the background task ever stops unexpectedly due to an error, the schedule is marked as failed with a clear explanation rather than remaining stuck as active.

**Why this priority**: A power scheduler that loses active schedules on reopen, exposes a fragile console window, or stays stuck when its background task crashes cannot be trusted for its core purpose.

**Independent Test**: Schedule an action, verify no secondary console window appears on screen, close and reopen the application, and confirm the live countdown is still displayed. Simulate an unexpected background task failure and verify the schedule transitions out of the active state with a clear failure reason.

**Acceptance Scenarios**:

1. **Given** a user confirms a new power schedule, **When** the background timer starts, **Then** no additional visible window appears on the desktop or taskbar, and the timer continues running even after the user closes the main application window.
2. **Given** an active schedule is running in the background, **When** the user closes and reopens Smart Power, **Then** the application accurately detects the running background task and opens directly to the active countdown view without deleting the schedule.
3. **Given** a background timer encounters an unexpected internal error during execution, **When** the background task terminates, **Then** the schedule status is updated to failed with a clear English error message so the user is informed on next launch rather than seeing a stuck active schedule.

---

### User Story 2 - Consistent Navigation Loop, Schedule Editing & Single-Schedule Enforcement (Priority: P1)

A user navigates smoothly through the Smart Power workflow without getting abruptly exited from the application. Pressing Back returns one step at a time (including from Review back to Action Selection, and from Action Selection back to Time Input). From the active countdown screen, the user can cancel the schedule and return to the Main Menu, edit the schedule cleanly without losing the current timer if they back out, or hide the interface while the background task continues. If two application windows are open at the same time, the application prevents creating a duplicate second schedule and guides the user to edit or cancel the existing active schedule instead.

**Why this priority**: Broken navigation (exiting the entire app on Back or Cancel) and race conditions that allow overlapping schedules directly disrupt everyday usability and operational safety.

**Independent Test**: Walk forward and backward through every screen (Main Menu, Time Input, Action Selection, Review, Active Countdown, Edit, Cancel) verifying Back/Cancel never unexpectedly exits the app. Open two instances simultaneously, confirm a schedule in the first, then attempt to confirm a schedule in the second and verify the duplicate is blocked with edit/cancel options.

**Acceptance Scenarios**:

1. **Given** the user is on the Review screen, **When** the user presses Back or declines confirmation, **Then** the application returns to the Action Selection screen instead of exiting.
2. **Given** the user is on the Action Selection screen, **When** the user presses Back, **Then** the application returns to the Time Input screen instead of jumping back to the Main Menu.
3. **Given** an active schedule is displayed, **When** the user confirms cancellation, **Then** the schedule and its background task are stopped and the application returns to the Main Menu.
4. **Given** an active schedule is displayed, **When** the user chooses Edit, **Then** an Edit menu lets the user choose "Change time" (allowing selection of either relative duration or exact clock time, independent of the original mode, while keeping the current action) or "Change power action" (keeping the current target time), followed by Review and confirmation; upon confirmation, the previous schedule is cleanly replaced, and if the user backs out before confirming, the original schedule remains active unchanged.
5. **Given** an active schedule is displayed, **When** the user declines cancellation in the cancel confirmation prompt, **Then** the application returns cleanly to the active countdown view without degrading responsiveness across repeated cancel-and-decline attempts.
6. **Given** an active schedule finishes, expires, or fails while the application window is open, **When** the user acknowledges the status message, **Then** the application returns to the Main Menu.
7. **Given** two application windows are open before any schedule exists and Window A confirms a schedule first, **When** the user attempts to confirm a schedule in Window B, **Then** Window B detects the existing active schedule, refuses to create a second one, and offers the user the choice to edit or cancel the existing schedule.

---

### User Story 3 - Accurate Relative Timing, Smooth Countdown & Clear Rollover Formatting (Priority: P2)

A user enters a relative duration such as 25 minutes and takes a minute to choose an action and review the summary. On the Review screen, the user still sees the full 25 minutes, and the 25-minute countdown begins only at the moment of final confirmation. While watching the active countdown, seconds tick down smoothly one by one without visually jumping over seconds. When scheduling by an exact clock time that has already passed today, the user sees a clear, human-friendly next-day notice formatted as `Tomorrow at [Time]`.

**Why this priority**: Inaccurate durations, visually skipping seconds, and raw machine-formatted timestamps undermine user confidence in a time-critical utility.

**Independent Test**: Enter a relative duration of 25 minutes, wait 60 seconds on the Action Selection screen, advance to Review and verify 25 minutes is still shown and the countdown starts from 25:00 upon confirmation. Observe the active countdown for at least 90 continuous seconds and confirm no second value is skipped. Enter an exact clock time earlier than the current time and confirm the rollover notice displays `Tomorrow at [Time]`.

**Acceptance Scenarios**:

1. **Given** the user enters a relative duration of 25 minutes and waits 60 seconds before selecting an action, **When** the Review screen is shown, **Then** the summary displays the full 25 minutes and computes the execution time from the moment the user confirms.
2. **Given** an active schedule is counting down on screen, **When** the user observes the timer over multiple minutes, **Then** each consecutive second is displayed in order without visually skipping seconds (e.g., never jumping directly from 42 to 40).
3. **Given** the user enters an exact clock time that has already passed today (e.g., 3:30 PM when it is 4:00 PM), **When** the time is accepted, **Then** the rollover notice displays a clean human-readable format matching `Tomorrow at 03:30 PM` rather than a raw timestamp string.

---

### User Story 4 - Cause-Specific Grace Period & Forced Retry for Destructive Actions (Priority: P2)

When a scheduled Shutdown or Restart reaches zero and the first standard attempt does not succeed—whether because an open application with unsaved work blocked it or because of another system error such as insufficient permissions—the application informs the user of the actual reason, grants a 2-minute grace period so the user has time to save work or react, and automatically attempts a forced execution when the 2 minutes expire. If the forced attempt still cannot complete (for example, permissions are still missing), the schedule ends in a failed state showing the specific error reason.

**Why this priority**: Users need honest, specific diagnostics when a power action fails, while still getting a predictable 2-minute safety window before a forced shutdown or restart.

**Independent Test**: Simulate both a blocked shutdown/restart attempt and a non-blocking failure (such as access denied) on first execution; verify each displays a distinct, accurate message, transitions to the 2-minute grace period, performs a forced retry after 2 minutes, and either completes or transitions to failed with the specific error message.

**Acceptance Scenarios**:

1. **Given** a scheduled Shutdown or Restart reaches zero and is blocked by running applications, **When** the initial standard attempt fails with a blocking reason, **Then** the schedule enters the 2-minute grace period with a message stating that running applications blocked the action and forced execution will follow after 2 minutes.
2. **Given** a scheduled Shutdown or Restart reaches zero and fails for a non-blocking reason (such as permission denied or system error), **When** the initial standard attempt fails, **Then** the schedule enters the 2-minute grace period with a message stating the actual failure reason (not "blocked by running applications") and noting that a forced retry will occur after 2 minutes.
3. **Given** a destructive schedule is in the 2-minute grace period and the grace period expires, **When** the forced retry succeeds, **Then** the schedule status is recorded as completed.
4. **Given** a destructive schedule is in the 2-minute grace period and the grace period expires, **When** the forced retry still fails (e.g., access denied persists), **Then** the schedule status is updated to failed and the user is shown the specific error message explaining why it failed.

---

### User Story 5 - Safe Simulation Mode, Corrupted State Resilience & Clean Error Boundaries (Priority: P3)

During automated testing or safe dry-run verification, the application performs zero operating system power calls or privilege modifications. If the persisted schedule file becomes corrupted or contains unreadable characters, the application recovers gracefully without crashing. If an unexpected error occurs anywhere in the application, the user sees only a clear, plain-English error message—never raw technical stack traces—while technical details are safely recorded for diagnostics.

**Why this priority**: Protects system integrity during testing, prevents unrecoverable startup crashes from bad local files, and upholds professional English error presentation.

**Independent Test**: Run every power action in simulation mode and verify zero OS privilege or power calls occur. Write invalid/corrupted bytes to the state file and launch the app to verify it opens cleanly to the Main Menu. Trigger an unexpected top-level error and verify no raw stack trace appears in the user output.

**Acceptance Scenarios**:

1. **Given** simulation (dry-run) mode is enabled, **When** any power action (Shutdown, Restart, Sleep, or Lock) is executed, **Then** the action reports a simulated success without invoking any operating system power commands or modifying system privileges.
2. **Given** the persisted schedule file contains invalid or non-UTF-8 byte sequences or malformed data, **When** the application launches or checks schedule state, **Then** it treats the state as empty/unavailable and opens normally without crashing.
3. **Given** an unhandled error occurs at the application entry point, **When** the error is presented to the user, **Then** only a concise, understandable English error message is shown with no raw stack trace printed to the screen, while diagnostic details are written to a log file.

---

### Edge Cases

- What happens when the user sits on the Review screen for an **exact clock time** schedule long enough that the chosen clock time passes before they press Confirm? The application detects at confirmation time that the target timestamp is no longer in the future, rolls it forward to tomorrow (`Tomorrow at [Time]`), updates the Review screen with a clear rollover notice, and asks the user to confirm again before arming.
- What happens when the user edits an active schedule and the original schedule completes, executes (e.g., Lock or Sleep), or expires while the user is still in the Edit flow before confirming? The original unedited schedule executes as scheduled; the interface detects that the original schedule is no longer live (both while waiting on Edit screens and immediately upon Confirm), exits the Edit flow without arming the unconfirmed edit, clears the finished state, and returns cleanly to the Main Menu.
- What happens when the user presses Back or Exit from the Main Menu? Pressing Exit/Quit cleanly terminates the interface without disturbing any background task (if none is active, it simply exits).
- What happens when the state file is temporarily locked or unreadable during a countdown poll? The active screen tolerates transient read hiccups without falsely declaring the schedule ended, while still detecting genuine cancellation or completion.
- What happens if the user closes the terminal window abruptly (via window close button or interrupt) while an active schedule is running? The hidden background task remains unaffected and continues counting down to execution.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST accurately verify whether the background task for a persisted active schedule is still running across application restarts, without falsely discarding live schedules.
- **FR-002**: System MUST run the scheduled background task completely invisibly in the background with no visible console or command window on screen, so users cannot accidentally terminate it by closing a window.
- **FR-003**: System MUST catch unexpected errors inside the background task, update the persisted schedule status to failed with a clear English diagnostic message, and exit cleanly so a dead task never leaves a schedule stuck as active.
- **FR-004**: System MUST NOT invoke any operating system power commands or alter operating system process privileges when simulation (dry-run) mode is active.
- **FR-005**: System MUST safely handle corrupted, truncated, malformed, or invalidly encoded persisted schedule files by treating them as no active schedule rather than crashing.
- **FR-006**: System MUST intercept all unhandled top-level errors and display only a clean, plain-English error message to the user, suppressing raw technical stack traces from user output while recording technical details to a diagnostic log in the local application data folder (`%LOCALAPPDATA%\SmartPower\smart_power.log`, with user-home fallback). Whenever an error or schedule failure screen is shown in the interface, the system MUST display the diagnostic log file path so the user knows where to inspect technical details.
- **FR-007**: System MUST enforce a strict single-active-schedule limit by re-checking live schedule state immediately before confirming and arming any new schedule.
- **FR-008**: When a user attempts to confirm a new schedule while another active schedule already exists (e.g., from a second open window), the system MUST block creation of a duplicate schedule, inform the user of the existing schedule, and offer options to edit or cancel the existing schedule.
- **FR-009**: System MUST implement a clean, non-recursive screen navigation loop where Back (`Esc`) moves one step backward in the scheduling wizard (Review -> Action Selection -> Time Input -> Main Menu) and never exits the entire application from intermediate wizard steps. Exiting the interface MUST always remain clearly accessible via Main Menu (`Exit`, `Q`, or `Esc`), Active Countdown (`Q` to hide/exit UI while keeping the background task running), and interrupt (`Ctrl+C`) from any screen.
- **FR-010**: System MUST allow users on the Active Countdown screen to: (a) Cancel the schedule (with confirmation) and return to the Main Menu, (b) Edit the active schedule via an Edit menu offering "Change time" (letting the user choose either relative duration or exact clock time regardless of the original mode while preserving the existing action) or "Change power action" (preserving the existing target time), followed by Review and confirmation—leaving the existing schedule completely untouched if aborted before confirmation, and automatically exiting the Edit flow back to the Main Menu (clearing finished state without arming a stale edit) if the original active schedule finishes, expires, or stops before the edit is confirmed, and (c) Quit/Hide the interface while leaving the background task running.
- **FR-011**: System MUST return the user to the Main Menu after a schedule is cancelled or after the user acknowledges a completed, expired, or failed schedule message.
- **FR-012**: System MUST display next-day exact-time rollover notifications in a human-friendly format (`Tomorrow at [Time]`, e.g., `Tomorrow at 03:30 PM`) instead of raw timestamp strings. If an exact clock time becomes past while waiting on the Review screen, pressing Confirm MUST roll it forward to `Tomorrow at [Time]`, show a clear rollover notice on Review, and require one more confirmation before arming.
- **FR-013**: When the initial standard attempt of a destructive action (Shutdown or Restart) fails, the system MUST distinguish between application-blocked failures and other failures (such as permission denial or OS errors), display a cause-specific English message, and grant a 2-minute grace period before attempting forced execution.
- **FR-014**: After the 2-minute grace period expires, the system MUST attempt forced execution of the destructive action; if the forced attempt still fails, the system MUST mark the schedule as failed and present the specific failure reason to the user.
- **FR-015**: For relative-duration schedules, the system MUST retain the user's requested duration across Action Selection and Review, display the full requested duration on the Review screen, and compute the target execution timestamp only at the moment of final confirmation.
- **FR-016**: System MUST render the active countdown smoothly so consecutive seconds decrement one by one without visually skipping seconds during normal operation.
- **FR-017**: All user-facing messages, prompts, status badges, and error descriptions introduced or updated by this feature MUST be written in clear English.
- **FR-018**: When the user enters an invalid duration or clock time on the Time Input screen, the system MUST stay on the Time Input screen, display the inline validation error, and keep the current input editable in place without resetting or navigating backward.

### Key Entities

- **Active Schedule**: Represents the single permitted scheduled power operation, including its unique identifier, chosen power action, scheduling mode (relative duration vs. exact clock time), target execution time, current lifecycle status (armed, grace period, completed, cancelled, expired, failed), background task identifier, grace-period flag, and cause-specific status/error message.
- **Pending Schedule Draft**: Represents an in-progress user selection during the wizard or edit flow—holding either an unanchored relative duration (in seconds) or an exact clock time, plus the chosen power action—until final confirmation converts it into an Active Schedule.
- **Action Execution Outcome**: Represents the result of attempting a power operation, including whether it succeeded, whether it was blocked by running applications versus a non-blocking failure, and a human-readable diagnostic message.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of active schedules remain intact and visible when closing and reopening Smart Power, with zero false "stale schedule" deletions while the background task is alive.
- **SC-002**: 0 visible secondary console or command windows appear on screen when starting or running a background power schedule.
- **SC-003**: 100% of navigation paths (Back from Review, Back from Action Selection, Cancel confirmation, Cancel decline, Edit flow, post-completion acknowledgment) follow the defined screen loop without unintended application exits or stack growth.
- **SC-004**: 100% of concurrent schedule creation attempts across multiple open windows are blocked from creating duplicate active schedules, offering Edit/Cancel of the existing schedule instead.
- **SC-005**: Relative-duration schedules show 100% of the requested duration on the Review screen regardless of how long the user spends on Action Selection, with actual countdown starting within 1 second of final confirmation.
- **SC-006**: During a continuous 120-second observation of the active countdown display, 0 seconds are visually skipped.
- **SC-007**: 100% of simulated destructive-action failures (both blocked and non-blocking) display an accurate cause-specific message, enter the 2-minute grace period, execute a forced retry upon expiration, and report final success or specific failure reason.
- **SC-008**: 0 operating system power or privilege calls occur during simulation (dry-run) runs, 0 crashes occur when loading corrupted/invalid-UTF-8 state files, and 0 raw technical stack traces appear in user-facing output on unhandled errors.

## Assumptions

- **Hidden background execution over system tray (Issue #2.1)**: Running the background task completely invisibly in the Windows background (with no console window and no system tray icon) is selected as the primary approach for this phase. This keeps the application lightweight, prevents accidental window closure, and aligns with the project constitution's minimal-dependency and YAGNI principles. A system tray icon can be evaluated later during the planned UI/menu redesign.
- **Explicitly Out of Scope**:
  - Issue #9 (quickstart command mismatch) is already resolved in documentation and excluded from this specification.
  - Issue #10 (full-panel dark background styling across all menus) is intentionally deferred to a future UI and menu redesign feature.
- **Single-user Windows desktop context**: Smart Power targets interactive Windows desktop sessions for a single active schedule at a time, consistent with existing project scope.
- **Grace period duration**: The 2-minute (120-second) grace period applies specifically to destructive actions (Shutdown and Restart) on their first failed attempt; non-destructive actions (Sleep and Lock) report completion or failure directly.
