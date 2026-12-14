"""Reusable TUI visual primitives: frame, big digits, progress bar, pulse indicator."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, Optional, Tuple

from rich import box
from rich.align import Align
from rich.console import Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .. import __version__
from ..core import timing
from ..core.models import ActiveSchedule, ScheduleStatus
from . import theme

MIN_WIDTH = 80
MIN_HEIGHT = 24
MAX_CARD_WIDTH = 82


class CountdownVisualState(str, Enum):
    NORMAL = "normal"
    FINAL_MINUTE = "final_minute"
    GRACE_PERIOD = "grace_period"


@dataclass(frozen=True)
class ScreenSize:
    width: int = MIN_WIDTH
    height: int = MIN_HEIGHT

    @property
    def is_compact(self) -> bool:
        return self.width < MIN_WIDTH or self.height < MIN_HEIGHT


# Pure 7-bit ASCII source using \uXXXX escapes for crisp 3-line half-block digits.
_UNICODE_DIGITS: Dict[str, Tuple[str, str, str]] = {
    "0": ("\u2588\u2580\u2588", "\u2588 \u2588", "\u2588\u2584\u2588"),
    "1": ("\u2584\u2588 ", " \u2588 ", "\u2584\u2588\u2584"),
    "2": ("\u2580\u2580\u2588", "\u2588\u2580\u2580", "\u2588\u2584\u2584"),
    "3": ("\u2580\u2580\u2588", "\u2580\u2580\u2588", "\u2584\u2584\u2588"),
    "4": ("\u2588 \u2588", "\u2580\u2580\u2588", "  \u2588"),
    "5": ("\u2588\u2580\u2580", "\u2580\u2580\u2588", "\u2584\u2584\u2588"),
    "6": ("\u2588\u2580\u2580", "\u2588\u2580\u2588", "\u2588\u2584\u2588"),
    "7": ("\u2580\u2580\u2588", "  \u2588", "  \u2588"),
    "8": ("\u2588\u2580\u2588", "\u2588\u2580\u2588", "\u2588\u2584\u2588"),
    "9": ("\u2588\u2580\u2588", "\u2580\u2580\u2588", "\u2584\u2584\u2588"),
    ":": (" \u2584 ", "   ", " \u2580 "),
}

_ASCII_DIGITS: Dict[str, Tuple[str, str, str]] = {
    "0": (" _ ", "| |", "|_|"),
    "1": ("   ", "  |", "  |"),
    "2": (" _ ", " _|", "|_ "),
    "3": (" _ ", " _|", " _|"),
    "4": ("   ", "|_|", "  |"),
    "5": (" _ ", "|_ ", " _|"),
    "6": (" _ ", "|_ ", "|_|"),
    "7": (" _ ", "  |", "  |"),
    "8": (" _ ", "|_|", "|_|"),
    "9": (" _ ", "|_|", " _|"),
    ":": ("   ", " . ", " . "),
}


def countdown_visual_state(schedule: ActiveSchedule, remaining: float) -> CountdownVisualState:
    status_value = schedule.status.value if hasattr(schedule.status, "value") else str(schedule.status)
    if status_value == ScheduleStatus.GRACE_PERIOD.value:
        return CountdownVisualState.GRACE_PERIOD
    if remaining < 60.0:
        return CountdownVisualState.FINAL_MINUTE
    return CountdownVisualState.NORMAL


def big_digits(text: str, style: str = theme.COUNTDOWN_BIG, unicode_ok: bool = True) -> Text:
    font = _UNICODE_DIGITS if unicode_ok else _ASCII_DIGITS
    rows = [[], [], []]
    for ch in text:
        glyph = font.get(ch, ("   ", f" {ch} ", "   "))
        for idx in range(3):
            rows[idx].append(glyph[idx])
    art = "\n".join(" ".join(row) for row in rows)
    return Text(art, style=style, justify="center", no_wrap=True)


def progress_bar(
    ratio: float,
    width: int = 36,
    frame: int = 0,
    state: CountdownVisualState = CountdownVisualState.NORMAL,
    unicode_ok: bool = True,
) -> Text:
    clamped = max(0.0, min(1.0, float(ratio)))
    bar_width = max(8, int(width))
    g = theme.glyphs(unicode_ok)
    filled = int(round(clamped * bar_width))
    filled = max(0, min(bar_width, filled))

    fill_color = theme.ACCENT_BLUE if state == CountdownVisualState.NORMAL else theme.WARNING_ORANGE
    head_color = theme.PRIMARY_TEXT if (frame % 4) in (0, 1) else fill_color
    head_char = g["bar_head"] if (frame % 2) == 0 else g["bar_soft"]

    bar = Text(no_wrap=True)
    if filled > 0 and filled < bar_width:
        bar.append(g["bar_fill"] * (filled - 1), style=f"{fill_color} on {theme.BACKGROUND}")
        bar.append(head_char, style=f"bold {head_color} on {theme.BACKGROUND}")
        bar.append(g["bar_empty"] * (bar_width - filled), style=f"{theme.BORDER_DIM} on {theme.BACKGROUND}")
    elif filled == bar_width:
        bar.append(g["bar_fill"] * bar_width, style=f"{fill_color} on {theme.BACKGROUND}")
    else:
        bar.append(head_char, style=f"{fill_color} on {theme.BACKGROUND}")
        bar.append(g["bar_empty"] * (bar_width - 1), style=f"{theme.BORDER_DIM} on {theme.BACKGROUND}")

    pct = int(round(clamped * 100))
    bar.append(f" {pct:3d}%", style=f"bold {fill_color} on {theme.BACKGROUND}")
    return bar


def pulse_indicator(
    frame: int = 0,
    state: CountdownVisualState = CountdownVisualState.NORMAL,
    unicode_ok: bool = True,
) -> Text:
    g = theme.glyphs(unicode_ok)
    symbol = g[f"pulse_{frame % 4}"]
    if state == CountdownVisualState.GRACE_PERIOD:
        color = theme.WARNING_ORANGE if (frame % 2) == 0 else theme.ERROR_RED
    elif state == CountdownVisualState.FINAL_MINUTE:
        color = theme.WARNING_ORANGE
    else:
        color = theme.ACCENT_BLUE
    return Text(symbol, style=f"bold {color} on {theme.BACKGROUND}")


def screen_frame(
    body: RenderableType,
    title: str,
    hints: str,
    now: Optional[datetime] = None,
    console_size: Optional[Tuple[int, int]] = None,
    border_style: str = theme.BORDER_BLUE,
    unicode_ok: bool = True,
    compact_title: Optional[str] = None,
) -> RenderableType:
    now = now or datetime.now()
    size = ScreenSize(*(console_size or (MIN_WIDTH, MIN_HEIGHT)))
    clock_str = timing.format_clock_time(now)
    g = theme.glyphs(unicode_ok)
    base_style = f"{theme.PRIMARY_TEXT} on {theme.BACKGROUND}"

    if size.is_compact:
        header_line = Text(no_wrap=True, overflow="ellipsis")
        header_line.append(f"SMART POWER v{__version__}", style=f"bold {theme.TITLE_PURPLE} on {theme.BACKGROUND}")
        header_line.append(f" | {compact_title or title} | {clock_str}", style=f"{theme.DIM_TEXT} on {theme.BACKGROUND}")
        notice = Text(
            f"Terminal too small (min {MIN_WIDTH}x{MIN_HEIGHT})",
            style=f"{theme.WARNING_ORANGE} on {theme.BACKGROUND}",
            no_wrap=True,
            overflow="ellipsis",
        )
        footer = Text(hints, style=f"{theme.DIM_TEXT} on {theme.BACKGROUND}", overflow="ellipsis")
        content = Group(header_line, notice, body, footer)
        return Panel(
            content,
            box=box.MINIMAL if unicode_ok else box.ASCII,
            border_style=border_style,
            style=base_style,
            padding=(0, 1),
            width=max(20, size.width),
        )

    card_width = min(size.width, MAX_CARD_WIDTH)
    card_height = min(max(22, size.height - 2), 28)
    inner_width = card_width - 6  # 2 border cols + 4 horizontal padding cols for padding=(1, 2)
    body_height = max(8, card_height - 8)  # 2 borders + 2 vertical padding + header + 2 dividers + footer

    header = Table.grid(expand=True)
    header.add_column(justify="left", ratio=2)
    header.add_column(justify="center", ratio=2)
    header.add_column(justify="right", ratio=1)
    brand = Text()
    brand.append("SMART POWER ", style=f"bold {theme.TITLE_PURPLE} on {theme.BACKGROUND}")
    brand.append(f"v{__version__}", style=f"{theme.DIM_TEXT} on {theme.BACKGROUND}")
    header.add_row(
        brand,
        Text(title, style=f"bold {theme.PRIMARY_TEXT} on {theme.BACKGROUND}"),
        Text(clock_str, style=f"{theme.ACCENT_BLUE} on {theme.BACKGROUND}"),
    )

    divider = Text(g["rule"] * max(10, inner_width), style=f"{theme.BORDER_DIM} on {theme.BACKGROUND}", no_wrap=True)
    footer = Text(
        hints,
        style=f"{theme.DIM_TEXT} on {theme.BACKGROUND}",
        justify="center",
        no_wrap=True,
        overflow="ellipsis",
    )
    framed_body = Align.center(body, vertical="middle", height=body_height, style=base_style)

    inner = Group(header, divider, framed_body, divider, footer)
    panel = Panel(
        inner,
        box=box.ROUNDED if unicode_ok else box.ASCII,
        border_style=border_style,
        style=base_style,
        padding=(1, 2),
        width=card_width,
        height=card_height,
    )
    return Align.center(panel, style=base_style)
