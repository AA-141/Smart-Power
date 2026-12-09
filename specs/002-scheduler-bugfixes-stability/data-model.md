# Data Model: Core Scheduler Bugfixes & Reliability Hardening

**Feature**: `002-scheduler-bugfixes-stability` | **Date**: 2026-12-09

## 1. Persisted Entity: `ActiveSchedule` (existing, schema v1 preserved)

Stored atomically at `%LOCALAPPDATA%\SmartPower\state.json` (fallback: `~/.smartpower/state.json`). Schema version `1` remains backward-compatible with existing files.

| Field | Type | Constraints / Rules |
|---|---|---|
| `version` | `int` | Fixed `1` for backward compatibility |
| `schedule_id` | `str` | Unique per armed schedule (`sp-<8 hex chars>`) |
| `action` | `PowerActionType` | `shutdown`, `restart`, `sleep`, `lock` |
| `mode` | `ScheduleMode` | `relative`, `exact` |
| `target_time_iso` | `str` | Local ISO-8601 timestamp (`YYYY-MM-DDTHH:MM:SS`); for relative mode, computed **only at final confirmation** |
| `created_at_iso` | `str` | Local ISO-8601 timestamp at final confirmation |
| `status` | `ScheduleStatus` | `armed`, `grace_period`, `completed`, `cancelled`, `expired_sleep`, `failed` |
| `grace_period_granted` | `bool` | `False` initially; `True` once 2-minute grace period is granted for destructive actions |
| `original_target_iso` | `Optional[str]` | Stores initial `target_time_iso` before grace-period extension |
| `worker_pid` | `Optional[int]` | OS PID of the invisible background worker process |
| `error_message` | `Optional[str]` | Cause-specific English diagnostic message (used for grace period, failure, expiration, or worker crash) |

### State Transitions (`ActiveSchedule.status`)

```mermaid
stateDiagram-v2
    [*] --> ARMED : Confirmed & hidden worker spawned
    ARMED --> COMPLETED : Action succeeds on first attempt
    ARMED --> GRACE_PERIOD : Destructive action fails (blocked OR non-blocking) -> +120s with cause-specific message
    ARMED --> FAILED : Non-destructive action fails OR unexpected worker exception
    ARMED --> EXPIRED_SLEEP : System woke >15s past target_time
    ARMED --> CANCELLED : User cancels or edits (replaces) schedule
    GRACE_PERIOD --> COMPLETED : Forced retry succeeds after 120s
    GRACE_PERIOD --> FAILED : Forced retry still fails OR unexpected worker exception
    GRACE_PERIOD --> CANCELLED : User cancels or edits during grace period
    COMPLETED --> [*]
    FAILED --> [*]
    EXPIRED_SLEEP --> [*]
    CANCELLED --> [*]
```

## 2. In-Memory UI Entity: `PendingScheduleDraft` (new)

Lives only inside the TUI controller (`src/smart_power/tui/app.py`) while the user navigates the create or edit flow. Never persisted until final confirmation.

| Field | Type | Rules |
|---|---|---|
| `mode` | `ScheduleMode` | `RELATIVE` or `EXACT` |
| `duration_seconds` | `Optional[float]` | Set when `mode == RELATIVE`; preserved unanchored through Action Selection and Review until Confirm |
| `exact_target` | `Optional[datetime]` | Set when `mode == EXACT`; validated at Confirm so past times roll over to tomorrow with re-confirmation |
| `action` | `Optional[PowerActionHandler]` | Selected power action (or preserved existing action during Edit -> Change time) |
| `editing_schedule_id` | `Optional[str]` | `None` when creating a new schedule; holds active `schedule_id` when editing |
| `edit_kind` | `Optional[str]` | `None`, `"time"`, or `"action"` — controls Back-step targets during edit |
| `rollover_notice` | `str` | Non-empty on Review when an exact clock time rolled over to tomorrow while waiting on Review |

## 3. Navigation State Enum: `Screen` (new, in-memory)

| State | Purpose |
|---|---|
| `MAIN_MENU` | Select Relative, Exact, or Exit (`Q`/`Esc` exits) |
| `EDIT_MENU` | Intermediate edit choice: `Change time`, `Change power action`, or `Back` (`Esc` -> `ACTIVE`) |
| `EDIT_MODE_SELECT` | Choose `Relative duration` or `Exact clock time` when editing time (`Esc` -> `EDIT_MENU`) |
| `TIME_INPUT` | In-place editable duration/clock input with inline validation errors |
| `ACTION_SELECT` | Select one of the registered power actions |
| `REVIEW` | Confirm summary; handles relative-time anchoring, exact-time expiry rollover, and conflict detection |
| `CONFLICT` | Shown when a live schedule already exists during new-schedule confirmation (`Edit` / `Cancel` / `View`) |
| `ACTIVE` | Smooth 1-second countdown (`E` Edit, `C`/`Esc` Cancel, `Q` Hide/Exit UI) |
| `CONFIRM_CANCEL` | Confirm cancellation (`Y`/`Enter` cancels -> `MAIN_MENU`; `N`/`Esc` -> `ACTIVE`) |
| `EXIT` | Cleanly terminates the TUI loop |

## 4. Diagnostic Log Artifact

- **Path**: `%LOCALAPPDATA%\SmartPower\smart_power.log` (fallback: `~/.smartpower/smart_power.log`).
- **Format**: `YYYY-MM-DD HH:MM:SS [LEVEL] [component] message` (+ traceback lines inside file only, never printed to TUI/stdout).
- **Rotation**: 512 KB per file, up to 2 rotated backups (`smart_power.log.1`, `smart_power.log.2`).
