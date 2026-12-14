# Feature Specification: TUI Polish, Input Discipline & UX Fixes

**Feature Branch**: `004-tui-polish-ux-fixes`

**Created**: 2026-12-14

**Status**: Draft

**Target Release**: `0.2.1`

**Input**: User description: "Version 0.2.1 fixes the issues discovered in 0.2.0: (1) Strict navigation key discipline: only Tab or Space (and Shift+Tab) may move between main form sections; Up/Down on Quick presets or Mode tabs must not jump between sections; the adjacent unit/period selector (min/hr or AM/PM) must not be a separate Tab/Space section and must only be entered/exited via Left/Right from the time input; keyboard shortcuts and digits must work even when the active OS keyboard layout is non-English (e.g. Persian). (2) Returning to Quick presets after clearing Duration and pressing Enter on the highlighted preset (e.g. 15m) must immediately apply and confirm that preset instead of raising 'Enter a duration'. (3) Confirmation ('Armed:') and post-execution status messages (e.g. after Sleep/Lock) disappear too quickly without waiting for a keypress; keep them visible until the user can read and acknowledge them. (4) Make the layout vertically taller, cleaner, more minimal and mature; remove redundant clutter such as the small 'Remaining' text below the progress bar when big countdown digits are already shown. (5) Decide and specify whether editing only the power action should preserve or reset the countdown progress bar (e.g. 4 of 10 minutes elapsed). (6) On Exact time entry, do not require typing a colon: accept 4-digit clock input like '1234' as 12:34, while rejecting ambiguous 3-digit input like '143'."

## Clarifications

### Session 2026-12-14

- Q: When editing only the power action of an active schedule, should the progress bar preserve continuous progress or reset to 0%? → A: Preserve continuous progress (do not reset to 0%); reset only when time is modified.
- Q: How should the `Armed` confirmation screen vs. post-execution status messages dismiss? → A: `Armed` auto-dismisses after 2 seconds (and may proceed immediately if a key is pressed), whereas all post-execution/finished/cancelled/failed status messages wait indefinitely until the user presses a key.
- Q: Should `Mode Tabs` (`Relative | Exact`) remain in the `Tab` / `Space` / `Shift+Tab` cycle? → A: Yes; `Tab` / `Space` / `Shift+Tab` cycles `Mode Tabs` <-> `Quick` (Relative only) <-> `Time/Duration` <-> `Power Action`, while excluding the adjacent `min`/`hr` or `AM`/`PM` selector (which is entered/exited via `Right`/`Left`).
- Q: Should 4-digit colonless `HHMM` shorthand apply only to `Exact` or to both `Exact` and `Relative`? → A: Apply 4-digit `HHMM` shorthand to `Exact` only (because in `Relative`, 4-digit numbers like `1200` are valid plain-minute durations such as `1200 min = 20h`, so interpreting them as `12:00` would conflict and confuse users).
- Q: Should power action icons be updated? → A: Yes; replace the generic geometric symbols for `Shutdown`, `Sleep`, and `Lock` with recognizable, domain-appropriate icons (power symbol, crescent moon, padlock) while keeping `Restart` and ASCII-safe fallbacks.
- Q: When focus returns to `Quick` after the user manually typed a custom `Duration` (e.g., `25`), should pressing `Enter` overwrite it with `15m`? → A: No; pressing `Enter` on `Quick` applies the highlighted preset when `Duration` is empty (or when the user navigated presets with `Left`/`Right`), but preserves a manually typed custom duration if the user did not toggle presets.
- Q: Should selected/focused choices on `Setup / Edit` (`Relative`/`Exact` tabs, `Quick` presets, time/selector controls, power actions) have stronger contrast and prominence? → A: Yes; significantly increase color/background contrast between selected vs. unselected items (keeping the existing palette family) and give selected controls slightly larger visual presence via fuller padding/highlight bars.
- Q: Which inline labels/tags should be removed during `Setup / Edit` decluttering (`FR-012`)? → A: Remove ONLY the `[power]`/`[safe]` tags; preserve helpful inline guidance labels (such as `(M to switch)`, `(min/hr)`/`(H:MM)`/`(24h)`, input hints, action descriptions, and footer hints) as much as possible.
- Q: Live-terminal feedback on `0.2.1`: interior content appears left-aligned inside the centered frame and the lower half of the frame flickers during live refreshes — how should both be handled? → A: Horizontally and vertically center the interior body block inside `screen_frame()` across all screens (`FR-010`), and eliminate lower-half flicker and screen-transition flashes by running a single persistent session-level alternate-screen `Live(..., auto_refresh=False, screen=True)` across `_loop()` (overwriting in-place from `Control.home()` without destructive bottom-to-top `ERASE_IN_LINE` wiping) while removing repeated `console.clear()` calls except on terminal `resize` (`FR-010`).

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

