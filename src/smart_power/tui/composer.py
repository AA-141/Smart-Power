"""Pure Setup/Edit composer state, dynamic time parsing, and key handling."""
from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import List, Optional, Sequence, Tuple

from ..actions.base import PowerActionHandler
from ..core import timing
from ..core.models import ActiveSchedule, ScheduleMode


class ComposerFocus(str, Enum):
    TAB_BAR = "tab_bar"
    QUICK_PRESETS = "quick_presets"
    TIME_INPUT = "time_input"
    SELECTOR = "selector"
    ACTION_LIST = "action_list"


@dataclass(frozen=True)
class QuickPreset:
    label: str
    seconds: int
    text: str
    unit: str


QUICK_PRESETS: Tuple[QuickPreset, ...] = (
    QuickPreset("15m", 900, "15", "min"),
    QuickPreset("30m", 1800, "30", "min"),
    QuickPreset("1h", 3600, "1", "hr"),
    QuickPreset("1h 30m", 5400, "1:30", "min"),
    QuickPreset("2h", 7200, "2", "hr"),
)


@dataclass
class ComposerDraft:
    mode: ScheduleMode = ScheduleMode.RELATIVE
    time_text: str = "15"
    unit: str = "min"
    period: str = "AM"
    period_touched: bool = False
    preset_index: int = 0
    action_index: int = 0
    focus: ComposerFocus = ComposerFocus.QUICK_PRESETS
    editing_schedule_id: Optional[str] = None
    original_target: Optional[datetime] = None
    time_modified: bool = False
    rollover_notice: str = ""
    error: str = ""


@dataclass(frozen=True)
class ComposerPreview:
    valid: bool
    selector_active: bool
    effective_period: str
    duration_seconds: Optional[float]
    exact_target: Optional[datetime]
    rolled_over: bool
    preview_text: str
    error_text: str


def _invalid(selector_active: bool, message: str, effective_period: str = "") -> ComposerPreview:
    return ComposerPreview(
        valid=False,
        selector_active=selector_active,
        effective_period=effective_period,
        duration_seconds=None,
        exact_target=None,
        rolled_over=False,
        preview_text="",
        error_text=message,
    )


def is_selector_active(draft: ComposerDraft) -> bool:
    raw = draft.time_text.strip()
    if draft.mode == ScheduleMode.RELATIVE:
        return ":" not in raw
    if not raw:
        return True
    if ":" in raw:
        hour_part = raw.split(":", 1)[0]
        if not hour_part.isdigit():
            return True
        return 1 <= int(hour_part) <= 12
    if not raw.isdigit():
        return True
    if len(raw) in (1, 2):
        return 1 <= int(raw) <= 12
    if len(raw) == 4:
        return 1 <= int(raw[:2]) <= 12
    return False


def _compact_duration(total_seconds: int) -> str:
    hours, rem = divmod(total_seconds, 3600)
    minutes = rem // 60
    if hours and minutes:
        return f"{hours}h {minutes}m"
    if hours:
        return f"{hours}h"
    return f"{minutes}m"


