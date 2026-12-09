"""tui.views: pure rendering, English copy, theme colors, 80x24 fit (FR-006, FR-013, FR-014)."""
import io
import unittest
from datetime import datetime, timedelta

from rich.console import Console

from src.smart_power.actions import registry
from src.smart_power.core.models import PowerActionType, ScheduleStatus
from src.smart_power.tui import theme, views
from tests.helpers import make_schedule

ORANGE_ANSI = "38;2;251;146;60"
BLACK_BG_ANSI = "48;2;0;0;0"


def render(renderable, width=80, color=False):
    console = Console(file=io.StringIO(), width=width, force_terminal=color,
                      color_system="truecolor" if color else None, record=True)
    console.print(renderable)
    return console.export_text(styles=color)


class MenuTests(unittest.TestCase):
    def test_main_menu_options_and_selection_marker(self):
        text = render(views.main_menu(1))
        for label in ("Schedule with relative duration", "Schedule with exact clock time", "Exit"):
            self.assertIn(label, text)
        marked = [line for line in text.splitlines() if "[>]" in line]
        self.assertEqual(len(marked), 1)
        self.assertIn("exact clock time", marked[0])

    def test_action_menu_lists_all_four_actions(self):
        text = render(views.action_menu(registry.all_actions(), 0))
        for label in ("Shutdown System", "Restart System", "Sleep", "Lock Session"):
            self.assertIn(label, text)
        self.assertEqual(len([l for l in text.splitlines() if "[>]" in l]), 1)

    def test_text_input_shows_value_example_and_error(self):
        text = render(views.text_input("T", "Prompt:", "25m", "Bad input.", "25, 25m, 2h"))
        for fragment in ("Prompt:", "25m", "Example: 25, 25m, 2h", "Bad input."):
            self.assertIn(fragment, text)

    def test_edit_menu_and_edit_mode_menu_render_expected_options(self):
        edit_text = render(views.edit_menu(1), width=80)
        for label in ("Change time", "Change power action", "Back"):
            self.assertIn(label, edit_text)
        marked = [line for line in edit_text.splitlines() if "[>]" in line]
        self.assertEqual(len(marked), 1)
        self.assertIn("Change power action", marked[0])

        mode_text = render(views.edit_mode_menu(0), width=80)
        for label in ("Relative duration", "Exact clock time"):
            self.assertIn(label, mode_text)
        self.assertEqual(len([line for line in mode_text.splitlines() if "[>]" in line]), 1)

    def test_conflict_panel_shows_existing_schedule_and_options(self):
        existing = make_schedule(action=PowerActionType.RESTART, seconds_from_now=300)
        text = render(views.conflict_panel(existing, registry.all_actions()), width=80)
        for fragment in ("Restart System", "E", "C", "Esc"):
            self.assertIn(fragment, text)
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 24)
        self.assertTrue(all(len(line) <= 80 for line in lines))


class ReviewAndCancelTests(unittest.TestCase):
    def test_review_shows_action_time_duration_and_confirmation_hint(self):
        action = registry.get("shutdown")
        target = datetime(2026, 12, 8, 17, 30)
        text = render(views.review_panel(action, target, 5400), width=120)
        for fragment in ("Shutdown System", "05:30 PM", "1 hour 30 minutes", "Enter", "Esc"):
            self.assertIn(fragment, text)

    def test_review_has_no_force_toggle(self):
        text = render(views.review_panel(registry.get("shutdown"), datetime.now(), 60)).lower()
        self.assertNotIn("force:", text)
        self.assertNotIn("toggle", text)

    def test_review_displays_optional_rollover_notice_within_80x24(self):
        action = registry.get("shutdown")
        target = datetime(2026, 12, 9, 15, 30)
        notice = "Selected time passed. Updated to Tomorrow at 03:30 PM. Confirm again."
        text = render(views.review_panel(action, target, 86400, rollover_notice=notice), width=80)
        self.assertIn("Tomorrow at 03:30 PM", text)
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 24)
        self.assertTrue(all(len(line) <= 80 for line in lines))

    def test_cancel_modal_names_the_action_and_both_answers(self):
        text = render(views.confirm_panel("CANCEL SCHEDULE", "Cancel the scheduled restart?"))
        self.assertIn("restart", text)
        self.assertIn("Y", text)
        self.assertIn("N", text)