A user enters schedules effortlessly without fighting empty fields or colons. If the user clears the manual `Duration` input, moves back to `Quick`, and presses `Enter` on any highlighted preset (including the first preset `15m`), that preset is immediately applied and taken to `Review`. On the `Exact` tab, the user can enter 4 consecutive digits without a colon (such as `1234` for `12:34`, `0930` for `09:30`, `1630` for `16:30`, or `0015` for `00:15`) in addition to 1–2 digit hour shorthand (`4` -> `4:00`, `16` -> `16:00`) and `H:MM`/`HH:MM` with a colon, while ambiguous 3-digit exact times without a colon (such as `143`) are rejected with a clear hint. On the `Relative` tab, plain numbers (e.g., `25`, `120`, `1200`) continue to pair unambiguously with `min`/`hr` alongside `H:MM` colon input.

**Why this priority**: Quick presets and colon-free 4-digit exact time entry are the primary speed improvements of the redesigned TUI; both currently fail on common real-world inputs.

**Independent Test**: Can be fully tested by clearing `Duration`, returning to `Quick`, pressing `Enter` on `15m`, testing `Exact` inputs (`4`, `16`, `1234`, `0930`, `1630`, `0015`, `9:30`, plus `143` rejected), and confirming `Relative` `1200` + `min` remains `1200 minutes (20h)`.

**Acceptance Scenarios**:

1. **Given** the `Relative` tab where the user cleared `Duration` and moved focus back to `Quick` with `15m` highlighted, **When** the user presses `Enter` without toggling to `30m` first, **Then** `15m` is applied immediately and the user proceeds to `Review`.
2. **Given** the `Exact` tab, **When** the user types `1234` or `0930` (4 digits, no colon), **Then** it is interpreted as `12:34` or `09:30` with the `AM`/`PM` selector active and reflected in the live preview.
3. **Given** the `Exact` tab, **When** the user types `1630` or `0015` (4 digits, no colon), **Then** it is interpreted as `16:30` or `00:15` in automatic 24-hour mode with `AM`/`PM` dimmed/inactive.
4. **Given** the `Relative` tab, **When** the user types `1200` with `min` selected, **Then** it continues to be interpreted unambiguously as `1200 minutes` (`20h`) with `min`/`hr` active (colon `:` remains the explicit trigger for `H:MM` in `Relative`).
5. **Given** the `Exact` tab, **When** the user types an ambiguous 3-digit value without a colon (such as `143`) and presses `Enter`, **Then** confirmation is blocked and a short inline English hint asks for 4 digits (e.g. `0143` / `1430`) or `:` (`1:43` / `14:30`), preserving the input for in-place editing.

---

### User Story 3 - Readable Confirmation & Persistent Post-Action Messages (Priority: P1)

When a user confirms a schedule on `Review`, the `Armed` confirmation screen remains visible for a comfortable 2 seconds so the user can read it clearly before the live countdown starts. When a power action such as `Sleep` or `Lock` completes (or a schedule fails, expires, ends, or is cancelled), the status screen stays visible indefinitely until the user explicitly presses a key to continue.

