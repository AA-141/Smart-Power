"""core.timing: FR-002 parsing, rollover, overdue detection, formatting."""
import unittest
from datetime import datetime, timedelta

from src.smart_power.core import timing


class RelativeDurationTests(unittest.TestCase):
    def check_ok(self, text, seconds):
        ok, msg, value = timing.parse_relative_duration(text)
        self.assertTrue(ok, f"{text!r} should be valid: {msg}")
        self.assertEqual(value, seconds)
        self.assertEqual(msg, "")

    def check_bad(self, text):
        ok, msg, value = timing.parse_relative_duration(text)
        self.assertFalse(ok, f"{text!r} should be rejected")
        self.assertIsNone(value)
        self.assertTrue(msg)

    def test_valid_inputs(self):
        self.check_ok("25", 25 * 60)
        self.check_ok("25m", 25 * 60)
        self.check_ok("25M", 25 * 60)
        self.check_ok("2h", 7200)
        self.check_ok("2H", 7200)
        self.check_ok("1.5h", 5400)
        self.check_ok("  30 m  ", 1800)
        self.check_ok("1", 60)

    def test_boundaries(self):
        self.check_ok("24h", 86400)
        self.check_ok("1440", 86400)
        self.check_bad("24.01h")
        self.check_bad("1441")
        self.check_ok("1m", 60)
        self.check_bad("0.99m")
        self.check_bad("59s")

    def test_rejects_zero_negative_and_garbage(self):
        for text in ("0", "0m", "-5", "-1h", "abc", "", "   ", "1h30m", "5 minutes", "1,5h", "m", "h5"):
            with self.subTest(text=text):
                self.check_bad(text)

    def test_rejects_none(self):
        self.check_bad(None)

    def test_error_messages_are_english_and_actionable(self):
        self.assertIn("at least 1 minute", timing.parse_relative_duration("0")[1])
        self.assertIn("24 hours", timing.parse_relative_duration("25h")[1])
        self.assertIn("25m", timing.parse_relative_duration("x")[1])


class ExactTimeTests(unittest.TestCase):
    NOW = datetime(2026, 12, 8, 16, 0, 30)

    def parse(self, text, now=None):
        return timing.parse_exact_time(text, now or self.NOW)

    def test_future_today_has_no_rollover_marker(self):
        ok, extra, target = self.parse("17:30")
        self.assertTrue(ok)
        self.assertEqual(extra, "")
        self.assertEqual(target, datetime(2026, 12, 8, 17, 30))

    def test_past_time_rolls_to_tomorrow(self):
        ok, extra, target = self.parse("14:00")
        self.assertTrue(ok)
        self.assertEqual(extra, "Tomorrow")
        self.assertEqual(target, datetime(2026, 12, 9, 14, 0))

    def test_same_minute_already_started_rolls_over(self):
        ok, extra, target = self.parse("16:00")
        self.assertEqual(extra, "Tomorrow")
        self.assertEqual(target, datetime(2026, 12, 9, 16, 0))

    def test_exactly_now_rolls_over(self):
        now = datetime(2026, 12, 8, 16, 0, 0)
        ok, extra, target = self.parse("16:00", now)
        self.assertEqual(target, datetime(2026, 12, 9, 16, 0))

    def test_midnight_rollover_spec_example(self):
        now = datetime(2026, 12, 8, 22, 30)
        ok, extra, target = self.parse("01:15", now)
        self.assertTrue(ok)
        self.assertEqual(extra, "Tomorrow")
        self.assertEqual(target, datetime(2026, 12, 9, 1, 15))

    def test_month_and_year_rollover(self):
        now = datetime(2026, 12, 31, 23, 0)
        ok, extra, target = self.parse("06:00", now)
        self.assertEqual(target, datetime(2027, 1, 1, 6, 0))

    def test_twelve_hour_formats(self):
        cases = {
            "3:30 PM": (15, 30), "3:30 pm": (15, 30), "3:30PM": (15, 30), "3 PM": (15, 0),
            "12:00 AM": (0, 0), "12:00 PM": (12, 0), "12 AM": (0, 0), "11:59 PM": (23, 59),
            "3:30 P.M.": (15, 30), "9:05 am": (9, 5),
        }
        now = datetime(2026, 12, 8, 0, 0, 1)
        for text, (hour, minute) in cases.items():
            with self.subTest(text=text):
                ok, extra, target = self.parse(text, now)
                self.assertTrue(ok)
                self.assertEqual((target.hour, target.minute), (hour, minute))
                self.assertEqual(target.second, 0)
                self.assertEqual(target.microsecond, 0)

    def test_twenty_four_hour_edges(self):
        now = datetime(2026, 12, 8, 0, 0, 1)
        for text, hm in {"00:00": (0, 0), "23:59": (23, 59), "0:05": (0, 5), "9:05": (9, 5)}.items():
            with self.subTest(text=text):
                ok, _, target = self.parse(text, now)
                self.assertTrue(ok)
                self.assertEqual((target.hour, target.minute), hm)

    def test_invalid_inputs(self):
        for text in ("24:00", "25:00", "12:60", "13 PM", "0 PM", "abc", "", "  ", "15", "15:3a", "3:30 XM", "15:30:10"):
            with self.subTest(text=text):
                ok, msg, target = self.parse(text)
                self.assertFalse(ok)
                self.assertIsNone(target)
                self.assertIn("valid time", msg)

    def test_none_input(self):
        self.assertFalse(self.parse(None)[0])

    def test_defaults_to_current_clock(self):
        ok, _, target = timing.parse_exact_time("23:59")
        self.assertTrue(ok)
        self.assertGreater(target, datetime.now())
        self.assertLessEqual(target - datetime.now(), timedelta(days=1))


