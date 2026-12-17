"""Consolidated core tests: models, timing, atomic storage, PID liveness, and logging."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from src.smart_power.core import logging_utils, storage, timing
from src.smart_power.core.models import ActiveSchedule, PowerActionType, ScheduleMode, ScheduleStatus
from tests.helpers import IsolatedStateTestCase, ROOT, dead_pid, make_schedule


class ModelTests(unittest.TestCase):
    def test_round_trip_schema_enums_and_is_live(self):
        original = make_schedule(
            action=PowerActionType.RESTART, seconds_from_now=300, pid=4242,
            grace_period_granted=True, original_target_iso="2026-01-01T10:00:00", error_message="x",
        )
        self.assertEqual(ActiveSchedule.from_dict(original.to_dict()), original)
        payload = make_schedule().to_dict()
        self.assertEqual(set(payload), {
            "version", "schedule_id", "action", "mode", "target_time_iso", "created_at_iso",
            "status", "grace_period_granted", "original_target_iso", "worker_pid", "error_message",
        })
        self.assertEqual(payload["version"], 1)
        self.assertEqual({a.value for a in PowerActionType}, {"shutdown", "restart", "sleep", "lock"})
        self.assertEqual(
            {s.value for s in ScheduleStatus},
            {"armed", "grace_period", "completed", "cancelled", "expired_sleep", "failed"},
        )
        self.assertEqual({m.value for m in ScheduleMode}, {"relative", "exact"})
        for status in ScheduleStatus:
            with self.subTest(status=status):
                self.assertEqual(make_schedule(status=status).is_live,
                                 status in (ScheduleStatus.ARMED, ScheduleStatus.GRACE_PERIOD))

    def test_remaining_seconds_and_from_dict_validation_and_defaults(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        sched = make_schedule()
        sched.target_time_iso = (now + timedelta(seconds=90)).isoformat()
        self.assertEqual(sched.remaining_seconds(now), 90)
        self.assertEqual(sched.remaining_seconds(now + timedelta(seconds=100)), -10)

        base = make_schedule().to_dict()
        for missing in ("schedule_id", "action", "target_time_iso", "created_at_iso"):
            broken = dict(base)
            del broken[missing]
            with self.subTest(missing=missing), self.assertRaises(KeyError):
                ActiveSchedule.from_dict(broken)
        for key, bad in (("action", "hibernate"), ("status", "bogus"), ("mode", "weekly"),
                         ("target_time_iso", "not-a-date"), ("created_at_iso", "2026-99-99T99:99:99")):
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                ActiveSchedule.from_dict({**base, key: bad})
        minimal = {k: base[k] for k in ("schedule_id", "action", "target_time_iso", "created_at_iso")}
        restored = ActiveSchedule.from_dict(minimal)
        self.assertEqual((restored.mode, restored.status, restored.grace_period_granted, restored.worker_pid),
                         (ScheduleMode.RELATIVE, ScheduleStatus.ARMED, False, None))


class TimingTests(unittest.TestCase):
    NOW = datetime(2026, 12, 8, 16, 0, 30)

    def test_relative_duration_valid_boundaries_and_rejections(self):
        valid = [("1", 60), ("1m", 60), ("25", 1500), ("25m", 1500), ("25M", 1500),
                 ("2h", 7200), ("2H", 7200), ("1.5h", 5400), ("  30 m  ", 1800),
                 ("24h", 86400), ("1440", 86400)]
        for text, expected in valid:
            with self.subTest(valid=text):
                ok, msg, val = timing.parse_relative_duration(text)
                self.assertTrue(ok, msg)
                self.assertEqual((val, msg), (expected, ""))
        invalid = ("0", "0m", "0.99m", "59s", "24.01h", "1441", "-5", "-1h",
                   "abc", "", "   ", "1h30m", "5 minutes", "1,5h", "m", "h5", None)
        for text in invalid:
            with self.subTest(invalid=text):
                ok, msg, val = timing.parse_relative_duration(text)
                self.assertFalse(ok)
                self.assertIsNone(val)
                self.assertTrue(msg)
        self.assertIn("at least 1 minute", timing.parse_relative_duration("0")[1])
        self.assertIn("24 hours", timing.parse_relative_duration("25h")[1])
        self.assertIn("25m", timing.parse_relative_duration("x")[1])

    def test_exact_time_rollover_12h_24h_and_invalid(self):
        cases = [
            ("17:30", self.NOW, "", datetime(2026, 12, 8, 17, 30)),
            ("14:00", self.NOW, "Tomorrow", datetime(2026, 12, 9, 14, 0)),
            ("16:00", self.NOW, "Tomorrow", datetime(2026, 12, 9, 16, 0)),
            ("16:00", datetime(2026, 12, 8, 16, 0, 0), "Tomorrow", datetime(2026, 12, 9, 16, 0)),
            ("01:15", datetime(2026, 12, 8, 22, 30), "Tomorrow", datetime(2026, 12, 9, 1, 15)),
            ("06:00", datetime(2026, 12, 31, 23, 0), "Tomorrow", datetime(2027, 1, 1, 6, 0)),
        ]
        for text, now, extra, expected in cases:
            with self.subTest(case=text):
                ok, tag, target = timing.parse_exact_time(text, now)
                self.assertTrue(ok)
                self.assertEqual((tag, target), (extra, expected))

        midnight = datetime(2026, 12, 8, 0, 0, 1)
        hm_cases = {
            "3:30 PM": (15, 30), "3:30pm": (15, 30), "3 PM": (15, 0), "3:30 P.M.": (15, 30),
            "12:00 AM": (0, 0), "12:00 PM": (12, 0), "12 AM": (0, 0), "11:59 PM": (23, 59),
            "9:05 am": (9, 5), "00:00": (0, 0), "23:59": (23, 59), "0:05": (0, 5),
        }
        for text, hm in hm_cases.items():
            with self.subTest(hm=text):
                ok, _, target = timing.parse_exact_time(text, midnight)
                self.assertTrue(ok)
                self.assertEqual((target.hour, target.minute, target.second), (*hm, 0))

        for bad in ("24:00", "25:00", "12:60", "13 PM", "0 PM", "abc", "", "  ", "15", "15:3a", "3:30 XM", "15:30:10", None):
            with self.subTest(bad=bad):
                ok, msg, target = timing.parse_exact_time(bad, self.NOW)
                self.assertFalse(ok)
                self.assertIsNone(target)
                self.assertTrue(msg)

        ok, _, default_target = timing.parse_exact_time("23:59")
        self.assertTrue(ok)
        self.assertGreater(default_target, datetime.now())

    def test_wall_clock_overdue_and_formatting(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        self.assertEqual(timing.target_from_duration(90, now), datetime(2026, 1, 1, 12, 1, 30))
        self.assertEqual(timing.remaining_seconds(now + timedelta(seconds=10), now), 10)
        self.assertEqual(timing.remaining_seconds(now - timedelta(seconds=10), now), -10)
        self.assertFalse(timing.is_overdue(now - timedelta(seconds=15), now))
        self.assertTrue(timing.is_overdue(now - timedelta(seconds=16), now))
        self.assertTrue(timing.is_overdue(now - timedelta(seconds=5), now, threshold=1))
        self.assertFalse(timing.is_overdue(now - timedelta(seconds=5), now, threshold=10))

        for secs, text in ((-5.0, "00:00:00"), (0.0, "00:00:00"), (0.2, "00:00:01"),
                           (59.9, "00:01:00"), (1499.1, "00:25:00"), (3661, "01:01:01"), (86400, "24:00:00")):
            self.assertEqual(timing.format_countdown(secs), text)
        self.assertEqual(timing.format_duration(3661), "1 hour 1 minute 1 second")
        self.assertEqual(timing.format_duration(7322), "2 hours 2 minutes 2 seconds")
        self.assertEqual(timing.format_duration(0), "0 seconds")
        self.assertEqual(timing.format_target(datetime(2026, 12, 8, 15, 30)), "Tuesday, December 08, 2026 at 03:30 PM")
        self.assertEqual(timing.format_clock_time(datetime(2026, 12, 8, 0, 0)), "12:00 AM")


class StorageAndLivenessTests(IsolatedStateTestCase):
    def test_atomic_persistence_overwrite_failure_and_clear(self):
        self.assertIsNone(storage.load_state())
        sched = make_schedule(schedule_id="one")
        storage.save_state(sched)
        self.assertEqual(storage.load_state(), sched)
        storage.save_state(make_schedule(schedule_id="two"))
        self.assertEqual(storage.load_state().schedule_id, "two")
        self.assertEqual([p.name for p in self.state_path.parent.iterdir()], ["state.json"])

        nested = self.state_path.parent / "a" / "b" / "state.json"
        storage.save_state(sched, nested)
        self.assertEqual(storage.load_state(nested), sched)

        with mock.patch.object(storage.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                storage.save_state(make_schedule(schedule_id="lost"))
        self.assertEqual(storage.load_state().schedule_id, "two")
        storage.clear_state()
        self.assertFalse(self.state_path.exists())
        storage.clear_state()

    def test_corrupt_utf8_iso_and_permission_retry_recovery(self):
        good = make_schedule().to_dict()
        bad_payloads = [
            "", "   \n", '{"schedule_id": "x"', "\x00\x01", "[1,2]", "null", "{}",
            json.dumps({**good, "action": "hibernate"}),
            json.dumps({**good, "status": "bogus"}),
            json.dumps({**good, "target_time_iso": "not-a-date"}),
            json.dumps({**good, "created_at_iso": "bad-date"}),
        ]
        for content in bad_payloads:
            with self.subTest(content=content[:24]):
                self.state_path.write_text(content, encoding="utf-8")
                self.assertIsNone(storage.load_state())
        self.state_path.write_bytes(b"\xff\xfe\xfa not utf8")
        self.assertIsNone(storage.load_state())

        sched = make_schedule(schedule_id="retry-ok")
        storage.save_state(sched)
        raw = self.state_path.read_text(encoding="utf-8")
        attempts = {"n": 0}

        def flaky_read(self_path, encoding="utf-8"):
            attempts["n"] += 1
            if attempts["n"] < 3:
                raise PermissionError("transient lock")
            return raw

        with mock.patch.object(Path, "read_text", flaky_read):
            self.assertEqual(storage.load_state(), sched)
        self.assertEqual(attempts["n"], 3)
        with mock.patch.object(Path, "read_text", side_effect=PermissionError("locked")):
            self.assertIsNone(storage.load_state())

    def test_pid_liveness_and_prune_stale(self):
        self.assertTrue(storage.process_is_running(os.getpid()))
        self.assertFalse(storage.process_is_running(dead_pid()))
        for pid in (None, 0, -1, "abc", 4294967295):
            self.assertFalse(storage.process_is_running(pid))

        # Fresh interpreter verifies Win32 ctypes.wintypes 64-bit HANDLE import without side effects.
        code = (
            "import subprocess, sys, time\n"
            f"sys.path.insert(0, {str(ROOT)!r})\n"
            "from src.smart_power.core import storage\n"
            "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
            "time.sleep(0.4)\n"
            "alive = storage.process_is_running(child.pid)\n"
            "child.kill(); child.wait()\n"
            "dead = storage.process_is_running(child.pid)\n"
            "sys.exit(0 if (alive and not dead) else 7)\n"
        )
        res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        self.assertIsNone(storage.prune_stale_state())
        storage.save_state(make_schedule(status=ScheduleStatus.ARMED))
        self.assertIsNotNone(storage.prune_stale_state())
        for status in (ScheduleStatus.ARMED, ScheduleStatus.GRACE_PERIOD):
            storage.save_state(make_schedule(status=status, pid=dead_pid()))
            self.assertIsNone(storage.prune_stale_state())
        sched_no_pid = make_schedule()
        sched_no_pid.worker_pid = None
        storage.save_state(sched_no_pid)
        self.assertIsNone(storage.prune_stale_state())
        for status in (ScheduleStatus.COMPLETED, ScheduleStatus.FAILED, ScheduleStatus.EXPIRED_SLEEP):
            storage.save_state(make_schedule(status=status, pid=dead_pid(), error_message="why"))
            self.assertEqual(storage.prune_stale_state().status, status)


class PathsAndLoggingTests(unittest.TestCase):
    def test_default_state_and_log_paths_formatting_exception_and_rotation(self):
        self.assertEqual((logging_utils.MAX_LOG_BYTES, logging_utils.BACKUP_COUNT), (512 * 1024, 2))
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\t\AppData\Local"}):
            self.assertEqual(storage.default_state_path(),
                             Path(r"C:\Users\t\AppData\Local") / "SmartPower" / "state.json")
            self.assertEqual(logging_utils.default_log_path(),
                             Path(r"C:\Users\t\AppData\Local") / "SmartPower" / "smart_power.log")
        env_no_local = {k: v for k, v in os.environ.items() if k != "LOCALAPPDATA"}
        with mock.patch.dict(os.environ, env_no_local, clear=True):
            self.assertEqual(storage.default_state_path(), Path.home() / ".smartpower" / "state.json")
            self.assertEqual(logging_utils.default_log_path(), Path.home() / ".smartpower" / "smart_power.log")

        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "nested" / "smart_power.log"
            logging_utils.log_error("worker", "Access is denied.", path=log_file)
            try:
                raise RuntimeError("boom")
            except RuntimeError as exc:
                logging_utils.log_exception("worker", exc, path=log_file)
            text = log_file.read_text(encoding="utf-8")
            for frag in ("[ERROR]", "[worker]", "Access is denied.", "boom", "Traceback"):
                self.assertIn(frag, text)

            rot_file = Path(tmp) / "rot.log"
            with mock.patch.object(logging_utils, "MAX_LOG_BYTES", 256):
                for idx in range(25):
                    logging_utils.log_error("test", f"entry-{idx} " + ("x" * 60), path=rot_file)
            self.assertTrue((Path(tmp) / "rot.log.1").exists())
            self.assertTrue((Path(tmp) / "rot.log.2").exists())
            self.assertFalse((Path(tmp) / "rot.log.3").exists())


if __name__ == "__main__":
    unittest.main()