**Why this priority**: Missing the `Armed` feedback or waking from Sleep/Lock to find the completion/failure message already gone breaks user trust and hides important outcomes.

**Independent Test**: Can be fully tested by confirming a schedule on `Review` and verifying the `Armed` screen displays for 2 seconds before transitioning to the countdown, and by completing/cancelling/failing a schedule and verifying the status screen stays visible indefinitely until a key is pressed.

**Acceptance Scenarios**:

1. **Given** the user confirms a schedule on `Review`, **When** the background schedule is armed, **Then** the `Armed` confirmation screen remains visible for 2 seconds before automatically transitioning to the active `Home` countdown dashboard, and transitions immediately if the user presses any key during those 2 seconds.
2. **Given** an active schedule completes (`Sleep`, `Lock`, etc.), fails, expires, ends, or is cancelled, **When** the status panel is shown, **Then** it remains visible indefinitely until the user presses any key to continue (never auto-closing on a timer).

---

### User Story 4 - Mature Minimal Layout, Meaningful Icons & Continuous Edit Progress (Priority: P2)

Every screen feels calm, uncrowded, and intentionally proportioned in a standard terminal window: the outer frame occupies a balanced vertical height rather than looking compressed, unnecessary duplicate text is removed (including the small `Remaining` countdown text under the progress bar when the large countdown digits already show the remaining time), Setup/Edit rows have clean visual breathing room with only the noisy `[power]`/`[safe]` tags removed while keeping helpful guidance labels intact, and each power action displays a genuinely recognizable icon (power symbol for `Shutdown`, cycle arrow for `Restart`, crescent moon for `Sleep`, padlock for `Lock`, with ASCII fallbacks). In addition, when editing only the power action of an active schedule (for example changing `Sleep` to `Lock` when 4 of 10 minutes have elapsed), the countdown progress bar preserves continuous progress from the original schedule start (`40%`) instead of jumping back to `0%`.

**Why this priority**: Visual polish, recognizable icons, and continuous progress semantics complete the professional feel of the `0.2.x` TUI without touching core scheduling behavior.

**Independent Test**: Can be fully tested by rendering all views at 80x24 to verify balanced vertical height, updated action icons, and removal of redundant `Remaining` / clutter elements, and by editing only the action of a partially elapsed schedule and verifying the progress bar continues smoothly from its current percentage.

**Acceptance Scenarios**:

1. **Given** the active `Home` countdown dashboard, **When** rendered at standard 80x24 or larger terminal size, **Then** the large countdown digits are the single remaining-time readout and no redundant `Remaining` text appears next to the action name or below the progress bar.
2. **Given** any main screen (`Home`, `Setup/Edit`, `Review`, `Conflict`, `Confirm Cancel`, status/error), **When** rendered at 80x24 or larger, **Then** the frame expands vertically to a balanced, uncramped height with comfortable vertical spacing between sections.
3. **Given** `Setup/Edit`, `Review`, or active `Home`, **When** power actions are displayed, **Then** `Shutdown`, `Restart`, `Sleep`, and `Lock` use meaningful icons (power symbol, restart arrow, crescent moon, padlock) with ASCII-safe fallbacks, and only the `[power]`/`[safe]` tags are removed while helpful guidance labels (`(M to switch)`, `(min/hr)`/`(H:MM)`/`(24h)`, input hints, action descriptions, footer hints), focus highlighting, and destructive vs. safe distinction are preserved.
4. **Given** the `Setup/Edit` screen (`Relative` or `Exact` tab), **When** comparing active/selected choices (active mode tab, selected `Quick` preset, focused input or selector, and selected power action) against unselected options, **Then** selected items stand out immediately with markedly stronger color/background contrast and slightly larger padded visual presence (wider pills/highlight bars and breathing room).
5. **Given** an active 10-minute schedule where 4 minutes have elapsed (`40%`), **When** the user edits only the power action (leaving time unchanged) and confirms, **Then** the countdown continues with the exact remaining 6 minutes and the progress bar resumes smoothly from `40%` rather than resetting to `0%`.
6. **Given** an active schedule where the user edits the time (or both time and action), **When** confirmed, **Then** the progress bar starts fresh (`0%`) for the newly scheduled duration.

