"""Consolidated visual tests for theme, components, layout centering, and screen views."""
import io
import unittest
from datetime import datetime, timedelta

from rich.cells import cell_len
from rich.console import Console
from rich.text import Text

from src.smart_power import __version__
from src.smart_power.actions import registry
from src.smart_power.core.models import PowerActionType, ScheduleMode, ScheduleStatus
from src.smart_power.tui import components, composer, theme, views
from src.smart_power.tui.composer import ComposerDraft, ComposerFocus
from tests.helpers import make_schedule

BLACK_BG_ANSI = "48;2;0;0;0"
ORANGE_ANSI = "38;2;251;146;60"
MUTED_ANSI = "38;2;100;116;139"


def render(renderable, width=80, height=24, color=False):
    console = Console(
        file=io.StringIO(), width=width, height=height,
        force_terminal=color, color_system="truecolor" if color else None, record=True,
    )
    console.print(renderable)
    return console.export_text(styles=color)


class ThemeAndPrimitivesTests(unittest.TestCase):
    def test_palette_contrast_tokens_icons_and_unicode_detection(self):
        self.assertEqual(theme.BACKGROUND, "#000000")
        self.assertEqual(theme.FOCUS_BG, "#1d4ed8")
        self.assertEqual(theme.ACTIVE_PILL_BG, "#38bdf8")
        self.assertEqual(theme.ACTIVE_PILL_FG, "#000000")
        self.assertEqual(set(theme.UNICODE_GLYPHS), set(theme.ASCII_GLYPHS))
        self.assertTrue(all(v.isascii() for v in theme.ASCII_GLYPHS.values()))
        self.assertEqual(
            (theme.UNICODE_GLYPHS["action_shutdown"], theme.UNICODE_GLYPHS["action_restart"],
             theme.UNICODE_GLYPHS["action_sleep"], theme.UNICODE_GLYPHS["action_lock"]),
            ("\u23fb", "\u21bb", "\u263e", "\U0001f512"),
        )
        self.assertTrue(theme.supports_unicode(type("C", (), {"encoding": "utf-8"})()))
        self.assertFalse(theme.supports_unicode(type("C", (), {"encoding": "cp1252"})()))

    def test_visual_states_big_digits_progress_bar_and_pulse(self):
        armed = make_schedule(status=ScheduleStatus.ARMED)
        grace = make_schedule(status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True)
        self.assertEqual(components.countdown_visual_state(armed, 60.0), components.CountdownVisualState.NORMAL)
        self.assertEqual(components.countdown_visual_state(armed, 59.9), components.CountdownVisualState.FINAL_MINUTE)
        self.assertEqual(components.countdown_visual_state(grace, 90.0), components.CountdownVisualState.GRACE_PERIOD)

        for unicode_ok in (True, False):
            art = render(components.big_digits("01:23:45", unicode_ok=unicode_ok), width=80)
            self.assertEqual(len([l for l in art.splitlines() if l.strip()]), 3)
            if not unicode_ok:
                self.assertTrue(art.isascii())
        self.assertIn("0%", render(components.progress_bar(-0.5, width=20)))
        self.assertIn("100%", render(components.progress_bar(1.5, width=20)))
        self.assertIn(ORANGE_ANSI, render(
            components.progress_bar(0.8, width=20, state=components.CountdownVisualState.FINAL_MINUTE), color=True))
        self.assertGreater(len({render(components.pulse_indicator(i)).strip() for i in range(4)}), 1)


