# Feature Specification: TUI Redesign & Effortless Time Input

**Feature Branch**: `003-tui-redesign-easy-time-input`

**Created**: 2026-12-12

**Status**: Draft

**Target Release**: `0.2.0`

**Input**: User description: "Version 0.2.0 focuses on a beautiful, professional terminal interface and on making the app comfortable to use, especially time entry. Rewrite everything related to the TUI look and feel: the current interface is too plain and dry. Make it richer, more beautiful and dynamic, like a top-tier professional TUI, using animated elements where useful, especially on the remaining-time countdown (not noisy or confusing, but not lifeless either). Keep the current color palette mostly unchanged; everything else may be rewritten. Reduce menu complexity as much as possible. Time entry (relative and exact) must be fast and easy instead of requiring every digit and letter to be typed exactly. Remove typed letters such as AM/PM (exact) and m/h (relative); instead, place a selector next to the number field (with comfortable spacing), reachable with Left/Right (or a better method), and switch its value with Up/Down. The goal is appearance, ease of use and appeal, not changes to the core scheduling engine."

## Clarifications

### Session 2026-12-12

- Q: Should typing a full segment auto-advance focus to the next segment? → A: No; remove auto-advance completely so users move between fields explicitly.
- Q: Should the scheduling flow use a unified 3-screen hub (`Home` <-> `Setup/Edit` -> `Review` -> `Home`) with browser-style `Relative`/`Exact` tabs and merged time + action selection (for both create and edit)? → A: Yes; `Home` shows the idle dashboard (`New Schedule`, `Exit`) when empty and the active countdown dashboard (`Edit`, `Cancel`, `Quit`) when a schedule is running; `Setup/Edit` merges time and action into one tabbed screen so editing lets the user change time, action, or both in place.
- Q: Which keys should switch form sections vs. switch `Relative`/`Exact` tabs? → A: `Tab` and `Space` move to the next form section (`Shift+Tab` moves back); `M` (or `Left`/`Right` when focused on the tab bar) switches between `Relative` and `Exact` tabs.
- Q: Should the `Relative` tab include quick duration presets, and where should they appear? → A: Yes; place a `Quick` preset row (`15m`, `30m`, `1h`, `1h 30m`, `2h`) above the `Duration` input row.
- Q: How should relative and exact time inputs handle colon (`:`) and 12h/24h formats? → A: Dynamically: in `Relative`, a plain number activates the adjacent `min`/`hr` selector, whereas typing `:` (`H:MM`, e.g., `7:13`) automatically disables/dims the selector and interprets hours and minutes; in `Exact`, an hour alone (e.g., `4` or `16`) defaults to `:00` unless the user types `:`, hours `1`–`12` keep the adjacent `AM`/`PM` selector active, and hours `0` and `13`–`23` automatically switch to 24-hour mode and disable/dim `AM`/`PM`.
- Q: What should pressing `Enter` do on the merged `Setup / Edit` screen when focus is on `Quick`, `Duration/Time`, or `Action`? → A: Immediately proceed to `Review` from any section whenever the current time value is valid (using the currently selected power action).
- Q: Where should initial focus land when opening the `Relative` tab of `Setup / Edit` with `Quick` presets above `Duration`? → A: Initial focus starts on `Quick` (top of the form), and typing any digit (`0`–`9`) immediately shifts focus into `Duration` and inserts that digit.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Effortless Dynamic Time Entry Without Typing Units (Priority: P1)

A user wants to schedule a power action quickly without memorizing strict formats or typing unit letters. On the `Relative` tab of the unified Setup screen, they can pick a quick preset (`15m`, `30m`, `1h`, `1h 30m`, `2h`) from the top row, or type a plain number (such as `25`) and switch the adjacent `min`/`hr` selector with arrow keys, or type `H:MM` (such as `1:30` or `7:13`) which automatically deactivates the unit selector and previews the exact duration and target clock time. On the `Exact` tab, they can type an hour alone (such as `4` for `4:00` or `16` for `16:00`) or include `:MM` (such as `9:30`); hours `1`–`12` keep the adjacent `AM`/`PM` selector active, while `0` and `13`–`23` automatically deactivate `AM`/`PM` in 24-hour mode. Focus never auto-jumps unexpectedly; the user moves deliberately with `Left`/`Right`, `Tab`/`Space`, and `Up`/`Down`.

