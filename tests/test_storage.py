"""core.storage: atomic persistence, corruption recovery, PID liveness (FR-008, FR-010)."""
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from src.smart_power.core import storage
from src.smart_power.core.models import ScheduleStatus
from tests.helpers import IsolatedStateTestCase, ROOT, dead_pid, make_schedule


class PersistenceTests(IsolatedStateTestCase):
    def test_round_trip_through_explicit_and_default_path(self):
        schedule = make_schedule()
        storage.save_state(schedule)
        self.assertEqual(storage.load_state(), schedule)
        other = self.state_path.parent / "other.json"
        storage.save_state(schedule, other)
        self.assertEqual(storage.load_state(other), schedule)

    def test_save_creates_missing_parent_directories(self):
        nested = self.state_path.parent / "a" / "b" / "state.json"
        storage.save_state(make_schedule(), nested)
        self.assertTrue(nested.exists())

    def test_save_overwrites_and_leaves_no_temp_files(self):
        storage.save_state(make_schedule(schedule_id="one"))
        storage.save_state(make_schedule(schedule_id="two"))
        self.assertEqual(storage.load_state().schedule_id, "two")
        self.assertEqual([p.name for p in self.state_path.parent.iterdir()], ["state.json"])

    def test_failed_write_keeps_previous_state_intact(self):
        storage.save_state(make_schedule(schedule_id="keep"))
        with mock.patch.object(storage.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                storage.save_state(make_schedule(schedule_id="lost"))
        self.assertEqual(storage.load_state().schedule_id, "keep")
        self.assertEqual([p.name for p in self.state_path.parent.iterdir()], ["state.json"])

    def test_saved_file_is_valid_json_with_schema_version(self):
        storage.save_state(make_schedule())
        payload = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["version"], 1)

    def test_missing_file_means_idle(self):
        self.assertIsNone(storage.load_state())

    def test_corrupt_inputs_fall_back_to_idle(self):
        good = make_schedule().to_dict()
        bad_payloads = {
            "empty": "",
            "whitespace": "   \n",
            "truncated": '{"schedule_id": "x", "act',
            "binary": "\x00\x01\x02",
            "list": "[1, 2, 3]",
            "string": '"hello"',
            "null": "null",
            "empty_object": "{}",
            "bad_action": json.dumps({**good, "action": "hibernate"}),
            "bad_status": json.dumps({**good, "status": "bogus"}),
            "bad_mode": json.dumps({**good, "mode": "weekly"}),
        }
        for name, content in bad_payloads.items():
            with self.subTest(case=name):
                self.state_path.write_text(content, encoding="utf-8")
                self.assertIsNone(storage.load_state())

    def test_invalid_utf8_does_not_crash(self):
        self.state_path.write_bytes(b"\xff\xfe\xfa not utf8")
        self.assertIsNone(storage.load_state())

    def test_transient_permission_error_retries_and_succeeds(self):
        schedule = make_schedule(schedule_id="retry-ok")
        storage.save_state(schedule)
        raw = self.state_path.read_text(encoding="utf-8")
        attempts = {"n": 0}

        def flaky_read(self_path, encoding="utf-8"):
            attempts["n"] += 1
            if attempts["n"] < 3:
                raise PermissionError("transient replace lock")
            return raw

        with mock.patch.object(Path, "read_text", flaky_read):
            loaded = storage.load_state()
        self.assertEqual(loaded, schedule)
        self.assertEqual(attempts["n"], 3)

    def test_persistent_permission_error_returns_none_cleanly(self):
        storage.save_state(make_schedule())
        with mock.patch.object(Path, "read_text", side_effect=PermissionError("locked")):
            self.assertIsNone(storage.load_state())

    def test_unparseable_iso_timestamps_return_none_safely(self):
        for field in ("target_time_iso", "created_at_iso"):
            with self.subTest(field=field):
                payload = {**make_schedule().to_dict(), field: "not-a-date"}
                self.state_path.write_text(json.dumps(payload), encoding="utf-8")
                self.assertIsNone(storage.load_state())

    def test_clear_state(self):
        storage.save_state(make_schedule())
        storage.clear_state()
        self.assertFalse(self.state_path.exists())
        storage.clear_state()


