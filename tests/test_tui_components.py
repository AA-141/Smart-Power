"""Unit tests for tui.theme and tui.components (T003, T004)."""
import io
import unittest
from datetime import datetime, timedelta

from rich.console import Console
from rich.text import Text

from src.smart_power import __version__
from src.smart_power.core.models import ScheduleStatus
from src.smart_power.tui import components, theme
from tests.helpers import make_schedule

BLACK_BG_ANSI = "48;2;0;0;0"
ORANGE_ANSI = "38;2;251;146;60"
BLUE_ANSI = "38;2;56;189;248"


def render(renderable, width=80, height=24, color=False):
    console = Console(
        file=io.StringIO(),
        width=width,
        height=height,
        force_terminal=color,
        color_system="truecolor" if color else None,
        record=True,
    )
    console.print(renderable)
    return console.export_text(styles=color)


class ThemeTests(unittest.TestCase):
    def test_preserves_all_ten_existing_palette_constants(self):
        expected = {
            "BACKGROUND": "#000000",
            "BORDER_BLUE": "#1d4ed8",
            "ACCENT_BLUE": "#38bdf8",
            "PRIMARY_TEXT": "#ffffff",
            "DIM_TEXT": "#93c5fd",
            "TITLE_PURPLE": "#a78bfa",
            "WARNING_ORANGE": "#fb923c",
            "SUCCESS_GREEN": "#4ade80",
            "ERROR_RED": "#f87171",
            "COUNTDOWN_BIG": "bold #ffffff on #000000",
        }
        for name, value in expected.items():
            self.assertEqual(getattr(theme, name), value, name)

    def test_derived_tints_exist_and_are_hex_colors(self):
        for name in ("SURFACE_BG", "BORDER_DIM", "FOCUS_BG", "ACTIVE_PILL_BG", "ACTIVE_PILL_FG", "MUTED_TEXT"):
            value = getattr(theme, name)
            self.assertTrue(value.startswith("#") and len(value) == 7, f"{name}={value}")
        self.assertEqual(theme.FOCUS_BG, "#1d4ed8")
        self.assertEqual(theme.ACTIVE_PILL_BG, "#38bdf8")
        self.assertEqual(theme.ACTIVE_PILL_FG, "#000000")

    def test_upgraded_action_icons_and_ascii_fallbacks(self):
        expected_unicode = {
            "action_shutdown": "\u23fb",
            "action_restart": "\u21bb",
            "action_sleep": "\u263e",
            "action_lock": "\U0001f512",
        }
        expected_ascii = {
            "action_shutdown": "[X]",
            "action_restart": "[R]",
            "action_sleep": "[Z]",
            "action_lock": "[L]",
        }
        for key, glyph in expected_unicode.items():
            self.assertEqual(theme.UNICODE_GLYPHS[key], glyph, key)
        for key, glyph in expected_ascii.items():
            self.assertEqual(theme.ASCII_GLYPHS[key], glyph, key)

    def test_unicode_and_ascii_glyph_tables_have_matching_keys(self):
        self.assertEqual(set(theme.UNICODE_GLYPHS.keys()), set(theme.ASCII_GLYPHS.keys()))
        self.assertGreaterEqual(len(theme.UNICODE_GLYPHS), 8)
        for key, value in theme.ASCII_GLYPHS.items():
            self.assertTrue(value.isascii(), f"ASCII glyph {key} is not ASCII: {value!r}")

    def test_supports_unicode_checks_console_encoding(self):
        utf_console = Console(file=io.StringIO(), force_terminal=False)
        cp1252_console = type("FakeConsole", (), {"encoding": "cp1252"})()
        utf8_console = type("FakeConsole", (), {"encoding": "utf-8"})()
        self.assertTrue(theme.supports_unicode(utf8_console))
        self.assertFalse(theme.supports_unicode(cp1252_console))
        self.assertIsInstance(theme.supports_unicode(utf_console), bool)