def _candidate_12h(hour12: int, minute: int, period: str, now: datetime) -> datetime:
    if period == "AM":
        h24 = 0 if hour12 == 12 else hour12
    else:
        h24 = 12 if hour12 == 12 else hour12 + 12
    candidate = now.replace(hour=h24, minute=minute, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate


def parse_composer_time(draft: ComposerDraft, now: Optional[datetime] = None) -> ComposerPreview:
    now = now or datetime.now()
    selector_active = is_selector_active(draft)

    if draft.editing_schedule_id is not None and not draft.time_modified and draft.original_target is not None:
        target = draft.original_target
        rolled_over = target.date() > now.date()
        day_label = "Tomorrow" if rolled_over else "Today"
        effective_period = draft.period if (draft.mode == ScheduleMode.EXACT and selector_active) else ""
        return ComposerPreview(
            valid=True,
            selector_active=selector_active,
            effective_period=effective_period,
            duration_seconds=None,
            exact_target=target,
            rolled_over=rolled_over,
            preview_text=f"Keeping schedule ({day_label} at {timing.format_clock_time(target)})",
            error_text="",
        )

    raw = draft.time_text.strip()
    if draft.mode == ScheduleMode.RELATIVE:
        if not raw:
            return _invalid(selector_active, "Enter a duration (1m to 24h).")
        if ":" in raw:
            h_str, m_str = raw.split(":", 1)
            if not h_str.isdigit():
                return _invalid(False, "Enter duration as H:MM (e.g. 1:30).")
            if len(m_str) != 2 or not m_str.isdigit():
                return _invalid(False, "Enter two minute digits after ':' (00-59).")
            hours, minutes = int(h_str), int(m_str)
            if minutes >= 60:
                return _invalid(False, "Minutes must be between 00 and 59.")
            total_seconds = hours * 3600 + minutes * 60
        else:
            if not raw.isdigit():
                return _invalid(True, "Enter a duration (1m to 24h).")
            value = int(raw)
            total_seconds = value * 3600 if draft.unit == "hr" else value * 60

        if total_seconds < timing.MIN_DURATION_SECONDS:
            return _invalid(selector_active, "Duration must be at least 1 minute.")
        if total_seconds > timing.MAX_DURATION_SECONDS:
            return _invalid(selector_active, "Duration must not exceed 24 hours.")

        target = timing.target_from_duration(float(total_seconds), now)
        rolled_over = target.date() > now.date()
        day_label = "Tomorrow" if rolled_over else "Today"
        compact = _compact_duration(total_seconds)
        return ComposerPreview(
            valid=True,
            selector_active=selector_active,
            effective_period="",
            duration_seconds=float(total_seconds),
            exact_target=target,
            rolled_over=rolled_over,
            preview_text=f"= {compact} ({day_label} at {timing.format_clock_time(target)})",
            error_text="",
        )

    # EXACT mode
    if not raw:
        return _invalid(selector_active, "Enter a valid time (e.g. 4, 1630, or 16:30).", draft.period)
    if ":" in raw:
        h_str, m_str = raw.split(":", 1)
        if not h_str.isdigit() or len(m_str) != 2 or not m_str.isdigit():
            return _invalid(selector_active, "Enter a valid time with two minute digits (e.g. 9:30 or 16:30).")
        hour, minute = int(h_str), int(m_str)
    else:
        if not raw.isdigit():
            return _invalid(selector_active, "Enter a valid time (e.g. 4, 1630, or 16:30).")
        if len(raw) in (1, 2):
            hour, minute = int(raw), 0
        elif len(raw) == 3:
            return _invalid(False, "Use 4 digits (e.g. 0143 or 1430) or ':' (e.g. 1:43).")
        elif len(raw) == 4:
            hour, minute = int(raw[:2]), int(raw[2:])
        else:
            return _invalid(False, "Enter a valid time (e.g. 4, 1630, or 16:30).")

    if hour > 23:
        return _invalid(False, "Hour must be between 0 and 23.")
    if minute > 59:
        return _invalid(selector_active, "Minutes must be between 00 and 59.")

    if 1 <= hour <= 12:
        if draft.period_touched:
            effective_period = draft.period
            target = _candidate_12h(hour, minute, effective_period, now)
        else:
            am_target = _candidate_12h(hour, minute, "AM", now)
            pm_target = _candidate_12h(hour, minute, "PM", now)
            if (am_target - now) <= (pm_target - now):
                effective_period, target = "AM", am_target
            else:
                effective_period, target = "PM", pm_target
        rolled_over = target.date() > now.date()
        day_label = "Tomorrow" if rolled_over else "Today"
        return ComposerPreview(
            valid=True,
            selector_active=True,
            effective_period=effective_period,
            duration_seconds=None,
            exact_target=target,
            rolled_over=rolled_over,
            preview_text=f"{day_label} at {timing.format_clock_time(target)}",
            error_text="",
        )

    # 24-hour auto mode (hour == 0 or 13..23)
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    rolled_over = False
    if target <= now:
        target += timedelta(days=1)
        rolled_over = True
    day_label = "Tomorrow" if rolled_over else "Today"
    return ComposerPreview(
        valid=True,
        selector_active=False,
        effective_period="",
        duration_seconds=None,
        exact_target=target,
        rolled_over=rolled_over,
        preview_text=f"{day_label} at {hour:02d}:{minute:02d}",
        error_text="",
    )


def draft_from_schedule(
    schedule: ActiveSchedule,
    actions: Sequence[PowerActionHandler],
    now: Optional[datetime] = None,
) -> ComposerDraft:
    now = now or datetime.now()
    action_id = schedule.action.value if hasattr(schedule.action, "value") else str(schedule.action)
    action_index = 0
    for idx, action in enumerate(actions):
        if action.action_id == action_id:
            action_index = idx
            break

    target = schedule.target_datetime
    unit = "min"
    period = "AM"
    period_touched = False

    if schedule.mode == ScheduleMode.RELATIVE:
        rem_minutes = max(1, min(24 * 60, math.ceil(max(0.0, schedule.remaining_seconds(now)) / 60.0)))
        if rem_minutes >= 60 and rem_minutes % 60 == 0:
            time_text = str(rem_minutes // 60)
            unit = "hr"
        elif rem_minutes > 60:
            time_text = f"{rem_minutes // 60}:{rem_minutes % 60:02d}"
        else:
            time_text = str(rem_minutes)
    else:
        if 1 <= target.hour <= 12:
            time_text = f"{target.hour}:{target.minute:02d}"
            period = "PM" if target.hour == 12 else "AM"
            period_touched = True
        else:
            time_text = f"{target.hour:02d}:{target.minute:02d}"

    return ComposerDraft(
        mode=schedule.mode,
        time_text=time_text,
        unit=unit,
        period=period,
        period_touched=period_touched,
        preset_index=0,
        action_index=action_index,
        focus=ComposerFocus.TIME_INPUT,
        editing_schedule_id=schedule.schedule_id,
        original_target=target,
        time_modified=False,
        rollover_notice="",
        error="",
    )


def _focus_cycle(draft: ComposerDraft) -> List[ComposerFocus]:
    cycle = [ComposerFocus.TAB_BAR]
    if draft.mode == ScheduleMode.RELATIVE:
        cycle.append(ComposerFocus.QUICK_PRESETS)
    cycle.append(ComposerFocus.TIME_INPUT)
    cycle.append(ComposerFocus.ACTION_LIST)
    return cycle


def _switch_tab(draft: ComposerDraft, keep_focus: bool = False) -> None:
    draft.error = ""
    draft.rollover_notice = ""
    if draft.editing_schedule_id is not None:
        draft.time_modified = True
    if draft.mode == ScheduleMode.RELATIVE:
        draft.mode = ScheduleMode.EXACT
        draft.time_text = ""
        draft.period_touched = False
        if not keep_focus:
            draft.focus = ComposerFocus.TIME_INPUT
    else:
        draft.mode = ScheduleMode.RELATIVE
        preset = QUICK_PRESETS[draft.preset_index]
        draft.time_text = preset.text
        draft.unit = preset.unit
        if not keep_focus:
            draft.focus = ComposerFocus.QUICK_PRESETS


def _step_time_value(draft: ComposerDraft, delta: int, now: datetime) -> None:
    raw = draft.time_text.strip()
    draft.error = ""
    draft.time_modified = True

    if not raw:
        if draft.mode == ScheduleMode.RELATIVE:
            draft.time_text = "1"
            draft.unit = "min"
            return
        next_hour = (now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)).hour
        if 1 <= next_hour <= 12:
            draft.time_text = f"{next_hour}:00"
            draft.period = "PM" if next_hour == 12 else "AM"
            draft.period_touched = True
        else:
            draft.time_text = f"{next_hour:02d}:00"
        return

    if draft.mode == ScheduleMode.RELATIVE:
        if ":" in raw:
            h_str, m_str = raw.split(":", 1)
            h = int(h_str) if h_str.isdigit() else 0
            m = int(m_str) if m_str.isdigit() else 0
            total = max(1, min(24 * 60, h * 60 + m + delta))
            nh, nm = divmod(total, 60)
            draft.time_text = f"{nh}:{nm:02d}"
        else:
            val = int(raw) if raw.isdigit() else 0
            limit = 24 if draft.unit == "hr" else 24 * 60
            draft.time_text = str(max(1, min(limit, val + delta)))
        return

    # EXACT stepping
    if ":" in raw or (len(raw) == 4 and raw.isdigit()):
        if ":" in raw:
            h_str, m_str = raw.split(":", 1)
            h = int(h_str) if h_str.isdigit() else 0
            m = int(m_str) if m_str.isdigit() else 0
        else:
            h, m = int(raw[:2]), int(raw[2:])
        if 1 <= h <= 12:
            prev_period = parse_composer_time(draft, now).effective_period or draft.period
            prev_h = h
            m += delta
            if m >= 60:
                m = 0
                h = (h % 12) + 1
                if prev_h == 11 and h == 12:
                    draft.period = "PM" if prev_period == "AM" else "AM"
                    draft.period_touched = True
            elif m < 0:
                m = 59
                h = 12 if h == 1 else h - 1
                if prev_h == 12 and h == 11:
                    draft.period = "PM" if prev_period == "AM" else "AM"
                    draft.period_touched = True
            draft.time_text = f"{h}:{m:02d}"
        else:
            total = (h * 60 + m + delta) % (24 * 60)
            nh, nm = divmod(total, 60)
            draft.time_text = f"{nh:02d}:{nm:02d}"
    else:
        h = int(raw) if raw.isdigit() else 0
        draft.time_text = str((h + delta) % 24)


def _ascii_digit(key: str) -> Optional[str]:
    if len(key) != 1:
        return None
    dec = unicodedata.decimal(key, None)
    return str(dec) if dec is not None else None


def handle_composer_key(
    draft: ComposerDraft,
    key: str,
    actions_count: int,
    now: Optional[datetime] = None,
) -> Optional[str]:
    if not key:
        return None
    now = now or datetime.now()

    if key == "ESC":
        return "CANCEL"

    if key == "ENTER":
        if (
            draft.focus == ComposerFocus.QUICK_PRESETS
            and draft.mode == ScheduleMode.RELATIVE
            and not draft.time_text.strip()
        ):
            preset = QUICK_PRESETS[draft.preset_index]
            draft.time_text = preset.text
            draft.unit = preset.unit
            draft.time_modified = True
            draft.error = ""
        preview = parse_composer_time(draft, now)
        if not preview.valid:
            draft.error = preview.error_text
            return None
        draft.error = ""
        return "SUBMIT"

    if key in ("m", "M"):
        _switch_tab(draft, keep_focus=False)
        return None

    if key in ("TAB", "SPACE", "SHIFT_TAB"):
        cycle = _focus_cycle(draft)
        step = -1 if key == "SHIFT_TAB" else 1
        logical_focus = ComposerFocus.TIME_INPUT if draft.focus == ComposerFocus.SELECTOR else draft.focus
        if logical_focus in cycle:
            draft.focus = cycle[(cycle.index(logical_focus) + step) % len(cycle)]
        else:
            draft.focus = ComposerFocus.TIME_INPUT
        return None

    if draft.focus == ComposerFocus.TAB_BAR:
        if key in ("LEFT", "RIGHT"):
            _switch_tab(draft, keep_focus=True)
        return None

    if draft.focus == ComposerFocus.QUICK_PRESETS:
        if key in ("LEFT", "RIGHT"):
            delta = 1 if key == "RIGHT" else -1
            draft.preset_index = (draft.preset_index + delta) % len(QUICK_PRESETS)
            preset = QUICK_PRESETS[draft.preset_index]
            draft.time_text = preset.text
            draft.unit = preset.unit
            draft.time_modified = True
            draft.error = ""
        elif _ascii_digit(key) is not None:
            draft.focus = ComposerFocus.TIME_INPUT
            draft.time_text = _ascii_digit(key) or ""
            draft.time_modified = True
            draft.error = ""
        return None

    if draft.focus == ComposerFocus.TIME_INPUT:
        digit = _ascii_digit(key)
        if digit is not None:
            max_len = 5 if ":" in draft.time_text else 4
            if len(draft.time_text) < max_len:
                draft.time_text += digit
                draft.time_modified = True
                draft.error = ""
        elif key == ":":
            if ":" not in draft.time_text and 1 <= len(draft.time_text) <= 2 and draft.time_text.isdigit():
                draft.time_text += ":"
                draft.time_modified = True
                draft.error = ""
        elif key in ("BACKSPACE", "\x08", "\x7f"):
            draft.time_text = draft.time_text[:-1]
            draft.time_modified = True
            draft.error = ""
        elif key == "RIGHT":
            if is_selector_active(draft):
                draft.focus = ComposerFocus.SELECTOR
        elif key in ("UP", "DOWN"):
            _step_time_value(draft, 1 if key == "UP" else -1, now)
        return None

    if draft.focus == ComposerFocus.SELECTOR:
        if key in ("UP", "DOWN"):
            draft.error = ""
            draft.time_modified = True
            if draft.mode == ScheduleMode.RELATIVE:
                draft.unit = "hr" if draft.unit == "min" else "min"
            else:
                preview = parse_composer_time(draft, now)
                current = preview.effective_period or draft.period
                draft.period = "PM" if current == "AM" else "AM"
                draft.period_touched = True
        elif key == "LEFT":
            draft.focus = ComposerFocus.TIME_INPUT
        return None

    if draft.focus == ComposerFocus.ACTION_LIST:
        count = max(1, actions_count)
        if key == "UP":
            draft.action_index = (draft.action_index - 1) % count
        elif key == "DOWN":
            draft.action_index = (draft.action_index + 1) % count
        return None

    return None