**Why this priority**: Time entry is the step every schedule passes through and is currently the main source of friction and input errors. Fixing it delivers the largest usability gain even without any visual redesign.

**Independent Test**: Can be fully tested by creating a relative schedule via quick preset (`1h 30m`), plain number (`25` + `min`, `2` + `hr`), and colon duration (`7:13`), plus exact schedules in 12-hour (`4` + `PM`, `9:30` + `PM`) and 24-hour (`16`, `0:30`) modes using only digits, `:`, and navigation keys, and confirming the Review screen shows the intended duration and clock time.

**Acceptance Scenarios**:

1. **Given** the `Relative` tab of the Setup screen, **When** the user selects the `1h 30m` quick preset, **Then** the duration is populated to 1 hour 30 minutes and the live preview updates immediately.
2. **Given** the `Relative` tab, **When** the user types `2`, moves to the adjacent unit selector, switches it to `hr` with Up/Down, and proceeds, **Then** the schedule draft holds a 2-hour duration.
3. **Given** the `Relative` tab, **When** the user types `7:13`, **Then** the adjacent `min`/`hr` selector automatically becomes inactive/dimmed, and the live preview clearly shows `7h 13m` along with the resolved clock time.
4. **Given** the `Exact` tab, **When** the user types `4` (without `:00`) and sets the active `AM`/`PM` selector to `PM`, **Then** the schedule targets `04:00 PM` (today, or `Tomorrow at 04:00 PM` if already passed).
5. **Given** the `Exact` tab, **When** the user types `16` or `16:30` or `0:15`, **Then** the adjacent `AM`/`PM` selector automatically becomes inactive/dimmed and the live preview shows the 24-hour target time (with today/tomorrow clarity).
6. **Given** any time entry field, **When** the user enters an out-of-range value (e.g. relative `0`, `0:00`, `24:01`, `25` hours; exact hour `24`, minute `75`), **Then** the field is highlighted inline with a short English hint, confirmation is blocked, and the input is preserved in place for editing.
7. **Given** any time entry field, **When** the user types digits or `:`, **Then** focus does not auto-jump to another field; non-digit/non-colon/non-navigation letter keys (other than explicit shortcuts such as `M`) are ignored without error.

---

### User Story 2 - Living, Animated Home Countdown Dashboard (Priority: P1)

The `Home` screen serves as the app's central dashboard. When no schedule is active, it shows a clean idle dashboard with a branded header, current clock, idle status, and clear `New Schedule` / `Exit` actions. After confirming a schedule, `Home` transforms into a polished active countdown dashboard: a large, easy-to-read remaining time, a progress indicator that visibly advances as time passes, a subtle animated element (such as a gentle pulse or spinner) showing the app is alive, the chosen action with its icon/label, the target clock time, and direct `Edit`, `Cancel`, and `Quit` (hide TUI) actions. When fewer than 60 seconds remain or the schedule enters the 2-minute grace period, the dashboard shifts to warning emphasis so the user notices immediately.

**Why this priority**: The countdown dashboard is where users spend the most time looking at the app and is the screen the user specifically called "dry and lifeless". Making `Home` a unified idle/active hub also eliminates unnecessary screen transitions.

**Independent Test**: Can be fully tested by launching with no schedule (verifying idle `Home`), arming a short dry-run schedule (verifying active `Home` countdown, progress indicator, and smooth animation), and observing final-minute and grace-period visual states.

**Acceptance Scenarios**:

1. **Given** no active schedule, **When** the app launches, **Then** the `Home` dashboard displays the header, current time, an idle status indicator, and `New Schedule` / `Exit` controls.
2. **Given** an active schedule, **When** the `Home` dashboard is displayed, **Then** it shows the large remaining time, a progress indicator reflecting elapsed vs. total time, a subtle continuous animated element, the action name/icon, the target time, and `Edit` / `Cancel` / `Quit` controls.
3. **Given** an active schedule, **When** time passes, **Then** the remaining time decrements one second at a time without skipping, the progress indicator advances, and the animated element moves smoothly without flicker.
4. **Given** fewer than 60 seconds remain, **When** the active `Home` dashboard is displayed, **Then** it switches to a visibly heightened "final minute" emphasis using the existing warning color.
5. **Given** the schedule is in the 2-minute grace period, **When** the active `Home` dashboard is displayed, **Then** the grace-period state, its cause-specific message, and the time until forced execution are prominently shown with warning emphasis.
6. **Given** the active `Home` dashboard stays open for a long period, **When** observed, **Then** the animation remains subtle (no full-screen flashing or rapid color cycling) and system resource usage stays low.

