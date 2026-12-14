"""Unit tests for v0.2.0 tui.views (T010, T014, T023, T024)."""
import io
import unittest
from datetime import datetime, timedelta

from rich.console import Console

from src.smart_power import __version__
from src.smart_power.actions import registry
from src.smart_power.core.models import PowerActionType, ScheduleMode, ScheduleStatus
from src.smart_power.tui import components, composer, theme, views
from src.smart_power.tui.composer import ComposerDraft, ComposerFocus
from tests.helpers import make_schedule

ORANGE_ANSI = "38;2;251;146;60"
BLACK_BG_ANSI = "48;2;0;0;0"
MUTED_ANSI = "38;2;100;116;139"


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


class HomeViewsTests(unittest.TestCase):
    def setUp(self):
        self.actions = registry.all_actions()
        self.now = datetime(2026, 12, 12, 16, 0, 0)

    def schedule(self, seconds, **kwargs):
        s = make_schedule(**kwargs)
        s.created_at_iso = (self.now - timedelta(seconds=60)).isoformat(timespec="seconds")
        s.target_time_iso = (self.now + timedelta(seconds=seconds)).isoformat(timespec="seconds")
        return s

    def test_home_idle_view_shows_header_version_clock_status_and_actions(self):
        text = render(views.home_idle_view(selected=0, now=self.now, console_size=(80, 24)), width=80)
        for fragment in ("SMART POWER", f"v{__version__}", "04:00 PM", "IDLE", "New Schedule", "Exit", "N", "Q"):
            self.assertIn(fragment, text)

    def test_home_active_normal_shows_big_digits_progress_pulse_action_and_hints(self):
        sched = self.schedule(125, action=PowerActionType.SHUTDOWN)
        text = render(views.home_active_view(sched, self.actions, now=self.now, frame=1, console_size=(80, 24)))
        for fragment in ("Shutdown System", "Runs at", "%", "Edit", "Cancel", "Hide", "E", "Q"):
            self.assertIn(fragment, text)
        # FR-011: no redundant small 'Remaining' text when big countdown digits are rendered.
        self.assertNotIn("Remaining", text)
        expected_digits = render(components.big_digits("00:02:05", unicode_ok=True), width=80).splitlines()[0].strip()
        self.assertIn(expected_digits, text)
        self.assertNotIn("GRACE PERIOD", text)
        colored = render(
            views.home_active_view(sched, self.actions, now=self.now, frame=1, console_size=(80, 24)),
            color=True,
        )
        self.assertNotIn(ORANGE_ANSI, colored)

    def test_home_active_final_minute_switches_to_warning_emphasis(self):
        sched = self.schedule(45, action=PowerActionType.LOCK)
        plain = render(views.home_active_view(sched, self.actions, now=self.now, frame=0, console_size=(80, 24)))
        self.assertIn("FINAL MINUTE", plain)
        self.assertNotIn("Remaining", plain)
        expected_digits = render(components.big_digits("00:00:45", unicode_ok=True), width=80).splitlines()[0].strip()
        self.assertIn(expected_digits, plain)
        colored = render(
            views.home_active_view(sched, self.actions, now=self.now, frame=0, console_size=(80, 24)),
            color=True,
        )
        self.assertIn(ORANGE_ANSI, colored)

    def test_home_active_grace_period_shows_banner_orange_and_cause_message(self):
        msg = "Access is denied. 2-minute grace period granted before forced retry."
        sched = self.schedule(90, status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True, error_message=msg)
        plain = render(views.home_active_view(sched, self.actions, now=self.now, frame=0, console_size=(80, 24)))
        self.assertIn("GRACE PERIOD", plain)
        self.assertIn("SAVE YOUR WORK", plain)
        self.assertIn("Access is denied", plain)
        colored = render(
            views.home_active_view(sched, self.actions, now=self.now, frame=0, console_size=(80, 24)),
            color=True,
        )
        self.assertIn(ORANGE_ANSI, colored)

    def test_home_active_expired_never_shows_negative_time(self):
        sched = self.schedule(-30)
        text = render(views.home_active_view(sched, self.actions, now=self.now, frame=0, console_size=(80, 24)))
        zero_digits = render(components.big_digits("00:00:00", unicode_ok=True), width=80).splitlines()[0].strip()
        self.assertIn(zero_digits, text)
        self.assertNotIn("-00", text)

    def test_home_active_uses_display_name_for_all_actions_and_fallback_for_unknown(self):
        names = {"shutdown": "Shutdown System", "restart": "Restart System", "sleep": "Sleep", "lock": "Lock Session"}
        for action_type in PowerActionType:
            with self.subTest(action=action_type):
                text = render(views.home_active_view(self.schedule(120, action=action_type), self.actions, now=self.now))
                self.assertIn(names[action_type.value], text)
        fallback = render(views.home_active_view(self.schedule(120), [], now=self.now))
        self.assertIn("shutdown", fallback)