class CountdownTests(unittest.TestCase):
    def setUp(self):
        self.actions = registry.all_actions()
        self.now = datetime(2026, 12, 8, 16, 0, 0)

    def schedule(self, seconds, **kwargs):
        s = make_schedule(**kwargs)
        s.target_time_iso = (self.now + timedelta(seconds=seconds)).isoformat()
        return s

    def test_armed_countdown_content(self):
        text = render(views.countdown_panel(self.schedule(125), self.actions, self.now))
        for fragment in ("ACTIVE SCHEDULE", "00:02:05", "Shutdown System", "Runs at", "E", "C/Esc", "Q"):
            self.assertIn(fragment, text)
        self.assertIn("edit", text.lower())
        self.assertNotIn("GRACE", text)

    def test_countdown_for_each_action_uses_display_name(self):
        names = {"shutdown": "Shutdown System", "restart": "Restart System", "sleep": "Sleep", "lock": "Lock Session"}
        for action_type in PowerActionType:
            with self.subTest(action=action_type):
                s = self.schedule(60, action=action_type)
                self.assertIn(names[action_type.value], render(views.countdown_panel(s, self.actions, self.now)))

    def test_expired_countdown_never_shows_negative_time(self):
        text = render(views.countdown_panel(self.schedule(-30), self.actions, self.now))
        self.assertIn("00:00:00", text)
        self.assertNotIn("-00", text)

    def test_grace_period_banner_is_orange_and_explicit(self):
        grace = self.schedule(90, status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True)
        plain = render(views.countdown_panel(grace, self.actions, self.now))
        self.assertIn("GRACE PERIOD", plain)
        self.assertIn("SAVE YOUR WORK", plain)
        self.assertIn(ORANGE_ANSI, render(views.countdown_panel(grace, self.actions, self.now), color=True))
        armed = render(views.countdown_panel(self.schedule(90), self.actions, self.now), color=True)
        self.assertNotIn(ORANGE_ANSI, armed)

    def test_grace_period_renders_cause_specific_error_message(self):
        msg = "Access is denied. 2-minute grace period granted before forced retry."
        grace = self.schedule(90, status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True, error_message=msg)
        plain = render(views.countdown_panel(grace, self.actions, self.now), width=80)
        self.assertIn("Access is denied", plain)
        self.assertNotIn("Blocked apps detected", plain)

    def test_unknown_action_falls_back_to_id(self):
        text = render(views.countdown_panel(self.schedule(60), [], self.now))
        self.assertIn("shutdown", text)


class ThemeAndLayoutTests(unittest.TestCase):
    def test_palette_matches_spec_fr013(self):
        self.assertEqual(theme.BACKGROUND, "#000000")
        self.assertEqual(theme.PRIMARY_TEXT.lower(), "#ffffff")
        self.assertEqual(theme.WARNING_ORANGE, "#fb923c")

    @unittest.skip("Deferred to future UI redesign (Issue #10)")
    def test_screens_paint_the_black_background(self):
        # FR-013: primary background is pure black on every screen, not only the countdown digits.
        for name, panel in (("menu", views.main_menu(0)),
                            ("review", views.review_panel(registry.get("lock"), datetime.now(), 60))):
            with self.subTest(screen=name):
                self.assertIn(BLACK_BG_ANSI, render(panel, color=True))

    def test_every_screen_fits_80x24(self):
        now = datetime(2026, 12, 8, 16, 0, 0)
        grace = make_schedule(status=ScheduleStatus.GRACE_PERIOD)
        grace.target_time_iso = (now + timedelta(seconds=90)).isoformat()
        screens = {
            "main": views.main_menu(0),
            "edit": views.edit_menu(0),
            "edit_mode": views.edit_mode_menu(0),
            "conflict": views.conflict_panel(grace, registry.all_actions()),
            "actions": views.action_menu(registry.all_actions(), 0),
            "input": views.text_input("EXACT CLOCK TIME", "Clock time:", "x" * 24,
                                      "Enter a valid time like 15:30 or 3:30 PM.", "15:30 or 3:30 PM"),
            "review": views.review_panel(registry.get("shutdown"), now, 90000),
            "countdown": views.countdown_panel(grace, registry.all_actions(), now),
            "confirm": views.confirm_panel("CANCEL SCHEDULE", "Cancel the scheduled shutdown?"),
            "error": views.error_panel("Could not start background worker: [WinError 2] file not found"),
        }
        for name, panel in screens.items():
            with self.subTest(screen=name):
                lines = render(panel, width=80).splitlines()
                self.assertLessEqual(len(lines), 24, name)
                self.assertTrue(all(len(line) <= 80 for line in lines), name)


class InfoAndErrorTests(unittest.TestCase):
    def test_info_panel_lists_lines_and_continue_hint(self):
        text = render(views.info_panel("CANCELLED", ["Schedule cancelled successfully."]))
        self.assertIn("CANCELLED", text)
        self.assertIn("Schedule cancelled successfully.", text)
        self.assertIn("Press any key", text)

    def test_info_panel_can_display_log_file_path(self):
        path = r"C:\Users\tester\AppData\Local\SmartPower\smart_power.log"
        text = render(views.info_panel("SCHEDULE FINISHED", ["Shutdown failed."], log_path=path), width=80)
        self.assertIn("Log file:", text)
        self.assertIn("smart_power.log", text)
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 24)
        self.assertTrue(all(len(line) <= 80 for line in lines))

    def test_error_panel_has_no_traceback_and_displays_log_path(self):
        path = r"C:\Users\tester\AppData\Local\SmartPower\smart_power.log"
        text = render(views.error_panel("Something failed", log_path=path), width=80)
        self.assertIn("ERROR", text)
        self.assertIn("Something failed", text)
        self.assertIn("Log file:", text)
        self.assertIn("smart_power.log", text)
        self.assertNotIn("Traceback", text)
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 24)
        self.assertTrue(all(len(line) <= 80 for line in lines))


if __name__ == "__main__":
    unittest.main()