---

### Edge Cases

- What happens if the user edits `Duration` manually (e.g., types `25`), moves focus back to `Quick` without pressing `Left`/`Right`, and presses `Enter`? Their custom `25` duration is preserved and submitted to `Review` (not overwritten with `15m`). By contrast, if `Duration` was cleared (`""`) or the user navigated presets with `Left`/`Right`, pressing `Enter` on `Quick` applies the highlighted preset immediately and proceeds to `Review`.
- What happens when focus is on `Duration` (in `Relative` mode) with `1:30` or `7:13` (so the `min`/`hr` selector is disabled/dimmed) and the user presses `Right`? Pressing `Right` does nothing (does not enter the dimmed selector); pressing `Tab` or `Space` moves cleanly to `Power Action`.
- What happens when the user types 4 digits in `Relative` mode (such as `1200` or `1440`)? Because 4-digit `HHMM` shorthand applies only to `Exact`, `Relative` continues to treat plain digits (`1`–`1440` with `min`, `1`–`24` with `hr`) unambiguously as numeric amounts paired with the active `min`/`hr` selector (`1200` + `min` = `20h`).
- What happens when the user types 4 digits in `Exact` mode such as `2500`, `1275`, or `0000`? `2500` (hour `25 > 23`) and `1275` (minute `75 > 59`) are rejected with an inline validation hint; `0000` is valid (`00:00` in 24-hour mode).
- What happens when the user enters `0030` vs `030` vs `30` in `Exact` mode? `0030` (4 digits) -> `00:30` (24-hour mode); `030` (3 digits) -> rejected as ambiguous; `30` (2 digits, hour `30 > 23`) -> rejected because hour must be `0`–`23`.
- What happens if a user on `Armed` or post-action status presses `Ctrl+C` instead of a regular key? `Ctrl+C` exits cleanly with return code `0` without disturbing any armed background worker.
- What happens when the terminal is smaller than 80x24? The compact fallback layout from `0.2.0` still activates without broken borders; the expanded vertical height applies only when terminal height is `>= 24`.

## Requirements *(mandatory)*

### Functional Requirements

**Keyboard navigation & international layouts**

- **FR-001**: On the `Setup / Edit` screen, switching focus between main form sections (`Mode Tabs`, `Quick` presets on Relative, `Time/Duration`, and `Power Action`) MUST occur exclusively via `Tab`, `Space`, and `Shift+Tab`. Pressing `Up` or `Down` while focused on `Mode Tabs` or `Quick` presets MUST NOT move focus to another section.
- **FR-002**: The adjacent dynamic selector (`min`/`hr` or `AM`/`PM`) MUST NOT be a stop in the `Tab` / `Space` / `Shift+Tab` cycle from `Time/Duration`; entering the selector MUST happen exclusively via `Right` from `Time/Duration` (when active) and returning to `Time/Duration` via `Left`. If `Tab`, `Space`, or `Shift+Tab` is pressed while inside the selector, focus MUST leave the selector to the next (`Power Action`) or previous (`Quick` / `Mode Tabs`) main section cleanly.
- **FR-003**: All letter keyboard shortcuts (`N`, `Q`, `E`, `C`, `M`, `Y`, `V`) MUST work reliably regardless of the active operating system keyboard language/layout (including non-Latin layouts such as Persian/Farsi), and localized digit keys (`۰`–`۹`) MUST be accepted as numeric input in time fields.

**Quick presets & 4-digit time input**

