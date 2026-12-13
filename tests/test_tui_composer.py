"""Unit tests for tui.composer (T008, T009)."""
import unittest
from datetime import datetime, timedelta

from src.smart_power.actions import registry
from src.smart_power.core.models import PowerActionType, ScheduleMode
from src.smart_power.tui import composer
from src.smart_power.tui.composer import ComposerDraft, ComposerFocus, QUICK_PRESETS
from tests.helpers import make_schedule


class PresetAndSelectorTests(unittest.TestCase):
    def test_quick_presets_match_spec(self):
        expected = [
            ("15m", 900, "15", "min"),
            ("30m", 1800, "30", "min"),
            ("1h", 3600, "1", "hr"),
            ("1h 30m", 5400, "1:30", "min"),
            ("2h", 7200, "2", "hr"),
        ]
        actual = [(p.label, p.seconds, p.text, p.unit) for p in QUICK_PRESETS]
        self.assertEqual(actual, expected)

    def test_is_selector_active_relative(self):
        self.assertTrue(composer.is_selector_active(ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="25")))
        self.assertTrue(composer.is_selector_active(ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="")))
        self.assertFalse(composer.is_selector_active(ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="1:30")))
        self.assertFalse(composer.is_selector_active(ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="7:13")))

    def test_is_selector_active_exact_12h_vs_24h(self):
        for text in ("", "1", "4", "9:30", "12", "12:45"):
            with self.subTest(active=text):
                self.assertTrue(composer.is_selector_active(ComposerDraft(mode=ScheduleMode.EXACT, time_text=text)))
        for text in ("0", "0:15", "00:00", "13", "16", "16:30", "23:59", "24"):
            with self.subTest(inactive=text):
                self.assertFalse(composer.is_selector_active(ComposerDraft(mode=ScheduleMode.EXACT, time_text=text)))


class ParseComposerTimeTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 12, 14, 20, 0)  # 02:20 PM

    def test_relative_plain_minutes_and_hours(self):
        d_min = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="25", unit="min")
        p_min = composer.parse_composer_time(d_min, self.now)
        self.assertTrue(p_min.valid)
        self.assertTrue(p_min.selector_active)
        self.assertEqual(p_min.duration_seconds, 1500.0)
        self.assertIn("25m", p_min.preview_text)
        self.assertIn("Today at 02:45 PM", p_min.preview_text)

        d_hr = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="2", unit="hr")
        p_hr = composer.parse_composer_time(d_hr, self.now)
        self.assertTrue(p_hr.valid)
        self.assertTrue(p_hr.selector_active)
        self.assertEqual(p_hr.duration_seconds, 7200.0)
        self.assertIn("2h", p_hr.preview_text)

    def test_relative_colon_duration_disables_selector(self):
        d1 = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="1:30", unit="hr")
        p1 = composer.parse_composer_time(d1, self.now)
        self.assertTrue(p1.valid)
        self.assertFalse(p1.selector_active)
        self.assertEqual(p1.duration_seconds, 5400.0)
        self.assertIn("1h 30m", p1.preview_text)

        d2 = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="7:13", unit="min")
        p2 = composer.parse_composer_time(d2, self.now)
        self.assertTrue(p2.valid)
        self.assertFalse(p2.selector_active)
        self.assertEqual(p2.duration_seconds, 7 * 3600 + 13 * 60)
        self.assertIn("7h 13m", p2.preview_text)

    def test_relative_out_of_range_and_malformed_inputs(self):
        cases = [
            ("0", "min"),
            ("0:00", "min"),
            ("24:01", "min"),
            ("25", "hr"),
            ("1:65", "min"),
            ("1:", "min"),
            ("1:3", "min"),
            ("0:5", "min"),
            ("", "min"),
        ]
        for text, unit in cases:
            with self.subTest(text=text, unit=unit):
                p = composer.parse_composer_time(
                    ComposerDraft(mode=ScheduleMode.RELATIVE, time_text=text, unit=unit), self.now
                )
                self.assertFalse(p.valid)
                self.assertTrue(p.error_text)

    def test_exact_12h_hour_only_and_nearest_future_default(self):
        # At 14:20 (2:20 PM), "4" defaults to 04:00 PM today (nearest upcoming).
        d = ComposerDraft(mode=ScheduleMode.EXACT, time_text="4", period="AM", period_touched=False)
        p = composer.parse_composer_time(d, self.now)
        self.assertTrue(p.valid)
        self.assertTrue(p.selector_active)
        self.assertEqual(p.effective_period, "PM")
        self.assertEqual(p.exact_target, datetime(2026, 12, 12, 16, 0, 0))
        self.assertFalse(p.rolled_over)
        self.assertIn("Today at 04:00 PM", p.preview_text)

        # Explicit AM when touched rolls to tomorrow 04:00 AM.
        d_am = ComposerDraft(mode=ScheduleMode.EXACT, time_text="4", period="AM", period_touched=True)
        p_am = composer.parse_composer_time(d_am, self.now)
        self.assertTrue(p_am.valid)
        self.assertEqual(p_am.effective_period, "AM")
        self.assertEqual(p_am.exact_target, datetime(2026, 12, 13, 4, 0, 0))
        self.assertTrue(p_am.rolled_over)
        self.assertIn("Tomorrow at 04:00 AM", p_am.preview_text)

        # 9:30 with PM touched -> Today at 09:30 PM
        d_pm = ComposerDraft(mode=ScheduleMode.EXACT, time_text="9:30", period="PM", period_touched=True)
        p_pm = composer.parse_composer_time(d_pm, self.now)
        self.assertTrue(p_pm.valid)
        self.assertEqual(p_pm.exact_target, datetime(2026, 12, 12, 21, 30, 0))
        self.assertIn("Today at 09:30 PM", p_pm.preview_text)

    def test_exact_24h_auto_disables_selector_and_handles_rollover(self):
        cases = [
            ("16", datetime(2026, 12, 12, 16, 0, 0), False, "Today at 16:00"),
            ("16:30", datetime(2026, 12, 12, 16, 30, 0), False, "Today at 16:30"),
            ("0", datetime(2026, 12, 13, 0, 0, 0), True, "Tomorrow at 00:00"),
            ("0:15", datetime(2026, 12, 13, 0, 15, 0), True, "Tomorrow at 00:15"),
            ("13:00", datetime(2026, 12, 13, 13, 0, 0), True, "Tomorrow at 13:00"),
        ]
        for text, expected_target, rolled, fragment in cases:
            with self.subTest(text=text):
                p = composer.parse_composer_time(
                    ComposerDraft(mode=ScheduleMode.EXACT, time_text=text), self.now
                )
                self.assertTrue(p.valid)
                self.assertFalse(p.selector_active)
                self.assertEqual(p.effective_period, "")
                self.assertEqual(p.exact_target, expected_target)
                self.assertEqual(p.rolled_over, rolled)
                self.assertIn(fragment, p.preview_text)

    def test_exact_invalid_values(self):
        for text in ("", "24", "24:00", "25:00", "9:75", "16:60", "9:", "9:3", "16:5"):
            with self.subTest(text=text):
                p = composer.parse_composer_time(
                    ComposerDraft(mode=ScheduleMode.EXACT, time_text=text), self.now
                )
                self.assertFalse(p.valid)
                self.assertTrue(p.error_text)

    def test_edit_draft_preserves_original_target_when_time_unmodified(self):
        actions = registry.all_actions()
        sched = make_schedule(action=PowerActionType.SLEEP, mode=ScheduleMode.RELATIVE, seconds_from_now=600)
        draft = composer.draft_from_schedule(sched, actions, self.now)
        self.assertEqual(draft.editing_schedule_id, sched.schedule_id)
        self.assertEqual(draft.original_target, sched.target_datetime)
        self.assertFalse(draft.time_modified)
        self.assertEqual(draft.action_index, 2)
        self.assertEqual(draft.focus, ComposerFocus.TIME_INPUT)

        preview = composer.parse_composer_time(draft, self.now)
        self.assertTrue(preview.valid)
        self.assertEqual(preview.exact_target, sched.target_datetime)
        self.assertIsNone(preview.duration_seconds)


class HandleComposerKeyTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 12, 20, 24, 0)

    def test_digit_on_quick_presets_moves_focus_to_time_input_and_inserts_digit(self):
        draft = ComposerDraft()
        self.assertEqual(draft.focus, ComposerFocus.QUICK_PRESETS)
        composer.handle_composer_key(draft, "7", 4, self.now)
        self.assertEqual(draft.focus, ComposerFocus.TIME_INPUT)
        self.assertEqual(draft.time_text, "7")
        self.assertTrue(draft.time_modified)

    def test_quick_presets_left_right_applies_immediately(self):
        draft = ComposerDraft()
        composer.handle_composer_key(draft, "RIGHT", 4, self.now)
        self.assertEqual(draft.preset_index, 1)
        self.assertEqual(draft.time_text, "30")
        self.assertEqual(draft.unit, "min")
        composer.handle_composer_key(draft, "RIGHT", 4, self.now)
        composer.handle_composer_key(draft, "RIGHT", 4, self.now)
        self.assertEqual(draft.preset_index, 3)
        self.assertEqual(draft.time_text, "1:30")
        self.assertFalse(composer.is_selector_active(draft))

    def test_no_auto_advance_when_typing_digits_and_colon(self):
        draft = ComposerDraft(focus=ComposerFocus.TIME_INPUT, time_text="")
        for ch in ("7", ":", "1", "3"):
            composer.handle_composer_key(draft, ch, 4, self.now)
            self.assertEqual(draft.focus, ComposerFocus.TIME_INPUT)
        self.assertEqual(draft.time_text, "7:13")

    def test_tab_space_and_shift_tab_cycle_skipping_inactive_sections(self):
        # Relative with active selector: TAB_BAR -> QUICK_PRESETS -> TIME_INPUT -> SELECTOR -> ACTION_LIST -> TAB_BAR
        draft = ComposerDraft(focus=ComposerFocus.TAB_BAR, time_text="15")
        expected = [
            ComposerFocus.QUICK_PRESETS,
            ComposerFocus.TIME_INPUT,
            ComposerFocus.SELECTOR,
            ComposerFocus.ACTION_LIST,
            ComposerFocus.TAB_BAR,
        ]
        for target in expected:
            composer.handle_composer_key(draft, "TAB", 4, self.now)
            self.assertEqual(draft.focus, target)

        # Space moves forward, Shift+Tab moves backward
        composer.handle_composer_key(draft, "SPACE", 4, self.now)
        self.assertEqual(draft.focus, ComposerFocus.QUICK_PRESETS)
        composer.handle_composer_key(draft, "SHIFT_TAB", 4, self.now)
        self.assertEqual(draft.focus, ComposerFocus.TAB_BAR)

        # Relative with H:MM skips SELECTOR
        draft.time_text = "1:30"
        draft.focus = ComposerFocus.TIME_INPUT
        composer.handle_composer_key(draft, "TAB", 4, self.now)
        self.assertEqual(draft.focus, ComposerFocus.ACTION_LIST)

        # Exact 24h skips QUICK_PRESETS and SELECTOR
        draft_ex = ComposerDraft(mode=ScheduleMode.EXACT, time_text="16", focus=ComposerFocus.TAB_BAR)
        composer.handle_composer_key(draft_ex, "TAB", 4, self.now)
        self.assertEqual(draft_ex.focus, ComposerFocus.TIME_INPUT)
        composer.handle_composer_key(draft_ex, "TAB", 4, self.now)
        self.assertEqual(draft_ex.focus, ComposerFocus.ACTION_LIST)

    def test_m_switches_tabs_and_exact_create_starts_empty_c1(self):
        draft = ComposerDraft(action_index=2)
        composer.handle_composer_key(draft, "m", 4, self.now)
        self.assertEqual(draft.mode, ScheduleMode.EXACT)
        self.assertEqual(draft.focus, ComposerFocus.TIME_INPUT)
        self.assertEqual(draft.time_text, "")
        self.assertEqual(draft.action_index, 2)

        composer.handle_composer_key(draft, "M", 4, self.now)
        self.assertEqual(draft.mode, ScheduleMode.RELATIVE)
        self.assertEqual(draft.focus, ComposerFocus.QUICK_PRESETS)
        self.assertEqual(draft.action_index, 2)

    def test_up_down_on_empty_time_input_c2(self):
        d_rel = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="", unit="hr", focus=ComposerFocus.TIME_INPUT)
        composer.handle_composer_key(d_rel, "UP", 4, self.now)
        self.assertEqual(d_rel.time_text, "1")
        self.assertEqual(d_rel.unit, "min")

        # At 20:24, next upcoming whole hour is 21:00
        d_ex = ComposerDraft(mode=ScheduleMode.EXACT, time_text="", focus=ComposerFocus.TIME_INPUT)
        composer.handle_composer_key(d_ex, "UP", 4, self.now)
        self.assertEqual(d_ex.time_text, "21:00")

    def test_left_right_between_time_input_and_active_selector_and_up_down_toggles(self):
        draft = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="2", unit="min", focus=ComposerFocus.TIME_INPUT)
        composer.handle_composer_key(draft, "RIGHT", 4, self.now)
        self.assertEqual(draft.focus, ComposerFocus.SELECTOR)
        composer.handle_composer_key(draft, "UP", 4, self.now)
        self.assertEqual(draft.unit, "hr")
        composer.handle_composer_key(draft, "LEFT", 4, self.now)
        self.assertEqual(draft.focus, ComposerFocus.TIME_INPUT)

        # Inactive selector cannot be entered with RIGHT
        draft.time_text = "1:30"
        composer.handle_composer_key(draft, "RIGHT", 4, self.now)
        self.assertEqual(draft.focus, ComposerFocus.TIME_INPUT)

    def test_up_down_steps_numeric_and_colon_values(self):
        draft = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="1:59", focus=ComposerFocus.TIME_INPUT)
        composer.handle_composer_key(draft, "UP", 4, self.now)
        self.assertEqual(draft.time_text, "2:00")
        composer.handle_composer_key(draft, "DOWN", 4, self.now)
        self.assertEqual(draft.time_text, "1:59")

    def test_exact_12h_stepping_toggles_am_pm_across_11_59_and_12_00(self):
        draft = ComposerDraft(
            mode=ScheduleMode.EXACT, time_text="11:59", period="AM", period_touched=True,
            focus=ComposerFocus.TIME_INPUT,
        )
        composer.handle_composer_key(draft, "UP", 4, self.now)
        self.assertEqual((draft.time_text, draft.period, draft.period_touched), ("12:00", "PM", True))
        composer.handle_composer_key(draft, "DOWN", 4, self.now)
        self.assertEqual((draft.time_text, draft.period, draft.period_touched), ("11:59", "AM", True))

        draft_pm = ComposerDraft(
            mode=ScheduleMode.EXACT, time_text="11:59", period="PM", period_touched=True,
            focus=ComposerFocus.TIME_INPUT,
        )
        composer.handle_composer_key(draft_pm, "UP", 4, self.now)
        self.assertEqual((draft_pm.time_text, draft_pm.period, draft_pm.period_touched), ("12:00", "AM", True))
        composer.handle_composer_key(draft_pm, "DOWN", 4, self.now)
        self.assertEqual((draft_pm.time_text, draft_pm.period, draft_pm.period_touched), ("11:59", "PM", True))

        # Untouched period at 10:00 AM resolves 11:59 -> AM, so UP flips to 12:00 PM.
        morning = datetime(2026, 12, 12, 10, 0, 0)
        draft_auto = ComposerDraft(
            mode=ScheduleMode.EXACT, time_text="11:59", period="PM", period_touched=False,
            focus=ComposerFocus.TIME_INPUT,
        )
        composer.handle_composer_key(draft_auto, "UP", 4, morning)
        self.assertEqual((draft_auto.time_text, draft_auto.period, draft_auto.period_touched), ("12:00", "PM", True))

    def test_letters_other_than_m_are_ignored_on_time_input_fr009(self):
        draft = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="15", focus=ComposerFocus.TIME_INPUT)
        for ch in ("a", "h", "p", "x", "z"):
            res = composer.handle_composer_key(draft, ch, 4, self.now)
            self.assertIsNone(res)
        self.assertEqual(draft.time_text, "15")
        self.assertEqual(draft.error, "")

    def test_action_change_in_edit_mode_keeps_time_modified_false(self):
        sched = make_schedule(action=PowerActionType.SHUTDOWN, seconds_from_now=600)
        draft = composer.draft_from_schedule(sched, registry.all_actions(), self.now)
        draft.focus = ComposerFocus.ACTION_LIST
        composer.handle_composer_key(draft, "DOWN", 4, self.now)
        self.assertEqual(draft.action_index, 1)
        self.assertFalse(draft.time_modified)
        res = composer.handle_composer_key(draft, "ENTER", 4, self.now)
        self.assertEqual(res, "SUBMIT")


if __name__ == "__main__":
    unittest.main()
