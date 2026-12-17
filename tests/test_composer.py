"""Streamlined behavioral tests for Setup/Edit composer state, parsing, and key discipline."""
import unittest
from datetime import datetime

from src.smart_power.actions import registry
from src.smart_power.core.models import PowerActionType, ScheduleMode
from src.smart_power.tui import composer
from src.smart_power.tui.composer import QUICK_PRESETS, ComposerDraft, ComposerFocus
from tests.helpers import make_schedule


class ComposerParsingTests(unittest.TestCase):
    NOW = datetime(2026, 12, 12, 14, 20, 0)  # 02:20 PM

    def test_presets_and_selector_activation_rules(self):
        self.assertEqual([(p.label, p.seconds) for p in QUICK_PRESETS],
                         [("15m", 900), ("30m", 1800), ("1h", 3600), ("1h 30m", 5400), ("2h", 7200)])
        self.assertTrue(composer.is_selector_active(ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="25")))
        self.assertFalse(composer.is_selector_active(ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="7:13")))
        for text in ("", "1", "4", "9:30", "12", "1234", "0930", "1275"):
            self.assertTrue(composer.is_selector_active(ComposerDraft(mode=ScheduleMode.EXACT, time_text=text)), text)
        for text in ("0", "0:15", "13", "16:30", "1630", "0015", "0000", "143", "030", "2500"):
            self.assertFalse(composer.is_selector_active(ComposerDraft(mode=ScheduleMode.EXACT, time_text=text)), text)

    def test_relative_parsing_plain_colon_1200_and_invalid(self):
        valid = [
            ("25", "min", 1500.0, True, "25m"),
            ("2", "hr", 7200.0, True, "2h"),
            ("1200", "min", 72000.0, True, "20h"),
            ("1:30", "hr", 5400.0, False, "1h 30m"),
            ("7:13", "min", 7 * 3600 + 13 * 60, False, "7h 13m"),
        ]
        for text, unit, secs, sel, frag in valid:
            with self.subTest(text=text, unit=unit):
                p = composer.parse_composer_time(ComposerDraft(mode=ScheduleMode.RELATIVE, time_text=text, unit=unit), self.NOW)
                self.assertTrue(p.valid)
                self.assertEqual((p.duration_seconds, p.selector_active), (secs, sel))
                self.assertIn(frag, p.preview_text)
        for bad, unit in (("0", "min"), ("0:00", "min"), ("24:01", "min"), ("25", "hr"),
                          ("1:65", "min"), ("1:", "min"), ("1:3", "min"), ("", "min")):
            p = composer.parse_composer_time(ComposerDraft(mode=ScheduleMode.RELATIVE, time_text=bad, unit=unit), self.NOW)
            self.assertFalse(p.valid, bad)
            self.assertTrue(p.error_text)

    def test_exact_12h_24h_four_digit_hhmm_and_three_digit_rejection(self):
        # Nearest-future 12h default vs explicit touched AM/PM.
        p_auto = composer.parse_composer_time(ComposerDraft(mode=ScheduleMode.EXACT, time_text="4"), self.NOW)
        self.assertEqual((p_auto.valid, p_auto.effective_period, p_auto.exact_target),
                         (True, "PM", datetime(2026, 12, 12, 16, 0)))
        p_am = composer.parse_composer_time(
            ComposerDraft(mode=ScheduleMode.EXACT, time_text="4", period="AM", period_touched=True), self.NOW)
        self.assertEqual((p_am.rolled_over, p_am.exact_target), (True, datetime(2026, 12, 13, 4, 0)))

        # 4-digit HHMM (12h & 24h) + standard 24h.
        hhmm_cases = [
            ("1234", "PM", True, True, (12, 34)),
            ("0930", "PM", True, True, (21, 30)),
            ("1630", "AM", False, False, (16, 30)),
            ("0015", "AM", False, False, (0, 15)),
            ("0000", "AM", False, False, (0, 0)),
            ("16", "AM", False, False, (16, 0)),
            ("0:15", "AM", False, False, (0, 15)),
        ]
        for text, period, touched, sel, hm in hhmm_cases:
            with self.subTest(text=text):
                p = composer.parse_composer_time(
                    ComposerDraft(mode=ScheduleMode.EXACT, time_text=text, period=period, period_touched=touched), self.NOW)
                self.assertTrue(p.valid)
                self.assertEqual((p.selector_active, p.exact_target.hour, p.exact_target.minute), (sel, *hm))

        # Ambiguous 3-digit Exact hint + out-of-range rejections.
        p_143 = composer.parse_composer_time(ComposerDraft(mode=ScheduleMode.EXACT, time_text="143"), self.NOW)
        self.assertFalse(p_143.valid)
        self.assertIn("4 digits", p_143.error_text)
        self.assertIn(":", p_143.error_text)
        for bad in ("", "24", "24:00", "9:75", "9:", "9:3", "030", "2500", "1275"):
            self.assertFalse(composer.parse_composer_time(ComposerDraft(mode=ScheduleMode.EXACT, time_text=bad), self.NOW).valid, bad)

    def test_edit_draft_preserves_original_target_when_unmodified(self):
        sched = make_schedule(action=PowerActionType.SLEEP, mode=ScheduleMode.RELATIVE, seconds_from_now=600)
        draft = composer.draft_from_schedule(sched, registry.all_actions(), self.NOW)
        self.assertEqual((draft.editing_schedule_id, draft.action_index, draft.focus, draft.time_modified),
                         (sched.schedule_id, 2, ComposerFocus.TIME_INPUT, False))
        p = composer.parse_composer_time(draft, self.NOW)
        self.assertEqual((p.valid, p.exact_target, p.duration_seconds), (True, sched.target_datetime, None))


