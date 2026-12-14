"""Central palette, derived tints, and Unicode/ASCII glyph maps for Smart Power TUI."""
from __future__ import annotations

import sys
from typing import Dict, Optional

BACKGROUND = "#000000"
BORDER_BLUE = "#1d4ed8"
ACCENT_BLUE = "#38bdf8"
PRIMARY_TEXT = "#ffffff"
DIM_TEXT = "#93c5fd"
TITLE_PURPLE = "#a78bfa"
WARNING_ORANGE = "#fb923c"
SUCCESS_GREEN = "#4ade80"
ERROR_RED = "#f87171"
COUNTDOWN_BIG = "bold #ffffff on #000000"

# Derived tints based on the core black/blue palette.
SURFACE_BG = "#0a1020"
BORDER_DIM = "#1e3a8a"
FOCUS_BG = "#1d4ed8"
ACTIVE_PILL_BG = "#38bdf8"
ACTIVE_PILL_FG = "#000000"
MUTED_TEXT = "#64748b"

UNICODE_GLYPHS: Dict[str, str] = {
    "pointer": "\u25b8",
    "dot": "\u2022",
    "rule": "\u2500",
    "check": "\u2713",
    "warn": "!",
    "pulse_0": "\u25cf",
    "pulse_1": "\u25c9",
    "pulse_2": "\u25cb",
    "pulse_3": "\u25c9",
    "bar_fill": "\u2588",
    "bar_head": "\u2593",
    "bar_soft": "\u2592",
    "bar_empty": "\u2591",
    "action_shutdown": "\u23fb",
    "action_restart": "\u21bb",
    "action_sleep": "\u263e",
    "action_lock": "\U0001f512",
}

ASCII_GLYPHS: Dict[str, str] = {
    "pointer": ">",
    "dot": "*",
    "rule": "-",
    "check": "+",
    "warn": "!",
    "pulse_0": "*",
    "pulse_1": "o",
    "pulse_2": ".",
    "pulse_3": "o",
    "bar_fill": "#",
    "bar_head": "=",
    "bar_soft": "+",
    "bar_empty": "-",
    "action_shutdown": "[X]",
    "action_restart": "[R]",
    "action_sleep": "[Z]",
    "action_lock": "[L]",
}


def glyphs(unicode_ok: bool = True) -> Dict[str, str]:
    return UNICODE_GLYPHS if unicode_ok else ASCII_GLYPHS


def supports_unicode(console: Optional[object] = None) -> bool:
    encoding = getattr(console, "encoding", None) if console is not None else None
    if not encoding:
        encoding = getattr(sys.stdout, "encoding", "") or ""
    return "utf" in str(encoding).lower()
