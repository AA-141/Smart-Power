"""worker: wait loop, overdue abort, conditional grace period, forced execution (FR-009..FR-012)."""
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from src.smart_power import worker as worker_module
from src.smart_power.actions.base import ActionResult
from src.smart_power.core import storage
from src.smart_power.core.models import PowerActionType, ScheduleStatus
from tests.helpers import IsolatedStateTestCase, ROOT, make_schedule

ARGS = ["--schedule-id", "test-schedule", "--action", "shutdown", "--target", "2026-01-01T00:00:00"]
OK = ActionResult(True, "ok")
BLOCKED = ActionResult(False, "blocked by windows", blocked=True)
DENIED = ActionResult(False, "Access is denied", blocked=False)


class FakeAction:
    """Records every call together with the persisted state seen at that moment."""

    def __init__(self, *results, destructive=True):
        self.results = list(results)
        self.is_destructive = destructive
        self.calls = []
        self.state_at_call = []

    def execute(self, force=False, dry_run=False):
        self.calls.append({"force": force, "dry_run": dry_run})
        self.state_at_call.append(storage.load_state())
        result = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(result, Exception):
            raise result
        return result


class WorkerTestCase(IsolatedStateTestCase):
    def setUp(self):
        super().setUp()
        os.environ["SMART_POWER_DRY_RUN"] = ""
        real_sleep = worker_module.time.sleep
        self.fake_sleep = mock.patch.object(worker_module.time, "sleep")
        self.sleep = self.fake_sleep.start()
        self.sleep.side_effect = lambda seconds: real_sleep(min(seconds, 0.05))
        self.addCleanup(self.fake_sleep.stop)

    def run_worker(self, action, argv=ARGS):
        with mock.patch.object(worker_module.registry, "get", return_value=action):
            return worker_module.worker_main(argv)


class StartupAndWaitTests(WorkerTestCase):
    def test_exits_2_without_state_or_with_other_schedule_id(self):
        action = FakeAction(OK)
        self.assertEqual(self.run_worker(action), 2)
        storage.save_state(make_schedule(schedule_id="someone-else"))
        self.assertEqual(self.run_worker(action), 2)
        self.assertEqual(action.calls, [])

    def test_registers_its_own_pid(self):
        storage.save_state(make_schedule(status=ScheduleStatus.COMPLETED, pid=1))
        self.run_worker(FakeAction(OK))
        self.assertEqual(storage.load_state().worker_pid, os.getpid())

    def test_finished_schedule_exits_cleanly_without_acting(self):
        for status in (ScheduleStatus.CANCELLED, ScheduleStatus.COMPLETED, ScheduleStatus.FAILED,
                       ScheduleStatus.EXPIRED_SLEEP):
            with self.subTest(status=status):
                storage.save_state(make_schedule(status=status))
                action = FakeAction(OK)
                self.assertEqual(self.run_worker(action), 0)
                self.assertEqual(action.calls, [])

    def test_waits_with_bounded_non_zero_sleeps_until_target(self):
        storage.save_state(make_schedule(seconds_from_now=3600))
        calls = []

        def stop_after_three(seconds):
            calls.append(seconds)
            if len(calls) == 3:
                storage.clear_state()

        self.sleep.side_effect = stop_after_three
        action = FakeAction(OK)
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual(action.calls, [])
        self.assertEqual(len(calls), 3)
        self.assertTrue(all(0 < s <= worker_module.POLL_SECONDS for s in calls), calls)

    def test_cancellation_during_wait_prevents_execution(self):
        storage.save_state(make_schedule(seconds_from_now=60))

        def cancel(_):
            schedule = storage.load_state()
            schedule.status = ScheduleStatus.CANCELLED
            storage.save_state(schedule)

        self.sleep.side_effect = cancel
        action = FakeAction(OK)
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual(action.calls, [])
        self.assertEqual(storage.load_state().status, ScheduleStatus.CANCELLED)

    def test_corrupt_state_during_wait_stops_worker_without_acting(self):
        storage.save_state(make_schedule(seconds_from_now=60))
        self.sleep.side_effect = lambda _: self.state_path.write_text("{broken", encoding="utf-8")
        action = FakeAction(OK)
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual(action.calls, [])


class OverdueTests(WorkerTestCase):
    def test_overdue_wake_aborts_every_action_type(self):
        for action_type in PowerActionType:
            with self.subTest(action=action_type):
                storage.save_state(make_schedule(action=action_type, seconds_from_now=-120))
                action = FakeAction(OK, destructive=action_type in (PowerActionType.SHUTDOWN, PowerActionType.RESTART))
                self.assertEqual(self.run_worker(action), 3)
                self.assertEqual(action.calls, [])
                state = storage.load_state()
                self.assertEqual(state.status, ScheduleStatus.EXPIRED_SLEEP)
                self.assertIn("woke up", state.error_message)

    def test_slightly_late_trigger_is_still_executed(self):
        storage.save_state(make_schedule(action=PowerActionType.LOCK, seconds_from_now=-10))
        action = FakeAction(OK, destructive=False)
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual(len(action.calls), 1)

    def test_overdue_after_grace_extension_still_aborts(self):
        storage.save_state(make_schedule(seconds_from_now=-300, status=ScheduleStatus.GRACE_PERIOD,
                                         grace_period_granted=True))
        action = FakeAction(OK)
        self.assertEqual(self.run_worker(action), 3)
        self.assertEqual(action.calls, [])