---

### User Story 3 - Streamlined 3-Screen Hub & Unified Setup/Edit Flow (Priority: P2)

Creating or editing a schedule takes only three core screens: `Home` -> `Setup / Edit` -> `Review` -> `Home`. On `Setup / Edit`, browser-style tabs at the top (`Relative` | `Exact`) let the user switch modes at any time without backing out to a separate menu, while time entry and power action selection live together on one clean screen. When editing an active schedule from `Home`, the same `Setup / Edit` screen opens pre-populated with the active schedule's current time and action so the user can change only the time, only the action, or both without re-entering unchanged values. All 0.1.1 safety and edge-case behaviors (Review confirmation, exact-time rollover re-confirmation, two-window conflict protection, original schedule executing if it expires during edit, cancel confirmation, hide with `Q`, `Esc` back-step, `Ctrl+C` exit) are preserved identically.

**Why this priority**: Merging time and action into a single tabbed composer and unifying idle/active `Home` removes multiple intermediate menus (`EDIT_MENU`, `EDIT_MODE_SELECT`, separate `ACTION_SELECT`), dramatically reducing friction while preserving every 0.1.1 safeguard.

**Independent Test**: Can be fully tested by walking every flow (create relative, create exact, edit time only, edit action only, edit both, cancel, two-window conflict, expiration during edit, hide with `Q`) and confirming outcomes match 0.1.1 in at most 3 core screens.

**Acceptance Scenarios**:

1. **Given** the idle `Home` dashboard, **When** the user starts a new schedule, **Then** they complete setup in 3 screens (`Home` -> `Setup` -> `Review`) and return to the active `Home` dashboard.
2. **Given** the `Setup / Edit` screen, **When** the user presses `M` (or uses `Left`/`Right` on the top tab bar), **Then** the active tab switches immediately between `Relative` and `Exact` with the active tab visually highlighted like browser tabs.
3. **Given** the `Setup / Edit` screen, **When** the user presses `Tab` or `Space` (or `Shift+Tab` backward), **Then** focus moves cleanly between form sections (Quick presets / Time input / Unit or AM-PM selector / Power action list).
4. **Given** an active schedule on `Home`, **When** the user presses `E` to edit and changes only the power action (leaving time untouched) and confirms on `Review`, **Then** the existing target time is preserved and only the action is updated.
5. **Given** an active schedule on `Home`, **When** the user presses `E` to edit and changes the time (or both time and action) and confirms on `Review`, **Then** the updated schedule replaces the active schedule atomically; if the user cancels with `Esc` before confirming, the active schedule remains untouched.
6. **Given** an edit in progress when the original active schedule finishes or expires before confirmation, **When** the user is on `Setup / Edit` or presses confirm on `Review`, **Then** the original unedited schedule executes as scheduled, the stale edit is aborted without arming, finished state is cleared, and the app returns cleanly to `Home` (or active `Home` if the original schedule is still live during an edit-action zero-remaining edge case, matching 0.1.1).

---

### User Story 4 - Cohesive Professional Look Across All Screens (Priority: P2)

Every screen (`Home`, `Setup / Edit`, `Review`, `Conflict`, `Confirm Cancel`, status/completion, failure, and error panels) shares one visual language: framed layout with header and footer, consistent spacing, icons or glyphs for actions and states, clear focus highlighting, black background across the full frame, and the existing color palette. Short transition cues (for example a brief under-1-second confirmation cue after arming) make the app feel responsive without slowing the user down.

**Why this priority**: Visual consistency turns individual improvements into a professional product, while each screen remains functional on its own.

