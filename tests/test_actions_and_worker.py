"""Consolidated tests for Windows power actions, registry, and background worker lifecycle."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from src.smart_power import worker as worker_module
from src.smart_power.actions import registry, windows_ops
from src.smart_power.actions.base import ActionResult
from src.smart_power.actions.windows_ops import (
    LOCK_ACTION, RESTART_ACTION, SHUTDOWN_ACTION, SLEEP_ACTION,
    abort_command, restart_command, shutdown_command,
)
from src.smart_power.core import storage
from src.smart_power.core.models import PowerActionType, ScheduleStatus
from tests.helpers import IsolatedStateTestCase, ROOT, make_schedule

EXE = windows_ops.SHUTDOWN_EXE
ARGS = ["--schedule-id", "test-schedule", "--action", "shutdown", "--target", "2026-01-01T00:00:00"]
OK = ActionResult(True, "ok")
BLOCKED = ActionResult(False, "blocked by windows", blocked=True)
DENIED = ActionResult(False, "Access is denied", blocked=False)


def completed(returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


class FakeAction:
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


class ActionsAndRegistryTests(unittest.TestCase):
    def test_commands_are_safe_argument_lists_and_registry_matches_contract(self):
        self.assertTrue(os.path.isabs(EXE) and os.path.basename(EXE).lower() == "shutdown.exe")
        self.assertEqual(shutdown_command(False), [EXE, "/s", "/t", "0"])
        self.assertEqual(shutdown_command(True), [EXE, "/s", "/f", "/t", "0"])
        self.assertEqual(restart_command(False), [EXE, "/r", "/t", "0"])
        self.assertEqual(restart_command(True), [EXE, "/r", "/f", "/t", "0"])
        self.assertEqual(abort_command(), [EXE, "/a"])

        actions = registry.all_actions()
        self.assertEqual([a.action_id for a in actions], ["shutdown", "restart", "sleep", "lock"])
        self.assertEqual({a.action_id: a.is_destructive for a in actions},
                         {"shutdown": True, "restart": True, "sleep": False, "lock": False})
        self.assertEqual({a.action_id for a in actions}, {t.value for t in PowerActionType})
        for action in actions:
            self.assertTrue(action.display_name.isascii() and action.description.isascii())
            self.assertEqual(action.is_supported()[0], True)
            self.assertTrue(callable(action.execute) and callable(action.abort))
        with self.assertRaises(KeyError):
            registry.get("hibernate")

    def test_dry_run_isolation_makes_zero_os_or_privilege_calls(self):
        with mock.patch.object(windows_ops.subprocess, "run") as run, \
                mock.patch.object(windows_ops, "_enable_shutdown_privilege") as priv, \
                mock.patch("ctypes.windll", create=True) as windll:
            for action in registry.all_actions():
                for force in (False, True):
                    res = action.execute(force=force, dry_run=True)
                    self.assertTrue(res.success and res.message.startswith("DRY RUN"))
                self.assertTrue(action.abort(dry_run=True).success)
            with mock.patch.dict(os.environ, {"SMART_POWER_DRY_RUN": "1"}):
                self.assertIn("/s /f /t 0", SHUTDOWN_ACTION.execute(force=True).message)
                self.assertIn("/a", SHUTDOWN_ACTION.abort().message)
            run.assert_not_called()
            priv.assert_not_called()
            windll.assert_not_called()

        for val in ("", "0", "true", "yes"):
            with mock.patch.dict(os.environ, {"SMART_POWER_DRY_RUN": val}):
                self.assertFalse(windows_ops.dry_run_enabled())
        self.assertTrue(windows_ops.dry_run_enabled(True))

    @mock.patch.dict(os.environ, {"SMART_POWER_DRY_RUN": ""})
    def test_shutdown_restart_and_native_lock_sleep_translation(self):
        with mock.patch.object(windows_ops, "_enable_shutdown_privilege"), \
                mock.patch.object(windows_ops.subprocess, "run", return_value=completed(0)) as run:
            res = SHUTDOWN_ACTION.execute(force=False)
            self.assertTrue(res.success and not res.blocked)
            self.assertEqual(run.call_args.args[0], shutdown_command(False))
            self.assertFalse(run.call_args.kwargs.get("shell", False))
            if os.name == "nt":
                self.assertEqual(run.call_args.kwargs.get("creationflags"), subprocess.CREATE_NO_WINDOW)
            RESTART_ACTION.execute(force=True)
            self.assertEqual(run.call_args.args[0], restart_command(True))
            self.assertTrue(SHUTDOWN_ACTION.abort().success)
            self.assertEqual(run.call_args.args[0], abort_command())

        for msg in ("This app is preventing shutdown", "unsaved documents", "The operation did not complete"):
            with mock.patch.object(windows_ops, "_enable_shutdown_privilege"), \
                    mock.patch.object(windows_ops.subprocess, "run", return_value=completed(1, stderr=msg)):
                res = SHUTDOWN_ACTION.execute()
                self.assertFalse(res.success)
                self.assertTrue(res.blocked)

        with mock.patch.object(windows_ops, "_enable_shutdown_privilege"), \
                mock.patch.object(windows_ops.subprocess, "run", return_value=completed(5, stderr="Access is denied")):
            res = SHUTDOWN_ACTION.execute()
            self.assertFalse(res.success or res.blocked)
            self.assertIn("Access is denied", res.message)

        with mock.patch.object(windows_ops, "_enable_shutdown_privilege"), \
                mock.patch.object(windows_ops.subprocess, "run", return_value=completed(1314)):
            self.assertIn("1314", SHUTDOWN_ACTION.execute().message)

        for exc, frag in ((FileNotFoundError("nope"), "not found"),
                          (subprocess.TimeoutExpired("shutdown", 30), "timed out"),
                          (PermissionError("denied"), "failed to start")):
            with mock.patch.object(windows_ops, "_enable_shutdown_privilege"), \
                    mock.patch.object(windows_ops.subprocess, "run", side_effect=exc):
                res = SHUTDOWN_ACTION.execute()
                self.assertFalse(res.success)
                self.assertIn(frag, res.message)

        with mock.patch("ctypes.windll", create=True) as windll:
            windll.user32.LockWorkStation.return_value = 1
            self.assertTrue(LOCK_ACTION.execute().success)
            windll.user32.LockWorkStation.return_value = 0
            self.assertFalse(LOCK_ACTION.execute().success)
            windll.user32.LockWorkStation.side_effect = OSError("boom")
            self.assertIn("boom", LOCK_ACTION.execute().message)

            windll.powrprof.SetSuspendState.return_value = 1
            self.assertTrue(SLEEP_ACTION.execute().success)
            args = windll.powrprof.SetSuspendState.call_args.args
            self.assertEqual((args[0], args[2]), (False, False))
            windll.powrprof.SetSuspendState.return_value = 0
            self.assertFalse(SLEEP_ACTION.execute().success)
            self.assertTrue(LOCK_ACTION.abort().success and SLEEP_ACTION.abort().success)


class WorkerFlowTests(IsolatedStateTestCase):
    def setUp(self):
        super().setUp()
        os.environ["SMART_POWER_DRY_RUN"] = ""
        real_sleep = worker_module.time.sleep
        self.fake_sleep = mock.patch.object(worker_module.time, "sleep")
        self.sleep = self.fake_sleep.start()
        self.sleep.side_effect = lambda s: real_sleep(min(s, 0.05))
        self.addCleanup(self.fake_sleep.stop)

    def run_worker(self, action, argv=ARGS):
        with mock.patch.object(worker_module.registry, "get", return_value=action):
            return worker_module.worker_main(argv)

    def test_startup_pid_wait_cancel_corrupt_and_args(self):
        self.assertEqual(worker_module.GRACE_SECONDS, 120.0)
        self.assertEqual(worker_module._parse_args(ARGS).mode, "relative")
        for missing in ("--schedule-id", "--action", "--target"):
            argv = list(ARGS)
            idx = argv.index(missing)
            del argv[idx:idx + 2]
            with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
                worker_module._parse_args(argv)

        action = FakeAction(OK)
        self.assertEqual(self.run_worker(action), 2)
        storage.save_state(make_schedule(schedule_id="other"))
        self.assertEqual(self.run_worker(action), 2)

        for status in (ScheduleStatus.CANCELLED, ScheduleStatus.COMPLETED, ScheduleStatus.FAILED,
                       ScheduleStatus.EXPIRED_SLEEP):
            storage.save_state(make_schedule(status=status, pid=1))
            self.assertEqual(self.run_worker(action), 0)
            self.assertEqual(storage.load_state().worker_pid, os.getpid())
        self.assertEqual(action.calls, [])

        # Bounded sleeps + cancellation + corrupt state during wait prevent execution.
        storage.save_state(make_schedule(seconds_from_now=3600))
        sleeps = []
        def stop_after_three(s):
            sleeps.append(s)
            if len(sleeps) == 3:
                storage.clear_state()
        self.sleep.side_effect = stop_after_three
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual(len(sleeps), 3)
        self.assertTrue(all(0 < s <= worker_module.POLL_SECONDS for s in sleeps))

        storage.save_state(make_schedule(seconds_from_now=60))
        self.sleep.side_effect = lambda _: self.state_path.write_text("{broken", encoding="utf-8")
        self.assertEqual(self.run_worker(action), 0)
        self.assertEqual(action.calls, [])

    def test_overdue_wake_and_non_destructive_execution(self):
        for action_type in PowerActionType:
            storage.save_state(make_schedule(action=action_type, seconds_from_now=-120))
            action = FakeAction(OK, destructive=action_type in (PowerActionType.SHUTDOWN, PowerActionType.RESTART))
            self.assertEqual(self.run_worker(action), 3)
            self.assertEqual(action.calls, [])
            self.assertEqual(storage.load_state().status, ScheduleStatus.EXPIRED_SLEEP)

        # Overdue wake during grace period still aborts instead of running a forced retry.
        storage.save_state(make_schedule(
            status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True, seconds_from_now=-120,
        ))
        grace_overdue = FakeAction(OK)
        self.assertEqual(self.run_worker(grace_overdue), 3)
        self.assertEqual(grace_overdue.calls, [])
        self.assertEqual(storage.load_state().status, ScheduleStatus.EXPIRED_SLEEP)

        storage.save_state(make_schedule(action=PowerActionType.LOCK, seconds_from_now=-10))
        self.assertEqual(self.run_worker(FakeAction(OK, destructive=False)), 0)
        self.assertEqual(storage.load_state().status, ScheduleStatus.COMPLETED)

        storage.save_state(make_schedule(action=PowerActionType.LOCK))
        denied = FakeAction(DENIED, destructive=False)
        self.assertEqual(self.run_worker(denied), 4)
        self.assertEqual(len(denied.calls), 1)
        self.assertEqual(storage.load_state().status, ScheduleStatus.FAILED)

    def test_grace_period_forced_retry_cancel_and_dry_run_failure(self):
        with mock.patch.object(worker_module, "GRACE_SECONDS", 2.0):
            # Unblocked shutdown completes without grace.
            storage.save_state(make_schedule())
            a_ok = FakeAction(OK)
            self.assertEqual(self.run_worker(a_ok), 0)
            self.assertEqual([c["force"] for c in a_ok.calls], [False])

            # Blocked restart gets grace -> forced retry -> completed.
            storage.save_state(make_schedule(action=PowerActionType.RESTART))
            orig_target = storage.load_state().target_datetime
            a_blk = FakeAction(BLOCKED, OK)
            self.assertEqual(self.run_worker(a_blk), 0)
            self.assertEqual([c["force"] for c in a_blk.calls], [False, True])
            grace_state = a_blk.state_at_call[1]
            self.assertEqual(grace_state.status, ScheduleStatus.GRACE_PERIOD)
            self.assertEqual(grace_state.target_datetime, orig_target + timedelta(seconds=2))
            self.assertEqual(storage.load_state().status, ScheduleStatus.COMPLETED)

            # Non-blocking failure gets cause-specific grace; double failure records FAILED + logs.
            storage.save_state(make_schedule())
            a_den = FakeAction(DENIED, DENIED)
            self.assertEqual(self.run_worker(a_den), 5)
            self.assertIn("Access is denied", a_den.state_at_call[1].error_message or "")
            self.assertEqual(storage.load_state().status, ScheduleStatus.FAILED)
            self.assertIn("Access is denied", self.log_path.read_text(encoding="utf-8"))

            # Already-granted grace goes straight to force; cancel during grace aborts forced run.
            storage.save_state(make_schedule(status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True))
            a_res = FakeAction(OK)
            self.assertEqual(self.run_worker(a_res), 0)
            self.assertEqual([c["force"] for c in a_res.calls], [True])

            storage.save_state(make_schedule())
            a_can = FakeAction(BLOCKED, OK)
            self.sleep.side_effect = lambda _: storage.clear_state()
            self.assertEqual(self.run_worker(a_can), 0)
            self.assertEqual([c["force"] for c in a_can.calls], [False])

            # Dry-run forwards dry_run=True and still honors mocked failure grace.
            os.environ["SMART_POWER_DRY_RUN"] = "1"
            self.sleep.side_effect = lambda _: None
            storage.save_state(make_schedule())
            a_dry = FakeAction(DENIED, OK)
            self.assertEqual(self.run_worker(a_dry), 0)
            self.assertEqual(a_dry.calls, [{"force": False, "dry_run": True}, {"force": True, "dry_run": True}])

    def test_crash_boundary_and_real_detached_dry_run_worker(self):
        storage.save_state(make_schedule(action=PowerActionType.LOCK))
        self.assertEqual(self.run_worker(FakeAction(RuntimeError("boom"), destructive=False)), 1)
        state = storage.load_state()
        self.assertEqual(state.status, ScheduleStatus.FAILED)
        self.assertIn("boom", state.error_message or "")
        self.assertIn("Traceback", self.log_path.read_text(encoding="utf-8"))

        bad_payload = {**make_schedule().to_dict(), "action": "hibernate"}
        self.state_path.write_text(json.dumps(bad_payload), encoding="utf-8")
        self.assertEqual(worker_module.worker_main(ARGS), 2)

        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, LOCALAPPDATA=tmp, SMART_POWER_DRY_RUN="1", PYTHONPATH=str(ROOT / "src"))
            state_file = Path(tmp) / "SmartPower" / "state.json"
            schedule = make_schedule(action=PowerActionType.LOCK, schedule_id="e2e")
            storage.save_state(schedule, state_file)
            res = subprocess.run(
                [sys.executable, "-m", "smart_power.worker", "--schedule-id", "e2e",
                 "--action", "lock", "--target", schedule.target_time_iso],
                cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            final = storage.load_state(state_file)
            self.assertEqual(final.status, ScheduleStatus.COMPLETED)
            self.assertNotEqual(final.worker_pid, os.getpid())


if __name__ == "__main__":
    unittest.main()
