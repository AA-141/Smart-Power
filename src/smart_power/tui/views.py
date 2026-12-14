"""Pure v0.2.1 TUI screen views built on shared screen_frame and theme primitives."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Optional, Sequence, Tuple, Union

from rich.align import Align
from rich.cells import cell_len
from rich.console import Group, RenderableType
from rich.table import Table
from rich.text import Text

from ..actions.base import PowerActionHandler
from ..core import logging_utils, timing
from ..core.models import ActiveSchedule, ScheduleMode
from . import components, theme
from .composer import QUICK_PRESETS, ComposerDraft, ComposerFocus, ComposerPreview

Size = Optional[Tuple[int, int]]


def _is_compact(console_size: Size) -> bool:
    return components.ScreenSize(*(console_size or (components.MIN_WIDTH, components.MIN_HEIGHT))).is_compact


def _action_info(schedule: ActiveSchedule, actions: Sequence[PowerActionHandler]) -> Tuple[str, str, bool]:
    action_id = schedule.action.value if hasattr(schedule.action, "value") else str(schedule.action)
    for action in actions:
        if action.action_id == action_id:
            return action.action_id, action.display_name, action.is_destructive
    return action_id, action_id, action_id in ("shutdown", "restart")


def _action_glyph(action_id: str, unicode_ok: bool) -> str:
    g = theme.glyphs(unicode_ok)
    return g.get(f"action_{action_id}", g["dot"])


def _padded_action_icon(action_id: str, unicode_ok: bool) -> str:
    glyph = _action_glyph(action_id, unicode_ok)
    if not unicode_ok:
        return glyph
    # Pad 1-cell Unicode icons so they share a 2-cell column with 2-cell lock emoji.
    return glyph + (" " * max(0, 2 - cell_len(glyph)))


def home_idle_view(
    selected: int = 0,
    now: Optional[datetime] = None,
    console_size: Size = None,
    unicode_ok: bool = True,
) -> RenderableType:
    g = theme.glyphs(unicode_ok)
    bg = f"on {theme.BACKGROUND}"
    compact = _is_compact(console_size)

    badge = Text(justify="center")
    badge.append(f"{g['dot']} ", style=f"bold {theme.DIM_TEXT} {bg}")
    badge.append("IDLE", style=f"bold {theme.ACCENT_BLUE} {bg}")
    badge.append("  No active power schedule", style=f"{theme.DIM_TEXT} {bg}")

    options = [
        ("N", "New Schedule", "Set a relative timer or exact clock time"),
        ("Q", "Exit", "Close Smart Power"),
    ]
    menu = Table.grid(padding=(0, 1))
    menu.add_column()
    for idx, (hotkey, label, desc) in enumerate(options):
        is_sel = idx == selected
        row = Text(no_wrap=True, overflow="ellipsis")
        row_bg = f"on {theme.FOCUS_BG}" if is_sel else bg
        marker = f"{g['pointer']} " if is_sel else "  "
        row.append(marker, style=f"bold {theme.ACCENT_BLUE} {row_bg}")
        row.append(f"[{hotkey}] ", style=f"bold {theme.TITLE_PURPLE if is_sel else theme.ACCENT_BLUE} {row_bg}")
        row.append(f"{label:<14}", style=f"bold {theme.PRIMARY_TEXT} {row_bg}" if is_sel else f"{theme.PRIMARY_TEXT} {row_bg}")
        if not compact:
            row.append(f" {desc}", style=f"{theme.PRIMARY_TEXT if is_sel else theme.DIM_TEXT} {row_bg}")
        menu.add_row(row)

    rows: List[RenderableType] = [Align.center(badge)]
    if not compact:
        rows.append(Text("", style=bg))
    rows.append(Align.center(menu))
    if not compact:
        rows.append(Text("", style=bg))

    return components.screen_frame(
        Group(*rows),
        title="HOME",
        hints="N New Schedule  Up/Down Select  Enter Confirm  Q/Esc Exit",
        now=now,
        console_size=console_size,
        border_style=theme.BORDER_BLUE,
        unicode_ok=unicode_ok,
    )


def home_active_view(
    schedule: ActiveSchedule,
    actions: Sequence[PowerActionHandler],
    now: Optional[datetime] = None,
    frame: int = 0,
    console_size: Size = None,
    unicode_ok: bool = True,
) -> RenderableType:
    now = now or datetime.now()
    bg = f"on {theme.BACKGROUND}"
    compact = _is_compact(console_size)
    action_id, label, is_destructive = _action_info(schedule, actions)
    remaining = schedule.remaining_seconds(now)
    state = components.countdown_visual_state(schedule, remaining)
    countdown_text = timing.format_countdown(remaining)

    total = max(1.0, (schedule.target_datetime - schedule.created_datetime).total_seconds())
    elapsed = max(0.0, (now - schedule.created_datetime).total_seconds())
    ratio = min(1.0, elapsed / total)

    if state == components.CountdownVisualState.GRACE_PERIOD:
        title = "GRACE PERIOD"
        border = theme.WARNING_ORANGE
        badge_text = "GRACE PERIOD - SAVE YOUR WORK"
        badge_color = theme.WARNING_ORANGE
        digit_style = f"bold {theme.WARNING_ORANGE} {bg}"
    elif state == components.CountdownVisualState.FINAL_MINUTE:
        title = "ACTIVE SCHEDULE"
        border = theme.WARNING_ORANGE
        badge_text = "FINAL MINUTE"
        badge_color = theme.WARNING_ORANGE
        digit_style = f"bold {theme.WARNING_ORANGE} {bg}"
    else:
        title = "ACTIVE SCHEDULE"
        border = theme.BORDER_BLUE
        badge_text = "ARMED"
        badge_color = theme.ACCENT_BLUE
        digit_style = theme.COUNTDOWN_BIG

    status_line = Text(justify="center", no_wrap=True, overflow="ellipsis")
    status_line.append_text(components.pulse_indicator(frame, state=state, unicode_ok=unicode_ok))
    status_line.append(f" {badge_text}", style=f"bold {badge_color} {bg}")

    icon = _action_glyph(action_id, unicode_ok)
    icon_color = theme.WARNING_ORANGE if (is_destructive and state != components.CountdownVisualState.NORMAL) else theme.ACCENT_BLUE
    action_line = Text(justify="center", no_wrap=True, overflow="ellipsis")
    action_line.append(f"{icon} ", style=f"bold {icon_color} {bg}")
    action_line.append(label, style=f"bold {theme.PRIMARY_TEXT} {bg}")

    target_line = Text(
        f"Runs at {timing.format_target(schedule.target_datetime)}",
        style=f"{theme.DIM_TEXT} {bg}",
        justify="center",
        no_wrap=True,
        overflow="ellipsis",
    )

    bar_width = 18 if compact else 36
    bar = components.progress_bar(ratio, width=bar_width, frame=frame, state=state, unicode_ok=unicode_ok)

    rows: List[RenderableType] = [Align.center(status_line)]
    if compact:
        rows.append(Align.center(Text(countdown_text, style=digit_style)))
    else:
        rows.append(Text("", style=bg))
        rows.append(Align.center(components.big_digits(countdown_text, style=digit_style, unicode_ok=unicode_ok)))
        rows.append(Text("", style=bg))
    rows.append(Align.center(bar))
    if not compact:
        rows.append(Text("", style=bg))
    rows.append(Align.center(action_line))
    rows.append(Align.center(target_line))

    if state == components.CountdownVisualState.GRACE_PERIOD:
        grace_msg = schedule.error_message or "Forced execution follows this 2-minute grace period."
        rows.append(
            Align.center(
                Text(grace_msg, style=f"bold {theme.WARNING_ORANGE} {bg}", overflow="ellipsis", no_wrap=compact)
            )
        )

    return components.screen_frame(
        Group(*rows),
        title=title,
        hints="E Edit  C/Esc Cancel  Q Hide",
        now=now,
        console_size=console_size,
        border_style=border,
        unicode_ok=unicode_ok,
    )


def setup_view(
    draft: ComposerDraft,
    preview: ComposerPreview,
    actions: Sequence[PowerActionHandler],
    now: Optional[datetime] = None,
    console_size: Size = None,
    unicode_ok: bool = True,
) -> RenderableType:
    g = theme.glyphs(unicode_ok)
    bg = f"on {theme.BACKGROUND}"
    compact = _is_compact(console_size)
    is_relative = draft.mode == ScheduleMode.RELATIVE

    # Browser-style mode tabs
    tab_row = Text(no_wrap=True, overflow="ellipsis")
    tab_focused = draft.focus == ComposerFocus.TAB_BAR
    tab_marker = f"{g['pointer']} " if tab_focused else "  "
    tab_row.append(tab_marker, style=f"bold {theme.ACCENT_BLUE} {bg}")
    active_tab_style = (
        f"bold {theme.ACTIVE_PILL_FG} on {theme.ACTIVE_PILL_BG}"
        if tab_focused
        else f"bold {theme.PRIMARY_TEXT} on {theme.FOCUS_BG}"
    )
    inactive_tab_style = f"{theme.MUTED_TEXT} {bg}"
    tab_row.append("  Relative  " if is_relative else "[ Relative ]", style=active_tab_style if is_relative else inactive_tab_style)
    tab_row.append("  ", style=bg)
    tab_row.append("  Exact  " if not is_relative else "[ Exact ]", style=active_tab_style if not is_relative else inactive_tab_style)
    if not compact:
        tab_row.append("   (M to switch)", style=f"{theme.MUTED_TEXT} {bg}")

    rows: List[RenderableType] = [tab_row]
    if not compact:
        rows.append(Text("", style=bg))

    # Quick presets row (Relative tab only, rendered above Duration)
    if is_relative:
        quick_row = Text(no_wrap=True, overflow="ellipsis")
        q_focused = draft.focus == ComposerFocus.QUICK_PRESETS
        quick_row.append(f"{g['pointer']} " if q_focused else "  ", style=f"bold {theme.ACCENT_BLUE} {bg}" if q_focused else bg)
        quick_row.append("Quick:    ", style=f"bold {theme.ACCENT_BLUE} {bg}" if q_focused else f"{theme.DIM_TEXT} {bg}")
        raw_time = draft.time_text.strip()
        for idx, preset in enumerate(QUICK_PRESETS):
            matches = bool(raw_time) and raw_time == preset.text and (
                ":" in preset.text or draft.unit == preset.unit
            )
            if q_focused and idx == draft.preset_index:
                p_style = f"bold {theme.ACTIVE_PILL_FG} on {theme.ACTIVE_PILL_BG}"
                pill = f" {preset.label} "
            elif matches:
                p_style = f"bold {theme.PRIMARY_TEXT} on {theme.FOCUS_BG}"
                pill = f" {preset.label} "
            else:
                p_style = f"{theme.MUTED_TEXT} {bg}"
                pill = f"[{preset.label}]"
            quick_row.append(pill, style=p_style)
            if idx < len(QUICK_PRESETS) - 1:
                quick_row.append(" ", style=bg)
        rows.append(quick_row)
        if not compact:
            rows.append(Text("", style=bg))

    # Time input + adjacent dynamic selector with comfortable spacing
    input_row = Text(no_wrap=True, overflow="ellipsis")
    t_focused = draft.focus == ComposerFocus.TIME_INPUT
    s_focused = draft.focus == ComposerFocus.SELECTOR
    has_error = bool(draft.error or (draft.time_text and not preview.valid))
    field_label = "Duration: " if is_relative else "Time:     "
    input_row.append(f"{g['pointer']} " if t_focused else "  ", style=f"bold {theme.ACCENT_BLUE} {bg}")
    input_row.append(
        field_label,
        style=f"bold {theme.WARNING_ORANGE if has_error else theme.ACCENT_BLUE} {bg}" if t_focused else f"{theme.DIM_TEXT} {bg}",
    )

    if draft.time_text:
        val_display = f" {draft.time_text}{'_' if t_focused else ''} "
        if has_error:
            box_style = f"bold {theme.WARNING_ORANGE} on {theme.SURFACE_BG}"
        elif t_focused:
            box_style = f"bold {theme.ACTIVE_PILL_FG} on {theme.ACTIVE_PILL_BG}"
        else:
            box_style = f"bold {theme.PRIMARY_TEXT} on {theme.SURFACE_BG}"
    else:
        placeholder = "e.g. 25 or 1:30" if is_relative else "4 or 16:30"
        val_display = f" {placeholder} "
        box_style = (
            f"{theme.PRIMARY_TEXT} on {theme.FOCUS_BG}"
            if t_focused
            else f"{theme.MUTED_TEXT} on {theme.SURFACE_BG}"
        )
    input_row.append(f"[{val_display:<11}]", style=box_style)
    input_row.append("   ", style=bg)

    if is_relative:
        if preview.selector_active:
            sel_style = (
                f"bold {theme.ACTIVE_PILL_FG} on {theme.ACTIVE_PILL_BG}"
                if s_focused
                else f"bold {theme.PRIMARY_TEXT} on {theme.FOCUS_BG}"
            )
            sel_text = f" {draft.unit} (min/hr) " if not compact else f" {draft.unit} "
            input_row.append(f"[{sel_text}]", style=sel_style)
        else:
            input_row.append("[ min/hr (H:MM) ]", style=f"{theme.MUTED_TEXT} {bg}")
    else:
        if preview.selector_active:
            period_label = preview.effective_period or draft.period
            sel_style = (
                f"bold {theme.ACTIVE_PILL_FG} on {theme.ACTIVE_PILL_BG}"
                if s_focused
                else f"bold {theme.PRIMARY_TEXT} on {theme.FOCUS_BG}"
            )
            input_row.append(f"[ {period_label} ]", style=sel_style)
        else:
            input_row.append("[ AM/PM (24h) ]", style=f"{theme.MUTED_TEXT} {bg}")
    rows.append(input_row)

    # Live preview or inline error
    preview_row = Text(no_wrap=True, overflow="ellipsis")
    preview_row.append("            ", style=bg)
    if draft.error:
        preview_row.append(f"{g['warn']} {draft.error}", style=f"bold {theme.WARNING_ORANGE} {bg}")
    elif preview.valid:
        preview_row.append(preview.preview_text, style=f"{theme.SUCCESS_GREEN} {bg}")
    elif draft.time_text:
        preview_row.append(f"{g['warn']} {preview.error_text}", style=f"bold {theme.WARNING_ORANGE} {bg}")
    else:
        hint = "Type digits or press Up/Down" if is_relative else "Type hour (4, 1630, or 16:30) or press Up/Down"
        preview_row.append(hint, style=f"{theme.DIM_TEXT} {bg}")
    rows.append(preview_row)
    if not compact:
        rows.append(Text("", style=bg))

    # Power Action section
    a_focused = draft.focus == ComposerFocus.ACTION_LIST
    action_header = Text(no_wrap=True)
    action_header.append(f"{g['pointer']} " if a_focused else "  ", style=f"bold {theme.ACCENT_BLUE} {bg}")
    action_header.append("Action:", style=f"bold {theme.ACCENT_BLUE} {bg}" if a_focused else f"{theme.DIM_TEXT} {bg}")
    rows.append(action_header)

    for idx, action in enumerate(actions):
        is_sel = idx == draft.action_index
        row = Text(no_wrap=True, overflow="ellipsis")
        if a_focused and is_sel:
            row_bg = f"on {theme.FOCUS_BG}"
        elif is_sel:
            row_bg = f"on {theme.SURFACE_BG}"
        else:
            row_bg = bg
        marker = f"  {g['pointer']} " if is_sel else "    "
        icon = _padded_action_icon(action.action_id, unicode_ok)
        icon_color = theme.WARNING_ORANGE if action.is_destructive else theme.ACCENT_BLUE
        row.append(marker, style=f"bold {theme.ACCENT_BLUE if is_sel else theme.MUTED_TEXT} {row_bg}")
        row.append(f"{icon} ", style=f"bold {icon_color} {row_bg}")
        name_style = f"bold {theme.PRIMARY_TEXT} {row_bg}" if is_sel else f"{theme.MUTED_TEXT} {row_bg}"
        row.append(f"{action.display_name:<16}", style=name_style)
        if not compact:
            desc_color = theme.PRIMARY_TEXT if (a_focused and is_sel) else (theme.DIM_TEXT if is_sel else theme.MUTED_TEXT)
            row.append(action.description, style=f"{desc_color} {row_bg}")
        rows.append(row)

    title = "EDIT SCHEDULE" if draft.editing_schedule_id else "NEW SCHEDULE"
    hints = "Tab/Space Next  Shift+Tab Prev  M Mode  Enter Review  Esc Back"
    return components.screen_frame(
        Group(*rows),
        title=title,
        hints=hints,
        now=now,
        console_size=console_size,
        border_style=theme.WARNING_ORANGE if draft.error else theme.BORDER_BLUE,
        unicode_ok=unicode_ok,
    )


def review_view(
    action: PowerActionHandler,
    target: datetime,
    seconds: float,
    rollover_notice: str = "",
    is_edit: bool = False,
    now: Optional[datetime] = None,
    console_size: Size = None,
    unicode_ok: bool = True,
) -> RenderableType:
    bg = f"on {theme.BACKGROUND}"
    icon = _action_glyph(action.action_id, unicode_ok)
    icon_color = theme.WARNING_ORANGE if action.is_destructive else theme.ACCENT_BLUE

    details = Table.grid(padding=(0, 1))
    details.add_column(style=f"{theme.DIM_TEXT} {bg}")
    details.add_column()
    action_text = Text()
    action_text.append(f"{icon} ", style=f"bold {icon_color} {bg}")
    action_text.append(action.display_name, style=f"bold {theme.PRIMARY_TEXT} {bg}")
    details.add_row("Action:", action_text)
    details.add_row("Runs at:", Text(timing.format_target(target), style=f"bold {theme.PRIMARY_TEXT} {bg}"))
    details.add_row("In:", Text(timing.format_duration(seconds), style=f"bold {theme.ACCENT_BLUE} {bg}"))
    details.add_row(
        "Safety:",
        Text("Standard attempt first; 2-minute grace before forced retry.", style=f"{theme.DIM_TEXT} {bg}"),
    )
    if rollover_notice:
        details.add_row(
            Text("Notice:", style=f"bold {theme.WARNING_ORANGE} {bg}"),
            Text(rollover_notice, style=f"bold {theme.WARNING_ORANGE} {bg}"),
        )

    return components.screen_frame(
        details,
        title="REVIEW EDIT" if is_edit else "REVIEW SCHEDULE",
        hints="Enter/Y Confirm  N/Esc Back",
        now=now,
        console_size=console_size,
        border_style=theme.WARNING_ORANGE,
        unicode_ok=unicode_ok,
    )


def conflict_view(
    existing: ActiveSchedule,
    actions: Sequence[PowerActionHandler],
    now: Optional[datetime] = None,
    console_size: Size = None,
    unicode_ok: bool = True,
) -> RenderableType:
    bg = f"on {theme.BACKGROUND}"
    _, label, _ = _action_info(existing, actions)
    body = Table.grid(padding=(0, 1))
    body.add_row(
        Text("Notice:", style=f"{theme.DIM_TEXT} {bg}"),
        Text("An active schedule is already running.", style=f"bold {theme.WARNING_ORANGE} {bg}"),
    )
    body.add_row(
        Text("Action:", style=f"{theme.DIM_TEXT} {bg}"),
        Text(label, style=f"bold {theme.PRIMARY_TEXT} {bg}"),
    )
    body.add_row(
        Text("Runs at:", style=f"{theme.DIM_TEXT} {bg}"),
        Text(timing.format_target(existing.target_datetime), style=f"{theme.PRIMARY_TEXT} {bg}"),
    )
    body.add_row(
        Text("Options:", style=f"{theme.DIM_TEXT} {bg}"),
        Text("Press E to edit, C to cancel, or V/Esc to view.", style=f"{theme.DIM_TEXT} {bg}"),
    )
    return components.screen_frame(
        body,
        title="ACTIVE SCHEDULE EXISTS",
        hints="E Edit  C Cancel  V/Esc View",
        now=now,
        console_size=console_size,
        border_style=theme.WARNING_ORANGE,
        unicode_ok=unicode_ok,
    )


def confirm_cancel_view(
    schedule: ActiveSchedule,
    actions: Sequence[PowerActionHandler],
    now: Optional[datetime] = None,
    console_size: Size = None,
    unicode_ok: bool = True,
) -> RenderableType:
    bg = f"on {theme.BACKGROUND}"
    action_id, label, _ = _action_info(schedule, actions)
    body = Group(
        Text(f"Cancel the scheduled {action_id} ({label})?", style=f"bold {theme.PRIMARY_TEXT} {bg}", justify="center"),
        Text(f"Currently set for {timing.format_target(schedule.target_datetime)}", style=f"{theme.DIM_TEXT} {bg}", justify="center"),
    )
    return components.screen_frame(
        body,
        title="CANCEL SCHEDULE",
        hints="Y/Enter Confirm Cancel  N/Esc Keep Schedule",
        now=now,
        console_size=console_size,
        border_style=theme.WARNING_ORANGE,
        unicode_ok=unicode_ok,
    )


def arming_cue_view(
    action: PowerActionHandler,
    target: datetime,
    now: Optional[datetime] = None,
    console_size: Size = None,
    unicode_ok: bool = True,
) -> RenderableType:
    g = theme.glyphs(unicode_ok)
    bg = f"on {theme.BACKGROUND}"
    headline = Text(justify="center")
    headline.append(f"{g['check']} ", style=f"bold {theme.SUCCESS_GREEN} {bg}")
    headline.append(f"Armed: {action.display_name}", style=f"bold {theme.PRIMARY_TEXT} {bg}")
    sub = Text(f"Runs at {timing.format_target(target)}", style=f"{theme.DIM_TEXT} {bg}", justify="center")
    return components.screen_frame(
        Group(Align.center(headline), Align.center(sub)),
        title="SCHEDULE ARMED",
        hints="Starting countdown in 2s... Press any key to continue now.",
        now=now,
        console_size=console_size,
        border_style=theme.SUCCESS_GREEN,
        unicode_ok=unicode_ok,
    )


def status_view(
    title: str,
    lines: List[str],
    style: str = "",
    log_path: Optional[Union[Path, str]] = None,
    border_style: str = theme.BORDER_BLUE,
    now: Optional[datetime] = None,
    console_size: Size = None,
    unicode_ok: bool = True,
) -> RenderableType:
    bg = f"on {theme.BACKGROUND}"
    line_style = f"{style} {bg}".strip() if style else f"{theme.PRIMARY_TEXT} {bg}"
    body_rows: List[RenderableType] = [Text(line, style=line_style, justify="center") for line in lines]
    if log_path is not None:
        body_rows.append(Text(f"Log file: {log_path}", style=f"{theme.DIM_TEXT} {bg}", justify="center", overflow="fold"))
    return components.screen_frame(
        Group(*body_rows),
        title=title,
        hints="Press any key to continue.",
        now=now,
        console_size=console_size,
        border_style=border_style,
        unicode_ok=unicode_ok,
    )


def error_view(
    message: str,
    log_path: Optional[Union[Path, str]] = None,
    now: Optional[datetime] = None,
    console_size: Size = None,
    unicode_ok: bool = True,
) -> RenderableType:
    resolved = log_path if log_path is not None else logging_utils.default_log_path()
    return status_view(
        "ERROR",
        [message],
        style=f"bold {theme.ERROR_RED}",
        log_path=resolved,
        border_style=theme.ERROR_RED,
        now=now,
        console_size=console_size,
        unicode_ok=unicode_ok,
    )