**Independent Test**: Can be fully tested by rendering every screen at 80x24 and a larger terminal size and verifying the shared header/footer, consistent palette, focus highlighting, and absence of broken borders or overlapping text.

**Acceptance Scenarios**:

1. **Given** any screen, **When** rendered in a standard 80x24 terminal, **Then** it displays a consistent header (app name, version `0.2.0`, current clock) and footer (context-specific key hints) with no broken borders or overlapping text.
2. **Given** a larger terminal (e.g. 160x45), **When** any screen is rendered, **Then** the layout scales gracefully (centered content, no stretched or empty-looking frames).
3. **Given** a failure or error panel, **When** displayed, **Then** it uses the new design, keeps the clean English message, and still shows the diagnostic log file path required in 0.1.1.
4. **Given** the user confirms a schedule on `Review`, **When** arming succeeds, **Then** a brief (under 1 second) visual confirmation cue is shown before returning to the active `Home` dashboard, without requiring an extra key press.

---

### Edge Cases

- What happens when the terminal is smaller than 80x24? The app shows a compact, readable fallback layout (or a short "Please enlarge the window" notice) instead of broken borders, and resumes the full layout when resized.
- What happens when the terminal does not support rich colors or Unicode glyphs well? The interface remains readable with plain ASCII-safe fallbacks; no information is conveyed by color or glyph alone.
- What happens in `Relative` when the user types `:` (e.g. `7:13` or `1:30`) vs. a plain number (`7`)? Typing `:` automatically disables/dims the `min`/`hr` selector and interprets `H:MM` with a live preview (`= 7h 13m -> Today at ...`). Deleting `:` re-enables the `min`/`hr` selector.
- What happens in `Relative` when the user switches the unit after typing a number that becomes out of range (e.g. `30` minutes switched to `30` hours), or types `24:01` or `0:00`? The field is flagged out of range (allowed range: 1 minute to 24 hours) with an inline English hint and confirmation is blocked until fixed.
- What happens in `Exact` when the user types `0` or `13`–`23` vs. `1`–`12`? Hours `0` and `13`–`23` automatically switch to 24-hour mode and disable/dim `AM`/`PM`; hours `1`–`12` keep `AM`/`PM` active (defaulting to the nearest upcoming occurrence). Deleting digits back to `1`–`12` re-enables `AM`/`PM`.
- What happens in `Exact` when the user enters only an hour (e.g. `4` or `16`) without `:MM`? It is treated as `:00` (`04:00` / `16:00`) automatically and reflected in the live preview.
- What happens when the selected exact time has already passed today? The `Setup` screen previews `Tomorrow at [Time]` live as the user edits, consistent with 0.1.1 rollover rules (including Review re-confirmation if the clock passes the target while sitting on Review).
- What happens when the user presses `M` to switch tabs (`Relative` ↔ `Exact`) after entering a value? Switching tabs switches the active time mode cleanly while preserving the currently selected power action.
- What happens when the countdown reaches zero while the animation is running? Animation stops cleanly and the existing completion/failure flow from 0.1.1 is shown in the new design before returning to idle `Home`.
- What happens if the active `Home` dashboard stays open for many hours? Animation and redraws remain smooth and resource usage stays low.

## Requirements *(mandatory)*

### Functional Requirements

**Time entry & unified composer**