class ComposerNavigationAndInputTests(unittest.TestCase):
    NOW = datetime(2026, 12, 12, 20, 24, 0)

    def test_strict_tab_space_shift_tab_cycle_and_no_up_down_jumps(self):
        draft = ComposerDraft(focus=ComposerFocus.TAB_BAR, time_text="15")
        for target in (ComposerFocus.QUICK_PRESETS, ComposerFocus.TIME_INPUT, ComposerFocus.ACTION_LIST, ComposerFocus.TAB_BAR):
            composer.handle_composer_key(draft, "TAB", 4, self.NOW)
            self.assertEqual(draft.focus, target)
        composer.handle_composer_key(draft, "SPACE", 4, self.NOW)
        self.assertEqual(draft.focus, ComposerFocus.QUICK_PRESETS)
        composer.handle_composer_key(draft, "SHIFT_TAB", 4, self.NOW)
        self.assertEqual(draft.focus, ComposerFocus.TAB_BAR)

        # Up/Down on TAB_BAR and QUICK_PRESETS never jump sections.
        for focus in (ComposerFocus.TAB_BAR, ComposerFocus.QUICK_PRESETS):
            for key in ("UP", "DOWN"):
                d = ComposerDraft(mode=ScheduleMode.RELATIVE, focus=focus, time_text="15")
                composer.handle_composer_key(d, key, 4, self.NOW)
                self.assertEqual(d.focus, focus)

        # SELECTOR entered only via RIGHT, exited via LEFT, and TAB/SPACE/SHIFT_TAB leave cleanly.
        draft.focus = ComposerFocus.TIME_INPUT
        composer.handle_composer_key(draft, "RIGHT", 4, self.NOW)
        self.assertEqual(draft.focus, ComposerFocus.SELECTOR)
        composer.handle_composer_key(draft, "UP", 4, self.NOW)
        self.assertEqual(draft.unit, "hr")
        composer.handle_composer_key(draft, "LEFT", 4, self.NOW)
        self.assertEqual(draft.focus, ComposerFocus.TIME_INPUT)
        composer.handle_composer_key(draft, "RIGHT", 4, self.NOW)
        composer.handle_composer_key(draft, "TAB", 4, self.NOW)
        self.assertEqual(draft.focus, ComposerFocus.ACTION_LIST)
        draft.focus = ComposerFocus.SELECTOR
        composer.handle_composer_key(draft, "SHIFT_TAB", 4, self.NOW)
        self.assertEqual(draft.focus, ComposerFocus.QUICK_PRESETS)

        # Inactive selector ignores RIGHT.
        draft.focus = ComposerFocus.TIME_INPUT
        draft.time_text = "1:30"
        composer.handle_composer_key(draft, "RIGHT", 4, self.NOW)
        self.assertEqual(draft.focus, ComposerFocus.TIME_INPUT)

    def test_quick_presets_smart_enter_digit_jump_and_mode_switch(self):
        # Empty Duration + Enter on Quick applies highlighted preset (15m) and submits.
        d_empty = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="", unit="hr", preset_index=0, focus=ComposerFocus.QUICK_PRESETS)
        self.assertEqual(composer.handle_composer_key(d_empty, "ENTER", 4, self.NOW), "SUBMIT")
        self.assertEqual((d_empty.time_text, d_empty.unit, d_empty.time_modified), ("15", "min", True))

        # Non-empty custom Duration ("25") and unmodified edit draft are preserved on Quick Enter.
        d_custom = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="25", unit="min", focus=ComposerFocus.QUICK_PRESETS)
        self.assertEqual(composer.handle_composer_key(d_custom, "ENTER", 4, self.NOW), "SUBMIT")
        self.assertEqual(d_custom.time_text, "25")

        sched = make_schedule(action=PowerActionType.LOCK, mode=ScheduleMode.RELATIVE, seconds_from_now=600)
        d_edit = composer.draft_from_schedule(sched, registry.all_actions(), self.NOW)
        d_edit.focus = ComposerFocus.QUICK_PRESETS
        self.assertEqual(composer.handle_composer_key(d_edit, "ENTER", 4, self.NOW), "SUBMIT")
        self.assertFalse(d_edit.time_modified)

        # Quick RIGHT applies immediately; digit jumps to TIME_INPUT; M switches tab preserving action.
        d = ComposerDraft(action_index=2)
        composer.handle_composer_key(d, "RIGHT", 4, self.NOW)
        self.assertEqual((d.preset_index, d.time_text), (1, "30"))
        composer.handle_composer_key(d, "7", 4, self.NOW)
        self.assertEqual((d.focus, d.time_text), (ComposerFocus.TIME_INPUT, "7"))
        composer.handle_composer_key(d, "m", 4, self.NOW)
        self.assertEqual((d.mode, d.time_text, d.action_index), (ScheduleMode.EXACT, "", 2))

    def test_stepping_max_length_letters_and_localized_digits(self):
        # Empty Up/Down initializes 1 min (Relative) or next whole hour (Exact).
        d_rel = ComposerDraft(mode=ScheduleMode.RELATIVE, time_text="", unit="hr", focus=ComposerFocus.TIME_INPUT)
        composer.handle_composer_key(d_rel, "UP", 4, self.NOW)
        self.assertEqual((d_rel.time_text, d_rel.unit), ("1", "min"))
        d_ex = ComposerDraft(mode=ScheduleMode.EXACT, time_text="", focus=ComposerFocus.TIME_INPUT)
        composer.handle_composer_key(d_ex, "UP", 4, self.NOW)
        self.assertEqual(d_ex.time_text, "21:00")

        # 4-digit Exact stepping + AM/PM flip across 11:59 <-> 12:00 + 0000/1630.
        step_cases = [
            ("1234", "AM", True, "UP", "12:35", "AM"),
            ("1159", "AM", True, "UP", "12:00", "PM"),
            ("1200", "PM", True, "DOWN", "11:59", "AM"),
            ("0000", "AM", False, "DOWN", "23:59", "AM"),
            ("1630", "AM", False, "UP", "16:31", "AM"),
        ]
        for text, period, touched, key, exp_t, exp_p in step_cases:
            with self.subTest(text=text, key=key):
                d = ComposerDraft(mode=ScheduleMode.EXACT, time_text=text, period=period,
                                  period_touched=touched, focus=ComposerFocus.TIME_INPUT)
                composer.handle_composer_key(d, key, 4, self.NOW)
                self.assertEqual((d.time_text, d.period), (exp_t, exp_p))

        # Colonless cap at 4 digits, non-M letters ignored, Persian digits normalized, superscripts ignored.
        d_cap = ComposerDraft(mode=ScheduleMode.EXACT, time_text="1630", focus=ComposerFocus.TIME_INPUT)
        composer.handle_composer_key(d_cap, "9", 4, self.NOW)
        composer.handle_composer_key(d_cap, "x", 4, self.NOW)
        self.assertEqual(d_cap.time_text, "1630")

        d_fa = ComposerDraft(mode=ScheduleMode.RELATIVE, focus=ComposerFocus.QUICK_PRESETS)
        composer.handle_composer_key(d_fa, "\u06f2", 4, self.NOW)
        composer.handle_composer_key(d_fa, "\u06f5", 4, self.NOW)
        composer.handle_composer_key(d_fa, "\u00b2", 4, self.NOW)
        self.assertEqual(d_fa.time_text, "25")
        self.assertTrue(d_fa.time_text.isascii())


if __name__ == "__main__":
    unittest.main()