- **FR-004**: When focus is on `Quick` presets (`Relative` tab) and the user presses `Enter`, if `Duration` is empty (e.g. after clearing it), the currently highlighted Quick preset MUST immediately be applied to the schedule draft and validated/submitted to `Review` (without needing to toggle away and back). If the user has a manually typed non-empty custom `Duration` and returns to `Quick` without toggling presets via `Left`/`Right`, pressing `Enter` MUST preserve that custom duration instead of overwriting it.
- **FR-005**: When focus moves away from `Quick` or the user manually edits/clears `Duration` so it no longer matches a preset, the UI MUST NOT show a misleading active preset selection; when focus returns to `Quick`, the focused preset highlight indicates which preset `Enter` will apply.
- **FR-006**: On the `Exact` tab ONLY, the time field MUST accept 4 consecutive digits without a colon (`HHMM`, e.g., `1234`, `0930`, `1630`, `0015`) as `HH:MM`, applying automatic 12-hour (`01`–`12` activates `AM`/`PM`) vs. 24-hour (`00` and `13`–`23` dims `AM`/`PM`) detection based on the two-digit hour, validating hour `00`–`23` and minute `00`–`59`.
- **FR-007**: On the `Exact` tab, 1–2 digit hour-only input (`4`, `16`, `0`) and colon-separated input (`H:MM` or `HH:MM` with two minute digits) MUST continue to work, while ambiguous 3-digit input without a colon (such as `143`) MUST be rejected at confirmation with a clear English inline hint instructing the user to enter 4 digits or use `:`. On the `Relative` tab, colonless numeric input (e.g., `25`, `120`, `1200`) MUST continue to be parsed unambiguously as a plain number paired with the active `min`/`hr` selector (`1 minute` to `24 hours`), while `:` triggers `H:MM`.

**Confirmation & status persistence**

- **FR-008**: The `Armed` confirmation screen shown after confirming a schedule on `Review` MUST remain visible for **2 seconds** before automatically transitioning to the active `Home` countdown dashboard, AND MUST transition immediately if the user presses any key during those 2 seconds, so the user can comfortably read the armed action without being slowed down when in a hurry.
- **FR-009**: All post-action and finished-schedule status screens (completed `Sleep`/`Lock`, `FAILED`, `EXPIRED_SLEEP`, `CANCELLED`, `SCHEDULE ENDED`) MUST remain visible indefinitely until the user presses any key to continue, with no automatic timeout dismissal.

**Minimal mature layout, icons & edit progress continuity**

- **FR-010**: The shared screen frame MUST use a vertically balanced layout with comfortable vertical spacing and minimum target height filling standard terminals (`>= 24` rows) so screens do not appear vertically cramped, MUST center interior content both horizontally and vertically inside the frame (never left-pinning the body block), and MUST perform flicker-free in-place redraws via a single persistent session-level alternate screen across all screens (overwriting from cursor home without destructive bottom-to-top line-erasure flicker on the lower half of the screen, and avoiding repeated full-screen clears except on terminal resize), while keeping the compact fallback below `80x24`.
- **FR-011**: On the active `Home` countdown dashboard, the redundant small `Remaining HH:MM:SS` readout MUST be removed so the large block countdown digits serve as the sole remaining-time display.
- **FR-012**: On `Setup / Edit` and secondary screens, visual clutter MUST be reduced via cleaner vertical spacing and by removing ONLY the `[power]`/`[safe]` tags, while preserving helpful guidance labels (such as `(M to switch)`, `(min/hr)`/`(H:MM)`/`(24h)`, input hints, action descriptions, and footer hints) as much as possible; `Shutdown`, `Sleep`, and `Lock` icons MUST be upgraded to recognizable, domain-appropriate symbols (power symbol, crescent moon, padlock, alongside the existing `Restart` arrow and ASCII-safe fallbacks) while preserving destructive vs. safe visual distinction and the existing color palette.
- **FR-013**: Active and selected controls on `Setup / Edit` (active `Relative`/`Exact` tab, selected `Quick` preset, focused time/selector box, and selected power action row) MUST have high visual contrast against muted unselected options (using stronger highlight colors within the existing palette family) and slightly larger visual presence (generous horizontal padding, wider highlight bars/pills, and clearer markers) so the user can tell at a glance exactly what is selected.
- **FR-014**: When editing **only the power action** of an active schedule (without modifying the time), the confirmed schedule MUST preserve the original schedule creation timestamp so the countdown progress bar continues smoothly from its current elapsed percentage rather than resetting to `0%`. When the user modifies the time (or both time and action), the progress bar MUST reset to `0%` for the new target.

