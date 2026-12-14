# Feature Specification: TUI Polish, Input Discipline & UX Fixes

**Feature Branch**: `004-tui-polish-ux-fixes`

**Created**: 2026-12-14

**Status**: Draft

**Target Release**: `0.2.1`

**Input**: User description: "Version 0.2.1 fixes the issues discovered in 0.2.0: (1) Strict navigation key discipline: only Tab or Space (and Shift+Tab) may move between main form sections; Up/Down on Quick presets or Mode tabs must not jump between sections; the adjacent unit/period selector (min/hr or AM/PM) must not be a separate Tab/Space section and must only be entered/exited via Left/Right from the time input; keyboard shortcuts and digits must work even when the active OS keyboard layout is non-English (e.g. Persian). (2) Returning to Quick presets after clearing Duration and pressing Enter on the highlighted preset (e.g. 15m) must immediately apply and confirm that preset instead of raising 'Enter a duration'. (3) Confirmation ('Armed:') and post-execution status messages (e.g. after Sleep/Lock) disappear too quickly without waiting for a keypress; keep them visible until the user can read and acknowledge them. (4) Make the layout vertically taller, cleaner, more minimal and mature; remove redundant clutter such as the small 'Remaining' text below the progress bar when big countdown digits are already shown. (5) Decide and specify whether editing only the power action should preserve or reset the countdown progress bar (e.g. 4 of 10 minutes elapsed). (6) On Exact time entry, do not require typing a colon: accept 4-digit clock input like '1234' as 12:34, while rejecting ambiguous 3-digit input like '143'."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Strict Keyboard Focus & Layout-Independent Shortcuts (Priority: P1)

A user navigates the Setup/Edit screen and Home dashboard predictably using the keyboard, even if their operating system keyboard language is currently set to Persian or another non-English layout. Moving between main form sections (`Mode Tabs`, `Quick` presets, `Time/Duration`, and `Power Action`) happens exclusively via `Tab`, `Space`, and `Shift+Tab`. Pressing `Up` or `Down` never jumps out of `Quick` or `Mode Tabs` into another section. The adjacent unit (`min`/`hr`) or period (`AM`/`PM`) selector is treated as part of the `Time/Duration` row—reachable only with `Right` from the time field and exited back with `Left`—never as an independent `Tab`/`Space` stop.

**Why this priority**: Unpredictable focus jumps, extra `Tab` stops, and non-working shortcuts on a Persian keyboard block basic daily usage and violate the interaction rules agreed for `0.2.0`.

**Independent Test**: Can be fully tested by walking every section with `Tab`/`Space`/`Shift+Tab`, pressing `Up`/`Down` on `Quick` and `Mode Tabs`, entering/exiting the selector with `Right`/`Left`, and triggering shortcuts (`N`, `Q`, `E`, `C`, `M`, `Y`, `V`) plus digits under a non-English keyboard layout.

**Acceptance Scenarios**:

1. **Given** focus is on `Quick` presets or `Mode Tabs` on the Setup/Edit screen, **When** the user presses `Up` or `Down`, **Then** focus remains on that same section and does not jump to `Mode Tabs`, `Duration`, or `Quick`.
2. **Given** focus is on `Time/Duration` (with an active selector such as `min`/`hr` or `AM`/`PM`), **When** the user presses `Tab` or `Space`, **Then** focus moves directly to `Power Action` without stopping on the adjacent selector; pressing `Right` from the time field moves into the selector, and `Left` returns to the time field.
3. **Given** focus is inside the adjacent selector (entered via `Right`), **When** the user presses `Tab` or `Space`, **Then** focus advances to the next main section (`Power Action`); pressing `Shift+Tab` returns to the previous main section.
4. **Given** the user's operating system keyboard layout is set to a non-English layout (such as Persian/Farsi), **When** the user presses any shortcut key (`N`, `Q`, `E`, `C`, `M`, `Y`, `V`) or types localized digit keys (`۰`–`۹`), **Then** every shortcut triggers its intended action and every digit registers cleanly in time fields.

---

### User Story 2 - Reliable Quick Presets & 4-Digit Exact Time Shorthand (Priority: P1)

A user enters schedules effortlessly without fighting empty fields or colons. If the user clears the manual `Duration` input, moves back to `Quick`, and presses `Enter` on any highlighted preset (including the first preset `15m`), that preset is immediately applied and taken to `Review`. On the `Exact` tab, the user can enter 4 digits without a colon (such as `1234` for `12:34`, `0930` for `09:30`, or `1630` for `16:30`) in addition to 1–2 digit hour shorthand (`4` -> `4:00`, `16` -> `16:00`) and `H:MM`/`HH:MM` with a colon, while ambiguous 3-digit numbers without a colon (such as `143`) are rejected with a clear hint.