- **FR-001**: The `Setup / Edit` screen MUST combine time configuration and power action selection into a single screen with browser-style top tabs (`Relative` | `Exact`) clearly indicating the active tab.
- **FR-002**: On the `Relative` tab, a `Quick` preset row (`15m`, `30m`, `1h`, `1h 30m`, `2h`) MUST appear above the `Duration` input row; selecting a preset MUST immediately populate the duration and update the live preview. When opening the `Relative` tab, initial focus MUST start on `Quick`, and typing any digit (`0`–`9`) while focused on `Quick` MUST immediately move focus to `Duration` and insert that digit.
- **FR-003**: The `Relative` duration row MUST consist of a numeric/colon input field and an adjacent unit selector (`min` / `hr`) separated by comfortable spacing; users MUST NOT need to type `m` or `h`. When the input contains `:` (`H:MM`, e.g. `1:30` or `7:13`), the unit selector MUST automatically become inactive/dimmed and the value MUST be interpreted as hours and minutes.
- **FR-004**: The `Exact` time row MUST consist of a time input field (supporting hour-only such as `4` or `16` defaulting to `:00`, or `H:MM` / `HH:MM`) and an adjacent period selector (`AM` / `PM`) separated by comfortable spacing; users MUST NOT need to type `am` or `pm`. For hours `1`–`12`, the `AM`/`PM` selector MUST be active (defaulting to the nearest upcoming occurrence); for hours `0` and `13`–`23`, 24-hour mode MUST activate automatically and the `AM`/`PM` selector MUST become inactive/dimmed.
- **FR-005**: Focus MUST NOT auto-advance to another field when typing digits. Users MUST move between form sections using `Tab` or `Space` (forward) and `Shift+Tab` (backward), move between a time input and its adjacent active selector using `Left`/`Right`, and switch `Relative` ↔ `Exact` tabs using `M` (or `Left`/`Right` when focused on the tab bar). Pressing `Enter` from any section of `Setup / Edit` MUST proceed directly to `Review` whenever the current time value is valid (using the currently selected power action).
- **FR-006**: Users MUST be able to change an active selector value (`min`/`hr` or `AM`/`PM`) with `Up`/`Down`, and adjust numeric values with `Up`/`Down` within their valid range when focused on a numeric value.
- **FR-007**: Both `Relative` and `Exact` tabs MUST display a live preview of the resolved schedule (e.g. `= 7h 13m (Today at 01:17 AM)` or `Tomorrow at 04:00 PM` / `Today at 16:00`) as the user edits.
- **FR-008**: Out-of-range or incomplete invalid values (relative `< 1m` or `> 24h`, minutes `>= 60` after `:`, exact hour `> 23`) MUST be highlighted inline with a short English hint, confirmation MUST be blocked, and the current input MUST be preserved in place for editing (consistent with 0.1.1 FR-018).
- **FR-009**: Non-digit, non-colon, non-shortcut letter keys on time entry fields MUST be ignored without error.

**Unified Home dashboard, countdown & animation**

- **FR-010**: The `Home` screen MUST act as a unified dashboard: when no schedule is active, it displays idle status with `New Schedule` and `Exit` controls; when a schedule is active, it displays the live countdown dashboard with `Edit`, `Cancel`, and `Quit` (hide TUI while worker continues) controls.
- **FR-011**: The active `Home` countdown dashboard MUST show a large remaining-time display, a progress indicator of elapsed vs. total scheduled time, the action icon and label, the target clock time, and a key hint bar.
- **FR-012**: The active `Home` countdown dashboard MUST include at least one subtle continuous animated element (e.g. pulse, spinner, or animated progress edge) indicating the schedule is alive.
- **FR-013**: The countdown MUST keep the 0.1.1 guarantee of decrementing one second at a time without visually skipping seconds, with animation that does not flicker.
- **FR-014**: The active `Home` dashboard MUST visually distinguish three states: normal, final minute (under 60 seconds), and grace period (with cause-specific message and time to forced execution).
- **FR-015**: Animations MUST stay subtle: no full-screen flashing, no rapid color cycling, and idle resource usage MUST remain low (consistent with Constitution VI).

**Menus, layout, edit flow & consistency**