class DefaultPathTests(unittest.TestCase):
    def test_uses_localappdata(self):
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\x\AppData\Local"}):
            self.assertEqual(storage.default_state_path(),
                             Path(r"C:\Users\x\AppData\Local") / "SmartPower" / "state.json")

    def test_falls_back_to_home_directory(self):
        env = {k: v for k, v in os.environ.items() if k != "LOCALAPPDATA"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(storage.default_state_path(), Path.home() / ".smartpower" / "state.json")


class ProcessLivenessTests(unittest.TestCase):
    def test_current_process_is_running(self):
        self.assertTrue(storage.process_is_running(os.getpid()))

    def test_invalid_pids(self):
        for pid in (None, 0, -1, -42, "abc", "", 4294967295, 999999999):
            with self.subTest(pid=pid):
                self.assertFalse(storage.process_is_running(pid))

    def test_exited_process_is_not_running(self):
        self.assertFalse(storage.process_is_running(dead_pid()))

    def test_other_live_process_is_detected(self):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            time.sleep(0.5)
            self.assertTrue(storage.process_is_running(child.pid))
        finally:
            child.kill()
            child.wait()
        self.assertFalse(storage.process_is_running(child.pid))

    def test_live_check_works_in_fresh_interpreter(self):
        # Regression guard: the worker/TUI must not rely on another module having imported ctypes.wintypes.
        code = (
            "import subprocess, sys, time\n"
            f"sys.path.insert(0, {str(ROOT)!r})\n"
            "from src.smart_power.core import storage\n"
            "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
            "time.sleep(0.5)\n"
            "alive = storage.process_is_running(child.pid)\n"
            "child.kill(); child.wait()\n"
            "dead = storage.process_is_running(child.pid)\n"
            "sys.exit(0 if (alive and not dead) else 7)\n"
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class PruneStaleTests(IsolatedStateTestCase):
    def test_no_state_returns_none(self):
        self.assertIsNone(storage.prune_stale_state())

    def test_live_worker_keeps_schedule(self):
        storage.save_state(make_schedule(status=ScheduleStatus.ARMED))
        self.assertEqual(storage.prune_stale_state().schedule_id, "test-schedule")
        self.assertTrue(self.state_path.exists())

    def test_live_other_process_keeps_schedule(self):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            time.sleep(0.5)
            storage.save_state(make_schedule(pid=child.pid))
            self.assertIsNotNone(storage.prune_stale_state())
            self.assertTrue(self.state_path.exists())
        finally:
            child.kill()
            child.wait()

    def test_dead_worker_voids_armed_and_grace_schedules(self):
        for status in (ScheduleStatus.ARMED, ScheduleStatus.GRACE_PERIOD):
            with self.subTest(status=status):
                storage.save_state(make_schedule(status=status, pid=dead_pid()))
                self.assertIsNone(storage.prune_stale_state())
                self.assertFalse(self.state_path.exists())

    def test_missing_pid_voids_live_schedule(self):
        schedule = make_schedule()
        schedule.worker_pid = None
        storage.save_state(schedule)
        self.assertIsNone(storage.prune_stale_state())

    def test_finished_schedule_survives_even_with_dead_worker(self):
        for status in (ScheduleStatus.COMPLETED, ScheduleStatus.FAILED, ScheduleStatus.EXPIRED_SLEEP):
            with self.subTest(status=status):
                storage.save_state(make_schedule(status=status, pid=dead_pid(), error_message="why"))
                kept = storage.prune_stale_state()
                self.assertEqual(kept.status, status)
                self.assertEqual(kept.error_message, "why")


if __name__ == "__main__":
    unittest.main()