class NonDestructiveTests(WorkerTestCase):
    def test_lock_and_sleep_run_once_without_force_or_grace(self):
        for action_type in (PowerActionType.LOCK, PowerActionType.SLEEP):
            with self.subTest(action=action_type):
                storage.save_state(make_schedule(action=action_type))
                action = FakeAction(OK, destructive=False)
                self.assertEqual(self.run_worker(action), 0)
                self.assertEqual([c["force"] for c in action.calls], [False])
                state = storage.load_state()
                self.assertEqual(state.status, ScheduleStatus.COMPLETED)
                self.assertFalse(state.grace_period_granted)
                self.assertIsNone(state.error_message)

    def test_failure_is_recorded_not_retried(self):
        storage.save_state(make_schedule(action=PowerActionType.LOCK))
        action = FakeAction(DENIED, destructive=False)
        self.assertEqual(self.run_worker(action), 4)
        self.assertEqual(len(action.calls), 1)
        state = storage.load_state()
        self.assertEqual(state.status, ScheduleStatus.FAILED)
        self.assertEqual(state.error_message, "Access is denied")


class GracePeriodTests(WorkerTestCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(worker_module, "GRACE_SECONDS", 2.0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_unblocked_shutdown_completes_immediately_without_grace(self):
        storage.save_state(make_schedule())
        action = FakeAction(OK)
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual([c["force"] for c in action.calls], [False])
        state = storage.load_state()
        self.assertEqual(state.status, ScheduleStatus.COMPLETED)
        self.assertFalse(state.grace_period_granted)
        self.assertIsNone(state.original_target_iso)

    def test_blocked_restart_gets_grace_then_forced_execution(self):
        storage.save_state(make_schedule(action=PowerActionType.RESTART))
        original_target = storage.load_state().target_datetime
        action = FakeAction(BLOCKED, OK)
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual([c["force"] for c in action.calls], [False, True])
        seen_at_force = action.state_at_call[1]
        self.assertEqual(seen_at_force.status, ScheduleStatus.GRACE_PERIOD)
        self.assertTrue(seen_at_force.grace_period_granted)
        self.assertEqual(seen_at_force.target_datetime, original_target + timedelta(seconds=2))
        self.assertEqual(datetime.fromisoformat(seen_at_force.original_target_iso), original_target)
        self.assertIn("grace period", seen_at_force.error_message.lower())
        final = storage.load_state()
        self.assertEqual(final.status, ScheduleStatus.COMPLETED)

    def test_forced_attempt_happens_only_after_grace_has_elapsed(self):
        storage.save_state(make_schedule())
        action = FakeAction(BLOCKED, OK)
        self.run_worker(action)
        forced_state = action.state_at_call[1]
        self.assertGreaterEqual(datetime.now() + timedelta(seconds=1), forced_state.target_datetime)

    def test_grace_is_granted_only_once(self):
        storage.save_state(make_schedule())
        action = FakeAction(BLOCKED, BLOCKED)
        self.assertEqual(self.run_worker(action), 5)
        self.assertEqual([c["force"] for c in action.calls], [False, True])
        self.assertEqual(storage.load_state().status, ScheduleStatus.FAILED)

    def test_forced_failure_is_recorded_and_logged(self):
        storage.save_state(make_schedule())
        action = FakeAction(BLOCKED, DENIED)
        self.assertEqual(self.run_worker(action), 5)
        state = storage.load_state()
        self.assertEqual(state.status, ScheduleStatus.FAILED)
        self.assertEqual(state.error_message, "Access is denied")
        self.assertTrue(self.log_path.exists())
        self.assertIn("Access is denied", self.log_path.read_text(encoding="utf-8"))

    def test_user_cancellation_during_grace_prevents_forced_run(self):
        storage.save_state(make_schedule())
        action = FakeAction(BLOCKED, OK)

        def cancel(_):
            storage.clear_state()

        self.sleep.side_effect = cancel
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual([c["force"] for c in action.calls], [False])

    def test_resuming_a_schedule_that_already_had_grace_goes_straight_to_force(self):
        storage.save_state(make_schedule(status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True))
        action = FakeAction(OK)
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual([c["force"] for c in action.calls], [True])

    def test_non_blocking_failure_enters_grace_with_cause_specific_message(self):
        storage.save_state(make_schedule())
        action = FakeAction(DENIED, OK)
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual([c["force"] for c in action.calls], [False, True])
        state_after_first = action.state_at_call[1]
        self.assertEqual(state_after_first.status, ScheduleStatus.GRACE_PERIOD)
        self.assertTrue(state_after_first.grace_period_granted)
        self.assertNotIn("Blocked by running applications", state_after_first.error_message or "")
        self.assertIn("Access is denied", state_after_first.error_message or "")
        self.assertIn("2-minute grace period", (state_after_first.error_message or "").lower())
        self.assertEqual(storage.load_state().status, ScheduleStatus.COMPLETED)

    def test_non_blocking_failure_stays_failed_if_forced_retry_also_fails(self):
        storage.save_state(make_schedule())
        action = FakeAction(DENIED, DENIED)
        self.assertEqual(self.run_worker(action), 5)
        self.assertEqual([c["force"] for c in action.calls], [False, True])
        final = storage.load_state()
        self.assertEqual(final.status, ScheduleStatus.FAILED)
        self.assertEqual(final.error_message, "Access is denied")
        self.assertTrue(self.log_path.exists())
        self.assertIn("Access is denied", self.log_path.read_text(encoding="utf-8"))

    def test_dry_run_completes_without_grace_and_flags_dry_run(self):
        os.environ["SMART_POWER_DRY_RUN"] = "1"
        storage.save_state(make_schedule())
        action = FakeAction(OK)
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual(action.calls, [{"force": False, "dry_run": True}])
        self.assertEqual(storage.load_state().status, ScheduleStatus.COMPLETED)

    def test_dry_run_respects_mocked_failure_and_grants_grace(self):
        os.environ["SMART_POWER_DRY_RUN"] = "1"
        storage.save_state(make_schedule())
        action = FakeAction(DENIED, OK)
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual(action.calls, [{"force": False, "dry_run": True}, {"force": True, "dry_run": True}])
        self.assertEqual(storage.load_state().status, ScheduleStatus.COMPLETED)


class CrashSafetyTests(WorkerTestCase):
    def test_exception_in_action_is_recorded_not_left_armed(self):
        # FR-003 / constitution V: no unhandled crash; a dead worker must log and mark FAILED.
        storage.save_state(make_schedule(action=PowerActionType.LOCK))
        action = FakeAction(RuntimeError("boom"), destructive=False)
        exit_code = self.run_worker(action)
        self.assertEqual(exit_code, 1)
        state = storage.load_state()
        self.assertFalse(state.is_live, f"schedule left live after crash: {state.status}")
        self.assertEqual(state.status, ScheduleStatus.FAILED)
        self.assertIn("Background worker stopped unexpectedly", state.error_message or "")
        self.assertIn("boom", state.error_message or "")
        self.assertTrue(self.log_path.exists())
        log_text = self.log_path.read_text(encoding="utf-8")
        self.assertIn("boom", log_text)
        self.assertIn("Traceback", log_text)

    def test_unknown_action_id_in_state_is_rejected_by_loader(self):
        payload = make_schedule().to_dict()
        payload["action"] = "hibernate"
        self.state_path.write_text(__import__("json").dumps(payload), encoding="utf-8")
        self.assertEqual(worker_module.worker_main(ARGS), 2)


class ArgumentTests(unittest.TestCase):
    def test_required_arguments(self):
        for missing in ("--schedule-id", "--action", "--target"):
            argv = list(ARGS)
            index = argv.index(missing)
            del argv[index:index + 2]
            with self.subTest(missing=missing), mock.patch("sys.stderr"), self.assertRaises(SystemExit):
                worker_module._parse_args(argv)

    def test_mode_defaults_to_relative(self):
        self.assertEqual(worker_module._parse_args(ARGS).mode, "relative")

    def test_grace_constant_matches_spec(self):
        self.assertEqual(worker_module.GRACE_SECONDS, 120.0)


class DetachedProcessTests(unittest.TestCase):
    def test_real_worker_process_executes_in_dry_run_and_records_completion(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, LOCALAPPDATA=tmp, SMART_POWER_DRY_RUN="1",
                       PYTHONPATH=str(ROOT / "src"))
            state_file = Path(tmp) / "SmartPower" / "state.json"
            schedule = make_schedule(action=PowerActionType.LOCK, schedule_id="e2e")
            storage.save_state(schedule, state_file)
            result = subprocess.run(
                [sys.executable, "-m", "smart_power.worker", "--schedule-id", "e2e", "--action", "lock",
                 "--target", schedule.target_time_iso],
                cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            final = storage.load_state(state_file)
            self.assertEqual(final.status, ScheduleStatus.COMPLETED)
            self.assertNotEqual(final.worker_pid, os.getpid())


if __name__ == "__main__":
    unittest.main()