**Why this priority**: Quick presets and colon-free exact time entry are the primary speed improvements of the redesigned TUI; both currently fail on common real-world inputs.

**Independent Test**: Can be fully tested by clearing `Duration`, returning to `Quick`, pressing `Enter` on `15m`, and testing `Exact` inputs `4`, `16`, `1234`, `0930`, `1630`, `0015`, `9:30`, and `143`.

**Acceptance Scenarios**:

1. **Given** the `Relative` tab where the user cleared `Duration` and moved focus back to `Quick` with `15m` highlighted, **When** the user presses `Enter` without toggling to `30m` first, **Then** `15m` is applied immediately and the user proceeds to `Review`.
2. **Given** the `Exact` tab, **When** the user types `1234` (4 digits, no colon), **Then** it is interpreted as `12:34` with the `AM`/`PM` selector active (`12` is in the 12-hour range) and reflected in the live preview.
3. **Given** the `Exact` tab, **When** the user types `1630` or `0015` (4 digits, no colon), **Then** it is interpreted as `16:30` or `00:15` in automatic 24-hour mode with `AM`/`PM` dimmed/inactive.
4. **Given** the `Exact` tab, **When** the user types `0930` (4 digits starting with `09`), **Then** it is interpreted as `09:30` with `AM`/`PM` active.
5. **Given** the `Exact` tab, **When** the user types an ambiguous 3-digit value without a colon (such as `143`) and presses `Enter`, **Then** confirmation is blocked and a short inline English hint asks for 4 digits (e.g. `0143` / `1430`) or `:` (`1:43` / `14:30`), preserving the input for in-place editing.

---

### User Story 3 - Readable Confirmation & Post-Action Messages Without Premature Dismissal (Priority: P1)

When a user confirms a schedule on `Review`, or returns to the application after a power action such as `Sleep` or `Lock` completes (or a schedule fails/ends/cancels), the status confirmation stays on screen long enough to be read comfortably—waiting for the user to press a key instead of vanishing automatically after a brief timeout.

**Why this priority**: Missing the `Armed` feedback or waking from Sleep/Lock to find the completion/failure message already gone breaks user trust and hides important outcomes.

**Independent Test**: Can be fully tested by confirming a schedule on `Review` and verifying the `Armed` screen waits for user acknowledgment (or keypress), and by opening/completing a `Sleep`/`Lock`/`Cancel`/failed schedule and verifying the status screen stays visible until a key is pressed.

**Acceptance Scenarios**:

1. **Given** the user confirms a schedule on `Review`, **When** the background schedule is armed, **Then** the `Armed` confirmation screen remains visible until the user presses any key (with a clear footer prompt) rather than vanishing automatically in under a second.
2. **Given** an active schedule completes (`Sleep`, `Lock`, etc.), fails, expires, or is cancelled, **When** the status panel is shown, **Then** it remains visible indefinitely until the user presses any key to continue (never auto-closing after a few seconds).

---

### User Story 4 - Mature, Minimal, Vertically Balanced Layout & Continuous Edit Progress (Priority: P2)

Every screen feels calm, uncrowded, and intentionally proportioned in a standard terminal window: the outer frame occupies a balanced vertical height rather than looking compressed, unnecessary duplicate text is removed (including the small `Remaining` countdown text under the progress bar when the large countdown digits already show the remaining time), and Setup/Edit rows have clean visual breathing room without noisy clutter tags. In addition, when editing only the power action of an active schedule (for example changing `Sleep` to `Lock` when 4 of 10 minutes have elapsed), the countdown progress bar preserves continuous progress from the original schedule start (`40%`) instead of jumping back to `0%`.

**Why this priority**: Visual polish and continuous progress semantics complete the professional feel of the `0.2.x` TUI without touching core scheduling behavior.

**Independent Test**: Can be fully tested by rendering all views at 80x24 to verify balanced vertical height and removal of redundant `Remaining` / clutter elements, and by editing only the action of a partially elapsed schedule and verifying the progress bar continues smoothly from its current percentage.

**Acceptance Scenarios**:

1. **Given** the active `Home` countdown dashboard, **When** rendered at standard 80x24 or larger terminal size, **Then** the large countdown digits are the single remaining-time readout and no redundant `Remaining` text appears next to the action name or below the progress bar.
2. **Given** any main screen (`Home`, `Setup/Edit`, `Review`, `Conflict`, `Confirm Cancel`, status/error), **When** rendered at 80x24 or larger, **Then** the frame expands vertically to a balanced, uncramped height with comfortable vertical spacing between sections.
3. **Given** the `Setup/Edit` screen, **When** displayed, **Then** it presents a cleaner, minimal appearance by removing noisy inline bracket/badge clutter while preserving clear focus highlighting, icons, and accessibility without relying on color alone.
4. **Given** an active 10-minute schedule where 4 minutes have elapsed (`40%`), **When** the user edits only the power action (leaving time unchanged) and confirms, **Then** the countdown continues with the exact remaining 6 minutes and the progress bar resumes smoothly from `40%` rather than resetting to `0%`.
5. **Given** an active schedule where the user edits the time (or both time and action), **When** confirmed, **Then** the progress bar starts fresh (`0%`) for the newly scheduled duration.