class SetupViewTests(unittest.TestCase):
    def setUp(self):
        self.actions = registry.all_actions()
        self.now = datetime(2026, 12, 12, 14, 20, 0)

    def test_relative_setup_renders_tabs_quick_above_duration_selector_preview_and_actions(self):
        draft = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="15", unit="min", focus=ComposerFocus.QUICK_PRESETS)
        preview = composer.parse_composer_time(draft, self.now)
        text = render(views.setup_view(draft, preview, self.actions, now=self.now, console_size=(80, 24)), width=80)
        for fragment in ("Relative", "Exact", "Quick", "15m", "30m", "1h", "1h 30m", "2h", "Duration", "min", "hr",
                         "= 15m", "Shutdown System", "Restart System", "Sleep", "Lock Session"):
            self.assertIn(fragment, text)
        self.assertLess(text.index("Quick"), text.index("Duration"))

    def test_relative_colon_dims_selector_and_exact_24h_dims_am_pm(self):
        draft_rel = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="7:13", focus=ComposerFocus.TIME_INPUT)
        p_rel = composer.parse_composer_time(draft_rel, self.now)
        colored_rel = render(views.setup_view(draft_rel, p_rel, self.actions, now=self.now), color=True)
        self.assertIn(MUTED_ANSI, colored_rel)
        self.assertIn("7h 13m", render(views.setup_view(draft_rel, p_rel, self.actions, now=self.now)))

        draft_ex = ComposerDraft(mode=ScheduleMode.EXACT, time_text="16:30", focus=ComposerFocus.TIME_INPUT)
        p_ex = composer.parse_composer_time(draft_ex, self.now)
        plain_ex = render(views.setup_view(draft_ex, p_ex, self.actions, now=self.now))
        self.assertIn("Today at 16:30", plain_ex)
        self.assertIn("24h", plain_ex)
        colored_ex = render(views.setup_view(draft_ex, p_ex, self.actions, now=self.now), color=True)
        self.assertIn(MUTED_ANSI, colored_ex)

    def test_exact_empty_shows_placeholder_and_inline_error_highlights_field(self):
        draft = ComposerDraft(mode=ScheduleMode.EXACT, time_text="", focus=ComposerFocus.TIME_INPUT,
                              error="Enter a valid time (e.g. 4 or 16:30).")
        preview = composer.parse_composer_time(draft, self.now)
        text = render(views.setup_view(draft, preview, self.actions, now=self.now))
        self.assertIn("4 or 16:30", text)
        self.assertIn("Enter a valid time", text)

    def test_destructive_actions_are_visually_distinguishable(self):
        draft = ComposerDraft()
        preview = composer.parse_composer_time(draft, self.now)
        colored = render(views.setup_view(draft, preview, self.actions, now=self.now), color=True)
        self.assertIn(ORANGE_ANSI, colored)

    def test_setup_declutters_only_power_safe_tags_keeps_helpers_and_aligns_icons(self):
        from rich.cells import cell_len
        draft = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="15", unit="min", focus=ComposerFocus.TAB_BAR)
        preview = composer.parse_composer_time(draft, self.now)
        plain = render(views.setup_view(draft, preview, self.actions, now=self.now, console_size=(80, 24)), width=80)
        # FR-012: remove ONLY [power]/[safe] tags while preserving helper labels.
        self.assertNotIn("[power]", plain)
        self.assertNotIn("[safe]", plain)
        for helper in ("(M to switch)", "(min/hr)", "Power off this PC completely.", "Tab/Space Next"):
            self.assertIn(helper, plain)
        # All 4 upgraded Unicode action icons are present and action labels align on the exact same display column.
        for icon in ("\u23fb", "\u21bb", "\u263e", "\U0001f512"):
            self.assertIn(icon, plain)
        label_cols = []
        for label in ("Shutdown System", "Restart System", "Sleep", "Lock Session"):
            line = next(l for l in plain.splitlines() if label in l)
            prefix = line[:line.index(label)]
            label_cols.append(cell_len(prefix))
        self.assertEqual(len(set(label_cols)), 1, f"Misaligned action columns: {label_cols}")

        # High-contrast active pill / focus styles are present on focused controls (FR-013).
        colored = render(views.setup_view(draft, preview, self.actions, now=self.now, console_size=(80, 24)), color=True)
        self.assertIn("48;2;56;189;248", colored)  # ACTIVE_PILL_BG on focused Relative tab
        self.assertIn("38;2;0;0;0", colored)       # ACTIVE_PILL_FG black text on sky-blue pill

    def test_quick_preset_shows_no_active_highlight_when_duration_cleared_or_custom(self):
        active_pill_bg = "48;2;56;189;248"
        for text in ("", "25"):
            with self.subTest(time_text=text):
                draft = ComposerDraft(
                    mode=ScheduleMode.RELATIVE, time_text=text, unit="min",
                    preset_index=0, focus=ComposerFocus.TIME_INPUT,
                )
                preview = composer.parse_composer_time(draft, self.now)
                colored = render(views.setup_view(draft, preview, self.actions, now=self.now), color=True)
                quick_line = next(line for line in colored.splitlines() if "Quick:" in line)
                self.assertNotIn(active_pill_bg, quick_line)
                self.assertNotIn("38;2;56;189;248", quick_line)

        # Returning focus to Quick highlights the focused preset.
        draft_back = ComposerDraft(
            mode=ScheduleMode.RELATIVE, time_text="", unit="min",
            preset_index=0, focus=ComposerFocus.QUICK_PRESETS,
        )
        preview_back = composer.parse_composer_time(draft_back, self.now)
        colored_back = render(views.setup_view(draft_back, preview_back, self.actions, now=self.now), color=True)
        quick_line_back = next(line for line in colored_back.splitlines() if "Quick:" in line)
        self.assertIn(active_pill_bg, quick_line_back)


