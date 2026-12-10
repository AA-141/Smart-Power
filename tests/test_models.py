"""core.models: ActiveSchedule serialization and state helpers."""
import unittest
from datetime import datetime, timedelta

from src.smart_power.core.models import ActiveSchedule, PowerActionType, ScheduleMode, ScheduleStatus
from tests.helpers import make_schedule


class ModelTests(unittest.TestCase):
    def test_round_trip_preserves_every_field(self):
        original = make_schedule(action=PowerActionType.RESTART, seconds_from_now=300, pid=4242,
                                 grace_period_granted=True, original_target_iso="2026-01-01T10:00:00",
                                 error_message="x")
        restored = ActiveSchedule.from_dict(original.to_dict())
        self.assertEqual(restored, original)

    def test_to_dict_schema_matches_data_model(self):
        payload = make_schedule().to_dict()
        self.assertEqual(set(payload), {
            "version", "schedule_id", "action", "mode", "target_time_iso", "created_at_iso",
            "status", "grace_period_granted", "original_target_iso", "worker_pid", "error_message"})
        self.assertEqual(payload["version"], 1)
        self.assertEqual(payload["action"], "shutdown")
        self.assertEqual(payload["status"], "armed")

    def test_enum_values_match_spec(self):
        self.assertEqual({a.value for a in PowerActionType}, {"shutdown", "restart", "sleep", "lock"})
        self.assertEqual({s.value for s in ScheduleStatus},
                         {"armed", "grace_period", "completed", "cancelled", "expired_sleep", "failed"})
        self.assertEqual({m.value for m in ScheduleMode}, {"relative", "exact"})

    def test_is_live_only_for_armed_and_grace(self):
        for status in ScheduleStatus:
            with self.subTest(status=status):
                live = status in (ScheduleStatus.ARMED, ScheduleStatus.GRACE_PERIOD)
                self.assertEqual(make_schedule(status=status).is_live, live)

    def test_remaining_seconds(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        schedule = make_schedule()
        schedule.target_time_iso = (now + timedelta(seconds=90)).isoformat()
        self.assertEqual(schedule.remaining_seconds(now), 90)
        self.assertEqual(schedule.remaining_seconds(now + timedelta(seconds=100)), -10)

    def test_from_dict_requires_core_keys(self):
        payload = make_schedule().to_dict()
        for key in ("schedule_id", "action", "target_time_iso", "created_at_iso"):
            broken = dict(payload)
            del broken[key]
            with self.subTest(missing=key), self.assertRaises(KeyError):
                ActiveSchedule.from_dict(broken)

    def test_from_dict_rejects_unknown_enum_values(self):
        for key, bad in (("action", "hibernate"), ("status", "bogus"), ("mode", "weekly")):
            payload = make_schedule().to_dict()
            payload[key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                ActiveSchedule.from_dict(payload)

    def test_from_dict_rejects_malformed_iso_timestamps(self):
        for key, bad in (("target_time_iso", "not-a-date"), ("created_at_iso", "2026-99-99T99:99:99")):
            payload = make_schedule().to_dict()
            payload[key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                ActiveSchedule.from_dict(payload)

    def test_from_dict_defaults_for_optional_keys(self):
        payload = make_schedule().to_dict()
        for key in ("mode", "status", "grace_period_granted", "original_target_iso", "worker_pid", "error_message"):
            del payload[key]
        restored = ActiveSchedule.from_dict(payload)
        self.assertEqual(restored.mode, ScheduleMode.RELATIVE)
        self.assertEqual(restored.status, ScheduleStatus.ARMED)
        self.assertFalse(restored.grace_period_granted)
        self.assertIsNone(restored.worker_pid)


if __name__ == "__main__":
    unittest.main()