**Scope protection**

- **FR-015**: Consistent with `0.2.0` `FR-025`, this feature MUST NOT alter the background worker process, state file schema, Windows power actions, grace-period behavior, diagnostic logging, or dry-run behavior; release version MUST be bumped to `0.2.1`.

### Key Entities

- **Continuous Progress Baseline**: The persisted schedule creation timestamp preserved across action-only edits so elapsed percentage stays continuous while the countdown continues toward the unchanged target time.
- **Exact Four-Digit `HHMM` Shorthand**: A colonless 4-digit time interpretation rule for `Exact` clock times (12h/24h auto-detected) alongside 1–2 digit hour-only (`H`/`HH`) and colon (`H:MM`/`HH:MM`) formats, explicitly rejecting ambiguous 3-digit colonless inputs in `Exact` while keeping `Relative` plain numeric minutes unambiguous.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of main section changes on `Setup / Edit` happen exclusively via `Tab`, `Space`, and `Shift+Tab`; 0 `Up`/`Down` presses on `Quick` or `Mode Tabs` move focus across sections, and `Tab`/`Space` from `Time/Duration` never stops on the adjacent selector.
- **SC-002**: 100% of letter shortcuts (`N`, `Q`, `E`, `C`, `M`, `Y`, `V`) and numeric inputs work identically under both English and Persian/Farsi OS keyboard layouts.
- **SC-003**: Clearing `Duration`, returning to `Quick`, and pressing `Enter` on `15m` succeeds on the first press (`0` false validation errors).
- **SC-004**: 100% of valid 4-digit colonless `Exact` inputs (`1234`, `0930`, `1630`, `0015`) resolve accurately without typing `:`, 100% of 3-digit colonless `Exact` inputs (`143`) are blocked with a clear hint, and `Relative` `1200` + `min` continues to resolve unambiguously to `20h`.
- **SC-005**: The `Armed` confirmation screen remains visible for 2 seconds before entering the countdown (and dismisses immediately on any keypress), and all post-action (`Sleep`/`Lock`/finished/cancelled) status screens remain visible indefinitely until a keypress occurs.
- **SC-006**: Active `Home` dashboard contains `0` duplicate `Remaining` time readouts, displays meaningful icons for all four power actions, `Setup / Edit` removes only `[power]`/`[safe]` tags while preserving helpful guidance labels and shows unmistakably high-contrast, padded selected controls against muted unselected options, and rendered frames at `80x24` exhibit balanced vertical spacing, horizontally and vertically centered interior content, and flicker-free live redraws (including the lower half of the frame) without cramped vertical packing or broken borders.
- **SC-007**: Editing only the power action on a 40%-elapsed schedule results in `~40%` progress continuity immediately after confirmation (`0%` regression to zero), while changing time resets progress to `0%`.

## Assumptions

- Preserving continuous progress on action-only edits (`FR-014`) uses the existing schedule start timestamp field without changing the persisted state file schema (`FR-015`).
- Action icons use widely supported terminal symbols with automatic ASCII-safe fallbacks so layout alignment never breaks across Windows Terminal, PowerShell, and legacy CMD.
- Visual decluttering (`FR-012`) retains distinct icons/colors for destructive (`Shutdown`, `Restart`) vs. non-destructive (`Sleep`, `Lock`) actions without relying on color alone.
- All automated tests and dry-run verification remain `100%` passing with `0` skips under `SMART_POWER_DRY_RUN=1`.