class SecondaryViewsTests(unittest.TestCase):
    def setUp(self):
        self.actions = registry.all_actions()
        self.now = datetime(2026, 12, 12, 16, 0, 0)

    def test_review_view_shows_details_safety_no_force_and_optional_rollover(self):
        target = datetime(2026, 12, 13, 15, 30)
        notice = "Selected time passed. Updated to Tomorrow at 03:30 PM. Confirm again."
        text = render(views.review_view(registry.get("shutdown"), target, 5400, rollover_notice=notice, now=self.now))
        for fragment in ("Shutdown System", "03:30 PM", "1 hour 30 minutes", "2-minute grace", "Tomorrow at 03:30 PM"):
            self.assertIn(fragment, text)
        self.assertNotIn("force:", text.lower())
        self.assertNotIn("toggle", text.lower())

    def test_conflict_confirm_arming_status_and_error_views(self):
        existing = make_schedule(action=PowerActionType.RESTART, seconds_from_now=300)
        conflict_text = render(views.conflict_view(existing, self.actions, now=self.now))
        for fragment in ("ACTIVE SCHEDULE EXISTS", "Restart System", "E", "C", "Esc"):
            self.assertIn(fragment, conflict_text)

        cancel_text = render(views.confirm_cancel_view(existing, self.actions, now=self.now))
        for fragment in ("CANCEL SCHEDULE", "restart", "Y", "N"):
            self.assertIn(fragment, cancel_text)

        arm_text = render(views.arming_cue_view(registry.get("lock"), self.now + timedelta(minutes=5), now=self.now))
        for fragment in ("SCHEDULE ARMED", "Lock Session", "Press any key"):
            self.assertIn(fragment, arm_text)

        log_path = r"C:\Users\tester\AppData\Local\SmartPower\smart_power.log"
        status_text = render(views.status_view("SCHEDULE FINISHED", ["Shutdown failed."], log_path=log_path, now=self.now))
        self.assertIn("Log file:", status_text)
        self.assertIn("smart_power.log", status_text)
        self.assertIn("Press any key to continue.", status_text)

        err_text = render(views.error_view("Something failed", log_path=log_path, now=self.now))
        self.assertIn("ERROR", err_text)
        self.assertIn("Something failed", err_text)
        self.assertIn("Log file:", err_text)
        self.assertNotIn("Traceback", err_text)