---

### Edge Cases

- What happens if the user edits `Duration` manually (e.g., types `25`), moves focus back to `Quick` (without pressing `Left`/`Right`), and presses `Enter`? Pressing `Enter` while focused on `Quick` applies the currently highlighted Quick preset (`15m` or whichever preset is highlighted) and proceeds to `Review`; if the user wanted to submit their custom `25` value, they press `Enter` while on `Duration` or `Action`.
- What happens when focus is on `Duration` (in `Relative` mode) with `1:30` or `7:13` (so the `min`/`hr` selector is disabled/dimmed) and the user presses `Right`? Pressing `Right` does nothing (does not enter the dimmed selector); pressing `Tab` or `Space` moves cleanly to `Power Action`.
- What happens when the user types `4` digits in `Exact` mode such as `2500`, `1275`, or `0000`? `2500` (hour `25 > 23`) and `1275` (minute `75 > 59`) are rejected with an inline validation hint; `0000` is valid (`00:00` in 24-hour mode).
- What happens when the user enters `0030` vs `030` vs `30` in `Exact` mode? `0030` (4 digits) -> `00:30` (24-hour mode); `030` (3 digits) -> rejected as ambiguous; `30` (2 digits, hour `30 > 23`) -> rejected because hour must be `0`–`23`.
- What happens if a user on `Armed` or post-action status presses `Ctrl+C` instead of a regular key? `Ctrl+C` exits cleanly with return code `0` without disturbing any armed background worker.
- What happens when the terminal is smaller than 80x24? The compact fallback layout from `0.2.0` still activates without broken borders; the expanded vertical height applies only when terminal height is `>= 24`.

## Requirements *(mandatory)*

### Functional Requirements

**Keyboard navigation & international layouts**

- **FR-001**: On the `Setup / Edit` screen, switching focus between main form sections (`Mode Tabs`, `Quick` presets on Relative, `Time/Duration`, and `Power Action`) MUST occur exclusively via `Tab`, `Space`, and `Shift+Tab`. Pressing `Up` or `Down` while focused on `Mode Tabs` or `Quick` presets MUST NOT move focus to another section.
- **FR-002**: The adjacent dynamic selector (`min`/`hr` or `AM`/`PM`) MUST NOT be a stop in the `Tab` / `Space` / `Shift+Tab` cycle from `Time/Duration`; entering the selector MUST happen exclusively via `Right` from `Time/Duration` (when active) and returning to `Time/Duration` via `Left`. If `Tab`, `Space`, or `Shift+Tab` is pressed while inside the selector, focus MUST leave the selector to the next (`Power Action`) or previous (`Quick` / `Mode Tabs`) main section cleanly.
- **FR-003**: All letter keyboard shortcuts (`N`, `Q`, `E`, `C`, `M`, `Y`, `V`) MUST work reliably regardless of the active operating system keyboard language/layout (including non-Latin layouts such as Persian/Farsi), and localized digit keys (`۰`–`۹`) MUST be accepted as numeric input in time fields.

**Quick presets & 4-digit exact time input**

- **FR-004**: When focus is on `Quick` presets (`Relative` tab) and the user presses `Enter`, the currently highlighted Quick preset MUST immediately be applied to the schedule draft (even if `Duration` was previously cleared or modified) and validated/submitted to `Review`.
- **FR-005**: When focus moves away from `Quick` or the user manually edits/clears `Duration` so it no longer matches a preset, the UI MUST NOT show a misleading active preset selection; when focus returns to `Quick`, the focused preset highlight indicates which preset `Enter` will apply.
- **FR-006**: On the `Exact` tab, the time field MUST accept 4 consecutive digits without a colon (`HHMM`, e.g., `1234`, `0930`, `1630`, `0015`) as `HH:MM`, applying the same automatic 12-hour (`01`–`12` activates `AM`/`PM`) vs. 24-hour (`00` and `13`–`23` dims `AM`/`PM`) detection based on the two-digit hour.
- **FR-007**: On the `Exact` tab, 1–2 digit hour-only input (`4`, `16`, `0`) and colon-separated input (`H:MM` or `HH:MM` with two minute digits) MUST continue to work, while ambiguous 3-digit input without a colon (such as `143`) MUST be rejected at confirmation with a clear English inline hint instructing the user to enter 4 digits or use `:`.