class ScreenViewsAndLayoutTests(unittest.TestCase):
    def setUp(self):
        self.actions = registry.all_actions()
        self.now = datetime(2026, 12, 12, 16, 0, 0)
        self.grace = make_schedule(status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True,
                                   error_message="Access is denied. 2-minute grace period granted.")
        self.grace.created_at_iso = (self.now - timedelta(seconds=30)).isoformat(timespec="seconds")
        self.grace.target_time_iso = (self.now + timedelta(seconds=90)).isoformat(timespec="seconds")
        self.draft = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="15", unit="min", focus=ComposerFocus.TAB_BAR)
        self.preview = composer.parse_composer_time(self.draft, self.now)

    def _all_screens(self, size=(80, 24), unicode_ok=True):
        return {
            "home_idle": views.home_idle_view(0, now=self.now, console_size=size, unicode_ok=unicode_ok),
            "home_active": views.home_active_view(self.grace, self.actions, now=self.now, frame=1,
                                                  console_size=size, unicode_ok=unicode_ok),
            "setup_rel": views.setup_view(self.draft, self.preview, self.actions, now=self.now,
                                          console_size=size, unicode_ok=unicode_ok),
            "review": views.review_view(registry.get("shutdown"), self.now + timedelta(hours=2), 7200,
                                        rollover_notice="Tomorrow at 06:00 PM", now=self.now,
                                        console_size=size, unicode_ok=unicode_ok),
            "conflict": views.conflict_view(self.grace, self.actions, now=self.now,
                                            console_size=size, unicode_ok=unicode_ok),
            "confirm_cancel": views.confirm_cancel_view(self.grace, self.actions, now=self.now,
                                                        console_size=size, unicode_ok=unicode_ok),
            "arming_cue": views.arming_cue_view(registry.get("lock"), self.now + timedelta(minutes=5),
                                                now=self.now, console_size=size, unicode_ok=unicode_ok),
            "status": views.status_view("CANCELLED", ["Schedule cancelled successfully."], now=self.now,
                                        console_size=size, unicode_ok=unicode_ok),
            "error": views.error_view("Worker failed", now=self.now, console_size=size, unicode_ok=unicode_ok),
        }

    def test_frame_bounds_dividers_centering_black_bg_and_fallbacks(self):
        # 80x24 balanced height (22..24), single-line dividers, black bg, and centered interior.
        for name, panel in self._all_screens(size=(80, 24)).items():
            with self.subTest(screen=name):
                plain = render(panel, width=80, height=24)
                lines = plain.splitlines()
                self.assertTrue(22 <= len(lines) <= 24, f"{name}: {len(lines)}")
                self.assertTrue(all(len(l) <= 80 for l in lines), name)
                rules = [i for i, l in enumerate(lines[1:-1], 1) if theme.UNICODE_GLYPHS["rule"] * 10 in l]
                self.assertEqual(len(rules), 2, name)
                self.assertIn(BLACK_BG_ANSI, render(panel, width=80, height=24, color=True))

        # Horizontal centering across key screens (not flush-left).
        screens_80 = self._all_screens(size=(80, 24))
        for name, frag in (("home_idle", "IDLE"), ("home_active", "Shutdown System"),
                           ("confirm_cancel", "Cancel the scheduled"), ("status", "Schedule cancelled successfully.")):
            line = next(l for l in render(screens_80[name], 80, 24).splitlines() if frag in l)
            inner = line[1:-1]
            self.assertLessEqual(abs((len(inner) - len(inner.lstrip())) - (len(inner) - len(inner.rstrip()))), 2, name)
        for name in ("setup_rel", "review"):
            lines = render(screens_80[name], 80, 24).splitlines()
            rules = [i for i, l in enumerate(lines[1:-1], 1) if theme.UNICODE_GLYPHS["rule"] * 10 in l]
            body = [l[1:-1] for l in lines[rules[0] + 1:rules[1]] if l[1:-1].strip()]
            self.assertLessEqual(
                abs(min(len(l) - len(l.lstrip()) for l in body) - min(len(l) - len(l.rstrip()) for l in body)), 2, name)

        # 160x45 scales & centers; 60x18 compact fallback fits; ASCII fallback emits pure ASCII.
        large = render(views.home_idle_view(0, now=self.now, console_size=(160, 45)), 160, 45)
        self.assertTrue(all(len(l) <= 160 for l in large.splitlines()))
        for name, panel in self._all_screens(size=(60, 18)).items():
            compact = render(panel, 60, 18)
            self.assertIn("80x24", compact)
            self.assertLessEqual(len(compact.splitlines()), 18, name)
        for name, panel in self._all_screens(size=(80, 24), unicode_ok=False).items():
            self.assertTrue(render(panel, 80, 24).isascii(), name)

    def test_home_active_states_omit_remaining_duplicate_and_show_big_digits(self):
        sched = make_schedule(action=PowerActionType.SHUTDOWN)
        sched.created_at_iso = (self.now - timedelta(seconds=60)).isoformat(timespec="seconds")
        sched.target_time_iso = (self.now + timedelta(seconds=125)).isoformat(timespec="seconds")
        plain = render(views.home_active_view(sched, self.actions, now=self.now, console_size=(80, 24)))
        self.assertIn(f"v{__version__}", plain)
        self.assertIn("Shutdown System", plain)
        self.assertNotIn("Remaining", plain)
        self.assertIn(render(components.big_digits("00:02:05"), 80).splitlines()[0].strip(), plain)
        self.assertNotIn(ORANGE_ANSI, render(views.home_active_view(sched, self.actions, now=self.now), color=True))

        # Final minute switches to warning orange; grace period shows banner & cause.
        sched.target_time_iso = (self.now + timedelta(seconds=45)).isoformat(timespec="seconds")
        self.assertIn("FINAL MINUTE", render(views.home_active_view(sched, self.actions, now=self.now)))
        self.assertIn(ORANGE_ANSI, render(views.home_active_view(sched, self.actions, now=self.now), color=True))
        grace_plain = render(views.home_active_view(self.grace, self.actions, now=self.now))
        self.assertIn("GRACE PERIOD", grace_plain)
        self.assertIn("Access is denied", grace_plain)

    def test_setup_declutter_helpers_aligned_icons_and_quick_highlight_rules(self):
        plain = render(views.setup_view(self.draft, self.preview, self.actions, now=self.now, console_size=(80, 24)))
        self.assertNotIn("[power]", plain)
        self.assertNotIn("[safe]", plain)
        for frag in ("(M to switch)", "(min/hr)", "Power off this PC completely.", "Tab/Space Next"):
            self.assertIn(frag, plain)
        cols = [cell_len(next(l for l in plain.splitlines() if lbl in l).split(lbl)[0])
                for lbl in ("Shutdown System", "Restart System", "Sleep", "Lock Session")]
        self.assertEqual(len(set(cols)), 1, f"Misaligned action columns: {cols}")

        # High-contrast pill on focused tab; cleared/custom duration clears Quick highlight when unfocused.
        colored = render(views.setup_view(self.draft, self.preview, self.actions, now=self.now), color=True)
        self.assertIn("48;2;56;189;248", colored)
        self.assertIn("38;2;0;0;0", colored)
        for text in ("", "25"):
            d = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text=text, unit="min", focus=ComposerFocus.TIME_INPUT)
            q_line = next(l for l in render(views.setup_view(d, composer.parse_composer_time(d, self.now),
                                                             self.actions, now=self.now), color=True).splitlines()
                          if "Quick:" in l)
            self.assertNotIn("48;2;56;189;248", q_line)

        # Exact 24h dims AM/PM; secondary views show expected hints & log path.
        d_ex = ComposerDraft(mode=ScheduleMode.EXACT, time_text="16:30", focus=ComposerFocus.TIME_INPUT)
        self.assertIn(MUTED_ANSI, render(views.setup_view(d_ex, composer.parse_composer_time(d_ex, self.now),
                                                          self.actions, now=self.now), color=True))
        self.assertIn("Press any key", render(views.arming_cue_view(registry.get("lock"), self.now + timedelta(minutes=5), now=self.now)))
        err = render(views.error_view("boom", log_path=r"C:\tmp\smart_power.log", now=self.now))
        self.assertIn("Log file:", err)
        self.assertIn("Press any key to continue.", err)


if __name__ == "__main__":
    unittest.main()
