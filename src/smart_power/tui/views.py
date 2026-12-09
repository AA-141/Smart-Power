"""Pure rendering helpers: menus, dialogs, countdown, and error views."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Optional, Sequence, Union

from rich.align import Align
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ..actions.base import PowerActionHandler
from ..core import logging_utils, timing
from ..core.models import ActiveSchedule
from . import theme


def _menu_table(title: str, options: Sequence[str], selected: int, hint: str) -> Panel:
    table = Table(show_header=False, box=None, padding=(0, 1))
    for index, option in enumerate(options):
        marker = "[>] " if index == selected else "    "
        style = f"bold {theme.PRIMARY_TEXT}" if index == selected else theme.DIM_TEXT
        table.add_row(f"{marker}{option}", style=style)
    footer = Text(hint, style=theme.DIM_TEXT)
    body = Table.grid(padding=(0, 0))
    body.add_row(table)
    body.add_row(footer)
    return Panel(body, title=f"[bold {theme.TITLE_PURPLE}]{title}[/]",
                 border_style=theme.BORDER_BLUE, padding=(1, 2))


def main_menu(selected: int = 0) -> Panel:
    return _menu_table(
        "SMART POWER",
        ["Schedule with relative duration", "Schedule with exact clock time", "Exit"],
        selected,
        "Use Up/Down + Enter. Press Q to quit.",
    )


def edit_menu(selected: int = 0) -> Panel:
    return _menu_table(
        "EDIT SCHEDULE",
        ["Change time", "Change power action", "Back"],
        selected,
        "Use Up/Down + Enter. Press Esc to go back.",
    )


def edit_mode_menu(selected: int = 0) -> Panel:
    return _menu_table(
        "CHANGE TIME",
        ["Relative duration", "Exact clock time"],
        selected,
        "Use Up/Down + Enter. Press Esc to go back.",
    )


def action_menu(actions: Sequence[PowerActionHandler], selected: int = 0) -> Panel:
    labels = [f"{action.display_name} - {action.description}" for action in actions]
    return _menu_table("CHOOSE POWER ACTION", labels, selected, "Use Up/Down + Enter. Press Esc to go back.")


def _action_label(schedule: ActiveSchedule, actions: Sequence[PowerActionHandler]) -> str:
    action_id = schedule.action.value if hasattr(schedule.action, "value") else str(schedule.action)
    for action in actions:
        if action.action_id == action_id:
            return action.display_name
    return action_id


def conflict_panel(existing: ActiveSchedule, actions: Sequence[PowerActionHandler]) -> Panel:
    label = _action_label(existing, actions)
    body = Table.grid(padding=(0, 1))
    body.add_row(Text("Notice:", style=theme.DIM_TEXT),
                 Text("An active schedule is already running.", style=f"bold {theme.WARNING_ORANGE}"))
    body.add_row(Text("Action:", style=theme.DIM_TEXT), Text(label, style=f"bold {theme.PRIMARY_TEXT}"))
    body.add_row(Text("Runs at:", style=theme.DIM_TEXT),
                 Text(timing.format_target(existing.target_datetime), style=theme.PRIMARY_TEXT))
    body.add_row(Text("Options:", style=theme.DIM_TEXT),
                 Text("Press E to edit, C to cancel, or V/Esc to view.", style=theme.DIM_TEXT))
    return Panel(body, title=f"[bold {theme.WARNING_ORANGE}]ACTIVE SCHEDULE EXISTS[/]",
                 border_style=theme.WARNING_ORANGE, padding=(1, 2))


def text_input(title: str, prompt: str, current: str, error: str = "", example: str = "") -> Panel:
    body = Table.grid(padding=(0, 0))
    body.add_row(Text(prompt, style=theme.PRIMARY_TEXT))
    body.add_row(Text(f"> {current}_", style=f"bold {theme.ACCENT_BLUE}"))
    if example:
        body.add_row(Text(f"Example: {example}", style=theme.DIM_TEXT))
    if error:
        body.add_row(Text(error, style=f"bold {theme.WARNING_ORANGE}"))
    body.add_row(Text("Enter confirms. Esc goes back.", style=theme.DIM_TEXT))
    return Panel(body, title=f"[bold {theme.TITLE_PURPLE}]{title}[/]",
                 border_style=theme.BORDER_BLUE, padding=(1, 2))


def review_panel(action: PowerActionHandler, target: datetime, seconds: float,
                 rollover_notice: str = "") -> Panel:
    details = Table.grid(padding=(0, 1))
    details.add_row(Text("Action:", style=theme.DIM_TEXT), Text(action.display_name, style=f"bold {theme.PRIMARY_TEXT}"))
    details.add_row(Text("Runs at:", style=theme.DIM_TEXT), Text(timing.format_target(target), style=theme.PRIMARY_TEXT))
    details.add_row(Text("In:", style=theme.DIM_TEXT), Text(timing.format_duration(seconds), style=theme.PRIMARY_TEXT))
    details.add_row(Text("Safety:", style=theme.DIM_TEXT),
                    Text("Standard attempt first; 2-minute grace before forced retry.", style=theme.DIM_TEXT))
    if rollover_notice:
        details.add_row(Text("Notice:", style=f"bold {theme.WARNING_ORANGE}"),
                        Text(rollover_notice, style=f"bold {theme.WARNING_ORANGE}"))
    body = Table.grid(padding=(0, 0))
    body.add_row(details)
    body.add_row(Text("Press Enter or Y to confirm. N/Esc goes back.", style=theme.DIM_TEXT))
    return Panel(body, title=f"[bold {theme.WARNING_ORANGE}]REVIEW SCHEDULE[/]",
                 border_style=theme.WARNING_ORANGE, padding=(1, 2))


def countdown_panel(schedule: ActiveSchedule, actions: Sequence[PowerActionHandler],
                    now: Optional[datetime] = None) -> Panel:
    now = now or datetime.now()
    status_value = schedule.status.value if hasattr(schedule.status, "value") else str(schedule.status)
    label = _action_label(schedule, actions)
    remaining = schedule.remaining_seconds(now)
    big = Text(timing.format_countdown(remaining), style=theme.COUNTDOWN_BIG, justify="center")
    badge = Text("ACTIVE SCHEDULE", style=f"bold {theme.ACCENT_BLUE}")
    if status_value == "grace_period":
        badge = Text("GRACE PERIOD - SAVE YOUR WORK", style=f"bold {theme.WARNING_ORANGE}")
    target = schedule.target_datetime
    body = Table.grid(padding=(0, 0))
    body.add_row(Align.center(badge))
    body.add_row(Align.center(big))
    body.add_row(Align.center(Text(label, style=f"bold {theme.PRIMARY_TEXT}")))
    body.add_row(Align.center(Text(f"Runs at {timing.format_target(target)}", style=theme.DIM_TEXT)))
    if status_value == "grace_period":
        grace_msg = schedule.error_message or "Forced execution follows this 2-minute grace period."
        body.add_row(Align.center(Text(grace_msg, style=f"bold {theme.WARNING_ORANGE}")))
    body.add_row(Align.center(Text("Press E to edit. C/Esc to cancel. Q to hide.", style=theme.DIM_TEXT)))
    return Panel(body, title=f"[bold {theme.TITLE_PURPLE}]SMART POWER[/]",
                 border_style=theme.BORDER_BLUE, padding=(1, 2))


def confirm_panel(title: str, question: str) -> Panel:
    body = Table.grid(padding=(0, 0))
    body.add_row(Text(question, style=f"bold {theme.PRIMARY_TEXT}"))
    body.add_row(Text("Press Y/Enter for Yes, N/Esc for No.", style=theme.DIM_TEXT))
    return Panel(body, title=f"[bold {theme.WARNING_ORANGE}]{title}[/]",
                 border_style=theme.WARNING_ORANGE, padding=(1, 2))


def info_panel(title: str, lines: List[str], style: str = "",
               log_path: Optional[Union[Path, str]] = None) -> Panel:
    body = Table.grid(padding=(0, 0))
    for line in lines:
        body.add_row(Text(line, style=style or theme.PRIMARY_TEXT))
    if log_path is not None:
        body.add_row(Text(f"Log file: {log_path}", style=theme.DIM_TEXT, overflow="fold"))
    body.add_row(Text("Press any key to continue.", style=theme.DIM_TEXT))
    return Panel(body, title=f"[bold {theme.TITLE_PURPLE}]{title}[/]",
                 border_style=theme.BORDER_BLUE, padding=(1, 2))


def error_panel(message: str, log_path: Optional[Union[Path, str]] = None) -> Panel:
    resolved = log_path if log_path is not None else logging_utils.default_log_path()
    return info_panel("ERROR", [message], style=f"bold {theme.ERROR_RED}", log_path=resolved)