**Confirmation & status persistence**

- **FR-008**: The `Armed` confirmation screen shown after confirming a schedule on `Review` MUST remain visible until the user presses any key (displaying a clear prompt such as `Press any key to start countdown.`), rather than auto-dismissing after a short timer.
- **FR-009**: All post-action and finished-schedule status screens (completed `Sleep`/`Lock`, `FAILED`, `EXPIRED_SLEEP`, `CANCELLED`, `SCHEDULE ENDED`) MUST remain visible until the user presses any key to continue, with no automatic timeout dismissal.

**Minimal mature layout & edit progress continuity**

- **FR-010**: The shared screen frame MUST use a vertically balanced layout with comfortable vertical spacing and minimum target height filling standard terminals (`>= 24` rows) so screens do not appear vertically cramped, while keeping the compact fallback below `80x24`.
- **FR-011**: On the active `Home` countdown dashboard, the redundant small `Remaining HH:MM:SS` readout MUST be removed so the large block countdown digits serve as the sole remaining-time display.
- **FR-012**: Visual clutter across `Setup / Edit` and secondary screens MUST be reduced (cleaner spacing, removing redundant inline noise/tags such as verbose bracket labels and mode-switch prose hints where footer hints already cover them) while keeping clear action icons, destructive vs. safe visual distinction, and the existing color palette.
- **FR-013**: When editing **only the power action** of an active schedule (without modifying the time), the confirmed schedule MUST preserve the original schedule creation timestamp so the countdown progress bar continues smoothly from its current elapsed percentage rather than resetting to `0%`. When the user modifies the time (or both time and action), the progress bar MUST reset to `0%` for the new target.

**Scope protection**

- **FR-014**: Consistent with `0.2.0` `FR-025`, this feature MUST NOT alter the background worker process, state file schema, Windows power actions, grace-period behavior, diagnostic logging, or dry-run behavior; release version MUST be bumped to `0.2.1`.

### Key Entities

- **Continuous Progress Baseline**: The persisted schedule creation timestamp preserved across action-only edits so elapsed percentage stays continuous while the countdown continues toward the unchanged target time.
- **Exact Four-Digit Shorthand**: A 4-digit `HHMM` exact-time interpretation rule alongside 1–2 digit hour-only (`H`/`HH`) and colon (`H:MM`/`HH:MM`) formats, explicitly rejecting 3-digit colonless inputs.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of main section changes on `Setup / Edit` happen exclusively via `Tab`, `Space`, and `Shift+Tab`; 0 `Up`/`Down` presses on `Quick` or `Mode Tabs` move focus across sections, and `Tab`/`Space` from `Time/Duration` never stops on the adjacent selector.
- **SC-002**: 100% of letter shortcuts (`N`, `Q`, `E`, `C`, `M`, `Y`, `V`) and numeric inputs work identically under both English and Persian/Farsi OS keyboard layouts.
- **SC-003**: Clearing `Duration`, returning to `Quick`, and pressing `Enter` on `15m` succeeds on the first press (`0` false validation errors).
- **SC-004**: 100% of `Exact` 4-digit valid inputs (`1234`, `0930`, `1630`, `0015`) resolve accurately without typing `:`, and 100% of 3-digit colonless inputs (`143`) are blocked with a clear hint.
- **SC-005**: `Armed` and post-action (`Sleep`/`Lock`/finished/cancelled) status screens remain visible indefinitely (verified across a simulated idle wait longer than the previous 8-second timeout) until a keypress occurs.
- **SC-006**: Active `Home` dashboard contains `0` duplicate `Remaining` time readouts, and rendered frames at `80x24` exhibit balanced vertical spacing without cramped vertical packing or broken borders.
- **SC-007**: Editing only the power action on a 40%-elapsed schedule results in `~40%` progress continuity immediately after confirmation (`0%` regression to zero), while changing time resets progress to `0%`.

## Assumptions

- Preserving continuous progress on action-only edits (`FR-013`) uses the existing schedule start timestamp field without changing the persisted state file schema (`FR-014`).
- Waiting for a keypress on `Armed` (`FR-008`) keeps the cue crisp and responsive while guaranteeing the user can always read which action was armed before entering the live countdown; if the user prefers a timed 2–3 second pause instead of a keypress wait, this can be adjusted during `/speckit-clarify`.
- Visual decluttering (`FR-012`) retains distinct icons/colors for destructive (`Shutdown`, `Restart`) vs. non-destructive (`Sleep`, `Lock`) actions without relying on color alone.
- All automated tests and dry-run verification remain `100%` passing with `0` skips under `SMART_POWER_DRY_RUN=1`.