class VisualStateAndPrimitivesTests(unittest.TestCase):
    def test_countdown_visual_state_transitions(self):
        armed = make_schedule(status=ScheduleStatus.ARMED)
        grace = make_schedule(status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True)
        self.assertEqual(
            components.countdown_visual_state(armed, 120.0),
            components.CountdownVisualState.NORMAL,
        )
        self.assertEqual(
            components.countdown_visual_state(armed, 60.0),
            components.CountdownVisualState.NORMAL,
        )
        self.assertEqual(
            components.countdown_visual_state(armed, 59.9),
            components.CountdownVisualState.FINAL_MINUTE,
        )
        self.assertEqual(
            components.countdown_visual_state(armed, 0.0),
            components.CountdownVisualState.FINAL_MINUTE,
        )
        self.assertEqual(
            components.countdown_visual_state(grace, 115.0),
            components.CountdownVisualState.GRACE_PERIOD,
        )

    def test_big_digits_renders_three_lines_for_unicode_and_ascii(self):
        for unicode_ok in (True, False):
            with self.subTest(unicode_ok=unicode_ok):
                rendered = render(components.big_digits("01:23:45", unicode_ok=unicode_ok), width=80)
                lines = [line for line in rendered.splitlines() if line.strip()]
                self.assertEqual(len(lines), 3)
                self.assertTrue(all(len(line) <= 70 for line in lines))
                if not unicode_ok:
                    self.assertTrue(rendered.isascii())

    def test_big_digits_supports_all_digits_and_colon(self):
        rendered = render(components.big_digits("0123456789:", unicode_ok=True), width=80)
        lines = [line for line in rendered.splitlines() if line.strip()]
        self.assertEqual(len(lines), 3)

    def test_progress_bar_clamps_ratio_and_animates_across_frames(self):
        low = render(components.progress_bar(-0.5, width=20, frame=0, unicode_ok=True))
        high = render(components.progress_bar(1.5, width=20, frame=0, unicode_ok=True))
        self.assertIn("0%", low)
        self.assertIn("100%", high)

        mid_ascii = render(components.progress_bar(0.5, width=20, frame=1, unicode_ok=False))
        self.assertIn("50%", mid_ascii)
        self.assertTrue(mid_ascii.isascii())

        warn_colored = render(
            components.progress_bar(
                0.8, width=20, frame=2, state=components.CountdownVisualState.FINAL_MINUTE, unicode_ok=True
            ),
            color=True,
        )
        self.assertIn(ORANGE_ANSI, warn_colored)

    def test_pulse_indicator_cycles_and_respects_state_and_ascii(self):
        frames_u = [render(components.pulse_indicator(i, unicode_ok=True)).strip() for i in range(4)]
        self.assertGreater(len(set(frames_u)), 1)

        frames_a = [render(components.pulse_indicator(i, unicode_ok=False)).strip() for i in range(4)]
        self.assertGreater(len(set(frames_a)), 1)
        self.assertTrue(all(f.isascii() for f in frames_a))

        normal_c = render(
            components.pulse_indicator(0, state=components.CountdownVisualState.NORMAL), color=True
        )
        grace_c = render(
            components.pulse_indicator(0, state=components.CountdownVisualState.GRACE_PERIOD), color=True
        )
        self.assertIn(BLUE_ANSI, normal_c)
        self.assertIn(ORANGE_ANSI, grace_c)


class ScreenFrameTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 12, 14, 30, 0)

    def test_screen_size_compact_detection(self):
        self.assertFalse(components.ScreenSize(80, 24).is_compact)
        self.assertFalse(components.ScreenSize(160, 45).is_compact)
        self.assertTrue(components.ScreenSize(79, 24).is_compact)
        self.assertTrue(components.ScreenSize(80, 23).is_compact)

    def test_full_layout_at_80x24_shows_header_version_clock_hints_and_black_bg(self):
        frame = components.screen_frame(
            Text("Body line", style=theme.PRIMARY_TEXT),
            title="HOME",
            hints="N New  Q Exit",
            now=self.now,
            console_size=(80, 24),
            unicode_ok=True,
        )
        plain = render(frame, width=80, height=24, color=False)
        for fragment in ("SMART POWER", f"v{__version__}", "HOME", "02:30 PM", "Body line", "N New"):
            self.assertIn(fragment, plain)
        lines = plain.splitlines()
        self.assertGreaterEqual(len(lines), 22)
        self.assertLessEqual(len(lines), 24)
        self.assertTrue(all(len(line) <= 80 for line in lines))
        # Interior dividers (excluding top/bottom box borders) must stay on exactly 2 single lines.
        rule_lines = [line for line in lines[1:-1] if theme.UNICODE_GLYPHS["rule"] * 10 in line]
        self.assertEqual(len(rule_lines), 2)

        colored = render(frame, width=80, height=24, color=True)
        self.assertIn(BLACK_BG_ANSI, colored)

    def test_screen_frame_centers_body_horizontally_and_vertically_at_80x24(self):
        frame = components.screen_frame(
            Text("Centered text", style=theme.PRIMARY_TEXT),
            title="HOME",
            hints="N New  Q Exit",
            now=self.now,
            console_size=(80, 24),
            unicode_ok=True,
        )
        lines = render(frame, width=80, height=24, color=False).splitlines()
        body_idx, body_line = next((i, l) for i, l in enumerate(lines) if "Centered text" in l)
        # Vertically near the middle of the 22-line frame (lines 8..13)
        self.assertGreaterEqual(body_idx, 8)
        self.assertLessEqual(body_idx, 13)
        # Horizontally balanced inside card borders (not pinned flush-left)
        inner = body_line[1:-1]
        left_pad = len(inner) - len(inner.lstrip())
        right_pad = len(inner) - len(inner.rstrip())
        self.assertLessEqual(abs(left_pad - right_pad), 1, f"Not horizontally centered: {inner!r}")
        self.assertGreater(left_pad, 15)

    def test_large_terminal_160x45_scales_and_centers_without_stretching(self):
        frame = components.screen_frame(
            Text("Centered body", style=theme.PRIMARY_TEXT),
            title="HOME",
            hints="N New  Q Exit",
            now=self.now,
            console_size=(160, 45),
            unicode_ok=True,
        )
        plain = render(frame, width=160, height=45, color=False)
        self.assertIn("Centered body", plain)
        lines = plain.splitlines()
        self.assertGreaterEqual(len(lines), 26)
        self.assertLessEqual(len(lines), 28)
        # Centered card should leave leading spaces on a 160-column terminal.
        non_empty = [line for line in lines if "SMART POWER" in line]
        self.assertEqual(len(non_empty), 1)
        self.assertGreater(len(non_empty[0]) - len(non_empty[0].lstrip()), 10)

    def test_compact_fallback_below_80x24_stays_readable_without_overflow(self):
        frame = components.screen_frame(
            Text("Compact body", style=theme.PRIMARY_TEXT),
            title="HOME",
            hints="N New  Q Exit",
            now=self.now,
            console_size=(60, 18),
            unicode_ok=True,
        )
        plain = render(frame, width=60, height=18, color=False)
        self.assertIn("80x24", plain)
        self.assertIn("Compact body", plain)
        lines = plain.splitlines()
        self.assertLessEqual(len(lines), 18)
        self.assertTrue(all(len(line) <= 60 for line in lines))

    def test_ascii_fallback_emits_only_ascii_characters(self):
        frame = components.screen_frame(
            Text("ASCII body", style=theme.PRIMARY_TEXT),
            title="HOME",
            hints="N New  Q Exit",
            now=self.now,
            console_size=(80, 24),
            unicode_ok=False,
        )
        plain = render(frame, width=80, height=24, color=False)
        self.assertTrue(plain.isascii())
        self.assertIn("ASCII body", plain)


if __name__ == "__main__":
    unittest.main()