class WallClockTests(unittest.TestCase):
    def test_target_from_duration(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        self.assertEqual(timing.target_from_duration(90, now), datetime(2026, 1, 1, 12, 1, 30))

    def test_remaining_seconds_signed(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        self.assertEqual(timing.remaining_seconds(now + timedelta(seconds=10), now), 10)
        self.assertEqual(timing.remaining_seconds(now - timedelta(seconds=10), now), -10)

    def test_overdue_threshold_boundaries(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        self.assertFalse(timing.is_overdue(now + timedelta(minutes=5), now))
        self.assertFalse(timing.is_overdue(now, now))
        self.assertFalse(timing.is_overdue(now - timedelta(seconds=14), now))
        self.assertFalse(timing.is_overdue(now - timedelta(seconds=15), now))
        self.assertTrue(timing.is_overdue(now - timedelta(seconds=16), now))

    def test_overdue_custom_threshold(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        self.assertTrue(timing.is_overdue(now - timedelta(seconds=5), now, threshold=1))
        self.assertFalse(timing.is_overdue(now - timedelta(seconds=5), now, threshold=10))


class FormattingTests(unittest.TestCase):
    def test_countdown_uses_ceiling_without_skipping(self):
        self.assertEqual(timing.format_countdown(0.0), "00:00:00")
        self.assertEqual(timing.format_countdown(0.2), "00:00:01")
        self.assertEqual(timing.format_countdown(59.9), "00:01:00")
        self.assertEqual(timing.format_countdown(1499.1), "00:25:00")
        self.assertEqual(timing.format_countdown(1500.0), "00:25:00")
        self.assertEqual(timing.format_countdown(3661), "01:01:01")
        self.assertEqual(timing.format_countdown(86400), "24:00:00")

    def test_countdown_never_negative(self):
        self.assertEqual(timing.format_countdown(-5.0), "00:00:00")

    def test_duration_pluralization(self):
        self.assertEqual(timing.format_duration(3661), "1 hour 1 minute 1 second")
        self.assertEqual(timing.format_duration(7322), "2 hours 2 minutes 2 seconds")
        self.assertEqual(timing.format_duration(60), "1 minute")
        self.assertEqual(timing.format_duration(0), "0 seconds")
        self.assertEqual(timing.format_duration(-3), "0 seconds")

    def test_target_label_is_english(self):
        label = timing.format_target(datetime(2026, 12, 8, 15, 30))
        self.assertEqual(label, "Tuesday, December 08, 2026 at 03:30 PM")

    def test_format_clock_time(self):
        self.assertEqual(timing.format_clock_time(datetime(2026, 12, 8, 15, 30)), "03:30 PM")
        self.assertEqual(timing.format_clock_time(datetime(2026, 12, 8, 0, 0)), "12:00 AM")


if __name__ == "__main__":
    unittest.main()