- **FR-016**: Every screen MUST share a common frame: header (app name, version `0.2.0`, current clock), body, and footer key-hint bar listing only keys valid on that screen, rendered on the dark/black background palette.
- **FR-017**: The `Home` dashboard MUST offer single-key shortcuts displayed beside each control (`N` New / `Q` Exit when idle; `E` Edit / `C` Cancel / `Q` Quit when active), in addition to `Up`/`Down` + `Enter` where applicable.
- **FR-018**: Creating or editing a schedule MUST complete within the 3-screen hub flow (`Home` -> `Setup / Edit` -> `Review` -> `Home`).
- **FR-019**: Power action selection inside `Setup / Edit` MUST show each action with a distinct icon/glyph (with ASCII fallback) and short description, with clear focus highlighting; destructive actions (`Shutdown`, `Restart`) MUST be visually distinguishable from non-destructive ones (`Sleep`, `Lock`).
- **FR-020**: Opening `Setup / Edit` in Edit mode MUST pre-populate the active schedule's current time and power action so the user can modify only the time, only the action, or both; unchanged values MUST be preserved, and aborting with `Esc` MUST leave the active schedule untouched.
- **FR-021**: The `Review` screen MUST summarize action, target time, duration, and safety note in the new design and keep all 0.1.1 confirmation, relative-duration anchoring at confirmation, exact-time rollover re-confirmation, edit-expiration, and two-window conflict rules.
- **FR-022**: All screens (including `Conflict`, `Confirm Cancel`, completion, failure, and error panels) MUST use the new design while preserving 0.1.1 behavior, message meaning, and the diagnostic log file path display.
- **FR-023**: The interface MUST render without broken borders or overlapping text at a minimum terminal size of 80x24, scale gracefully on larger terminals, and show a readable fallback when the terminal is smaller.
- **FR-024**: The existing color palette MUST be preserved as the basis of the design; new shades MAY be added only as tints of existing colors. All user-facing text MUST remain in clear English (Constitution VIII).

**Scope protection**

- **FR-025**: This feature MUST NOT change the scheduling engine, background worker, state file format, power actions, grace-period logic, logging, or dry-run behavior delivered in 0.1.1; all 0.1.1 functional behavior MUST remain identical.

### Key Entities

- **Unified Composer Draft**: Holds the active tab (`Relative` or `Exact`), the raw/parsed time value, selector state (`min`/`hr` or `AM`/`PM` plus active/disabled state), selected power action, whether the user modified time during edit, and validation state.
- **Quick Duration Preset**: A predefined relative duration option (`15m`, `30m`, `1h`, `1h 30m`, `2h`) displayed above the `Duration` field on the `Relative` tab.
- **Dynamic Selector**: A cyclic option control (`min`/`hr` or `AM`/`PM`) adjusted with `Up`/`Down` when focused and automatically disabled/dimmed when the input format makes it unnecessary (`H:MM` in Relative or 24-hour `0`/`13`–`23` in Exact).
- **Screen Frame**: The shared header, body, and footer key-hint bar presented on every screen.
- **Countdown Visual State**: Normal, final minute, or grace period, determining emphasis, colors, and animation intensity on the active `Home` dashboard.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A first-time user can create a relative schedule (e.g. via `30m` preset or typing `25`, Lock) in under 10 seconds and an exact schedule (e.g. `16` or `9:30` PM, Shutdown) in under 15 seconds without consulting help.
- **SC-002**: 0 unit letters (`m`, `h`, `am`, `pm`) need to be typed to enter any valid relative or exact time.
- **SC-003**: Time-entry input errors (rejected confirmations) drop by at least 80% compared to 0.1.1 in a scripted test of 20 typical entries.
- **SC-004**: During a continuous 120-second observation of the active `Home` countdown dashboard, 0 seconds are visually skipped and the animation shows no visible flicker.
- **SC-005**: 100% of screens render without broken borders or overlapping text at 80x24 and at a large terminal size (e.g. 160x45).
- **SC-006**: 100% of 0.1.1 behavioral scenarios (create, review rollover, edit time, edit action, edit both, cancel, conflict, hide with Q, Esc back-step, Ctrl+C, grace period, failure display with log path) produce identical outcomes in 0.2.0.
- **SC-007**: Leaving the active `Home` dashboard open causes no noticeable slowdown of the PC compared to 0.1.1 (system load from the app stays negligible on a typical PC).
- **SC-008**: In an informal review, the user rates the new interface as clearly more attractive and easier to use than 0.1.1 on every main screen.

## Assumptions

- The existing color palette is kept as the visual basis; the user is satisfied with it.
- Animations are cosmetic only and must not affect timing accuracy or background execution.
- The app continues to run in standard Windows terminals (Windows Terminal, PowerShell, CMD) with the same single third-party UI dependency; no new third-party dependency is assumed.
- Automated tests that check specific UI text or layout from 0.1.1 will be updated to the new design; behavioral tests must keep passing unchanged.
- The deferred 0.1.1 item "black background on all screens" (Issue #10) is naturally covered by the shared screen frame of this redesign.
- Tray icon, sounds, notifications, and new power actions remain out of scope.