class LayoutBackdropAndFallbackTests(unittest.TestCase):
    def setUp(self):
        self.actions = registry.all_actions()
        self.now = datetime(2026, 12, 12, 16, 0, 0)
        self.grace = make_schedule(status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True)
        self.grace.created_at_iso = (self.now - timedelta(seconds=30)).isoformat(timespec="seconds")
        self.grace.target_time_iso = (self.now + timedelta(seconds=90)).isoformat(timespec="seconds")
        self.draft = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="25", unit="min")
        self.preview = composer.parse_composer_time(self.draft, self.now)

    def _all_screens(self, size=(80, 24), unicode_ok=True):
        return {
            "home_idle": views.home_idle_view(0, now=self.now, console_size=size, unicode_ok=unicode_ok),
            "home_active": views.home_active_view(self.grace, self.actions, now=self.now, frame=2,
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
            "error": views.error_view("Could not start background worker: [WinError 2] file not found",
                                      now=self.now, console_size=size, unicode_ok=unicode_ok),
        }

    def test_screens_paint_the_black_background(self):
        # Issue #10 resolved by shared screen_frame() painting #000000 on every screen.
        for name, panel in self._all_screens(size=(80, 24)).items():
            with self.subTest(screen=name):
                self.assertIn(BLACK_BG_ANSI, render(panel, width=80, height=24, color=True))

    def test_every_screen_fits_80x24(self):
        for name, panel in self._all_screens(size=(80, 24)).items():
            with self.subTest(screen=name):
                lines = render(panel, width=80, height=24).splitlines()
                self.assertLessEqual(len(lines), 24, f"{name} has {len(lines)} lines")
                self.assertTrue(all(len(line) <= 80 for line in lines), name)

    def test_every_screen_renders_cleanly_at_160x45(self):
        for name, panel in self._all_screens(size=(160, 45)).items():
            with self.subTest(screen=name):
                lines = render(panel, width=160, height=45).splitlines()
                self.assertLessEqual(len(lines), 45, name)
                self.assertTrue(all(len(line) <= 160 for line in lines), name)

    def test_every_screen_renders_compact_fallback_at_60x18(self):
        for name, panel in self._all_screens(size=(60, 18)).items():
            with self.subTest(screen=name):
                plain = render(panel, width=60, height=18)
                self.assertIn("80x24", plain)
                lines = plain.splitlines()
                self.assertLessEqual(len(lines), 18, f"{name} compact has {len(lines)} lines")
                self.assertTrue(all(len(line) <= 60 for line in lines), name)

    def test_every_screen_supports_pure_ascii_fallback(self):
        for name, panel in self._all_screens(size=(80, 24), unicode_ok=False).items():
            with self.subTest(screen=name):
                plain = render(panel, width=80, height=24)
                self.assertTrue(plain.isascii(), f"{name} emitted non-ASCII in ASCII mode")

    def test_interior_content_is_horizontally_centered_at_80x24(self):
        # Verify key screens center their interior block/lines instead of pinning flush-left.
        screens = self._all_screens(size=(80, 24), unicode_ok=True)
        # Single-line / centered-message assertions (each line symmetrically centered within card borders)
        centered_fragments = {
            "home_idle": "IDLE",
            "home_active": "Shutdown System",
            "confirm_cancel": "Cancel the scheduled",
            "status": "Schedule cancelled successfully.",
        }
        for name, fragment in centered_fragments.items():
            with self.subTest(centered_line=name):
                lines = render(screens[name], width=80, height=24).splitlines()
                line = next(l for l in lines if fragment in l)
                inner = line[1:-1]
                left_pad = len(inner) - len(inner.lstrip())
                right_pad = len(inner) - len(inner.rstrip())
                self.assertLessEqual(abs(left_pad - right_pad), 2, f"{name}: {inner!r}")

        # Multi-line block centering for Setup and Review (bounding box centered within card borders)
        for name in ("setup_rel", "review"):
            with self.subTest(centered_block=name):
                lines = render(screens[name], width=80, height=24).splitlines()
                rule_indices = [i for i, l in enumerate(lines[1:-1], 1) if theme.UNICODE_GLYPHS["rule"] * 10 in l]
                body_lines = [l[1:-1] for l in lines[rule_indices[0] + 1:rule_indices[1]] if l[1:-1].strip()]
                min_left = min(len(l) - len(l.lstrip()) for l in body_lines)
                min_right = min(len(l) - len(l.rstrip()) for l in body_lines)
                self.assertLessEqual(abs(min_left - min_right), 2, f"{name}: left={min_left}, right={min_right}")


if __name__ == "__main__":
    unittest.main()
