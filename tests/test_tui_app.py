"""tui.app: scripted-keyboard flows for FR-001, FR-004, FR-005, FR-007, FR-008, FR-009."""
import io
import os
import subprocess
import sys
import time
import unittest
from datetime import datetime, timedelta
from unittest import mock

from rich.console import Console

from src.smart_power.actions import registry
from src.smart_power.core import storage
from src.smart_power.core.models import PowerActionType, ScheduleMode, ScheduleStatus
from src.smart_power.tui import app as app_module
from tests.helpers import IsolatedStateTestCase, dead_pid, make_schedule

ENTER, ESC, UP, DOWN = "ENTER", "ESC", "UP", "DOWN"


class ScriptEnded(BaseException):
    """Raised when the app asks for more keys than the script holds (passes through `except Exception`)."""


class AppTestCase(IsolatedStateTestCase):
    def setUp(self):
        super().setUp()
        self.output = io.StringIO()
        self.app = app_module.SmartPowerApp(Console(file=self.output, width=100, force_terminal=False,
                                                    color_system=None))
        self.children = []
        self.addCleanup(self._kill_children)

    def _kill_children(self):
        for child in self.children:
            child.kill()
            child.wait()

    def live_pid(self):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        self.children.append(child)
        time.sleep(0.4)
        return child.pid

    def script(self, *keys):
        self._keys = list(keys)

        def reader(timeout=0.1):
            if not self._keys:
                raise ScriptEnded()
            item = self._keys.pop(0)
            if callable(item):
                item()
                return ""
            return item

        patcher = mock.patch.object(app_module, "_read_key", side_effect=reader)
        patcher.start()
        self.addCleanup(patcher.stop)
        return self

    def fake_worker(self, pid=None):
        popen = mock.patch.object(app_module.subprocess, "Popen",
                                  return_value=mock.Mock(pid=pid or os.getpid()))
        self.popen = popen.start()
        self.addCleanup(popen.stop)

    @property
    def text(self):
        return self.output.getvalue()


class WizardNavigationTests(AppTestCase):
    def test_escape_and_q_quit_main_menu(self):
        for key in (ESC, "q", "Q"):
            with self.subTest(key=key):
                self.script(key)
                self.assertEqual(self.app.run(), 0)

    def test_exit_option_quits(self):
        self.script(DOWN, DOWN, ENTER)
        self.assertEqual(self.app.run(), 0)

    def test_menu_wraps_both_directions(self):
        self.script(UP, ENTER)
        self.assertEqual(self.app.run(), 0)

    def test_escape_from_time_input_returns_to_menu(self):
        self.script(ENTER, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])

    def test_escape_from_action_menu_returns_to_menu_not_exit(self):
        self.script(ENTER, "5", ENTER, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])
        self.assertFalse(self.state_path.exists())


class TimeInputTests(AppTestCase):
    def test_relative_valid_input_returns_target(self):
        self.script("2", "5", ENTER)
        before = datetime.now()
        target = self.app._ask_time(0)
        self.assertAlmostEqual((target - before).total_seconds(), 1500, delta=3)

    def test_invalid_relative_input_shows_english_error_then_can_cancel(self):
        self.script("0", ENTER, ESC)
        self.assertIsNone(self.app._ask_time(0))
        self.assertIn("at least 1 minute", self.text)
        self.assertNotIn("Traceback", self.text)

    def test_garbage_exact_input_shows_error(self):
        self.script("a", "b", ENTER, ESC)
        self.assertIsNone(self.app._ask_time(1))
        self.assertIn("valid time", self.text)

    def test_backspace_edits_input(self):
        self.script("9", "9", "\x08", "5", ENTER)
        before = datetime.now()
        self.assertAlmostEqual((self.app._ask_time(0) - before).total_seconds(), 95 * 60, delta=3)

    def test_input_length_is_capped(self):
        self.script(*(["1"] * 40), ENTER, ESC)
        self.assertIsNone(self.app._ask_time(0))

    def test_exact_time_rollover_is_announced_as_tomorrow_at_time(self):
        self.script("0", "0", ":", "0", "0", ENTER, "x")
        target = self.app._ask_time(1)
        self.assertEqual((target.hour, target.minute), (0, 0))
        self.assertGreater(target, datetime.now())
        self.assertIn("tomorrow at", self.text.lower())


class ArmingFlowTests(AppTestCase):
    def test_full_relative_flow_arms_and_persists_state(self):
        self.fake_worker()
        self.script(ENTER, "5", ENTER, ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        state = storage.load_state()
        self.assertEqual(state.status, ScheduleStatus.ARMED)
        self.assertEqual(state.action, PowerActionType.SHUTDOWN)
        self.assertEqual(state.mode, ScheduleMode.RELATIVE)
        self.assertAlmostEqual((state.target_datetime - before).total_seconds(), 300, delta=5)
        self.assertEqual(state.worker_pid, os.getpid())
        self.assertEqual(self.popen.call_count, 1)

    def test_full_exact_flow_with_lock_action(self):
        self.fake_worker()
        self.script(DOWN, ENTER, "2", "3", ":", "5", "9", ENTER, DOWN, DOWN, DOWN, ENTER, "y", "q")
        self.assertEqual(self.app.run(), 0)
        state = storage.load_state()
        self.assertEqual(state.action, PowerActionType.LOCK)
        self.assertEqual(state.mode, ScheduleMode.EXACT)
        self.assertEqual((state.target_datetime.hour, state.target_datetime.minute), (23, 59))

    def test_action_menu_wraps_upward_to_last_action(self):
        self.script(UP, ENTER)
        self.assertIs(self.app._ask_action(), registry.get("lock"))

    def test_nothing_is_armed_before_confirmation(self):
        self.fake_worker()
        self.script(ENTER, "5", ENTER, ENTER, "n")
        self.assertEqual(self.app.run(), 0)
        self.assertFalse(self.state_path.exists())
        self.popen.assert_not_called()

    def test_escape_on_review_goes_back_instead_of_quitting(self):
        self.fake_worker()
        self.script(ENTER, "5", ENTER, ENTER, ESC, "q")
        self.app.run()
        self.assertEqual(self._keys, [], "app quit on Esc instead of returning to the previous step")

    def test_double_enter_on_confirmation_spawns_one_worker_and_does_not_cancel(self):
        self.fake_worker()
        self.script(ENTER, "5", ENTER, ENTER, ENTER, ENTER, ENTER, "q")
        self.app.run()
        self.assertEqual(self.popen.call_count, 1)
        self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)

    def test_confirmation_refused_when_a_schedule_is_already_live(self):
        # FR-004: only one active schedule; a second window must not overwrite it or start another worker.
        first = make_schedule(seconds_from_now=600, pid=self.live_pid(), schedule_id="first")
        storage.save_state(first)
        self.fake_worker()
        self.script(ENTER, "q")
        self.app._confirm_and_arm(registry.get("lock"), datetime.now() + timedelta(minutes=5), ScheduleMode.RELATIVE)
        self.popen.assert_not_called()
        self.assertEqual(storage.load_state().schedule_id, "first")


class SpawnWorkerTests(AppTestCase):
    def test_command_environment_and_detach_flags(self):
        self.fake_worker(pid=4321)
        schedule = make_schedule(action=PowerActionType.RESTART, schedule_id="sp-1", seconds_from_now=300)
        storage.save_state(schedule)
        self.app.spawn_worker(schedule)
        args, kwargs = self.popen.call_args
        cmd = args[0]
        self.assertEqual(cmd[0], sys.executable)
        self.assertEqual(cmd[1:3], ["-m", "smart_power.worker"])
        for flag, value in (("--schedule-id", "sp-1"), ("--action", "restart"),
                            ("--target", schedule.target_time_iso), ("--mode", "relative")):
            self.assertEqual(cmd[cmd.index(flag) + 1], value)
        src_dir = os.path.join(str(app_module._project_root()), "src")
        self.assertTrue(kwargs["env"]["PYTHONPATH"].startswith(src_dir))
        self.assertEqual(kwargs["cwd"], str(app_module._project_root()))
        if os.name == "nt":
            flags = kwargs["creationflags"]
            self.assertTrue(flags & subprocess.DETACHED_PROCESS)
            self.assertTrue(flags & subprocess.CREATE_NO_WINDOW)
        self.assertEqual(storage.load_state().worker_pid, 4321)

    def test_existing_pythonpath_is_preserved(self):
        self.fake_worker()
        with mock.patch.dict(os.environ, {"PYTHONPATH": r"C:\custom"}):
            schedule = make_schedule()
            storage.save_state(schedule)
            self.app.spawn_worker(schedule)
        self.assertTrue(self.popen.call_args.kwargs["env"]["PYTHONPATH"].endswith(r"C:\custom"))

    def test_start_failure_clears_state_and_reports_in_english(self):
        with mock.patch.object(app_module.subprocess, "Popen", side_effect=OSError("no python")):
            self.script("x")
            schedule = make_schedule()
            storage.save_state(schedule)
            self.app.spawn_worker(schedule)
        self.assertFalse(self.state_path.exists())
        self.assertIn("Could not start background worker", self.text)
        self.assertIn("no python", self.text)


class ReattachTests(AppTestCase):
    def test_live_schedule_skips_wizard_and_shows_countdown(self):
        storage.save_state(make_schedule(action=PowerActionType.LOCK, seconds_from_now=125, pid=self.live_pid()))
        self.script("q")
        with mock.patch.object(self.app, "wizard", side_effect=AssertionError("wizard shown")):
            self.assertEqual(self.app.run(), 0)
        self.assertIn("Lock Session", self.text)
        self.assertTrue(self.state_path.exists())

    def test_countdown_reflects_remaining_time_after_reopen(self):
        storage.save_state(make_schedule(action=PowerActionType.LOCK, seconds_from_now=125, pid=self.live_pid()))
        self.script("q")
        self.app.run()
        self.assertRegex(self.text, r"00:0[12]:\d\d")

    def test_stale_state_with_dead_worker_is_discarded_and_wizard_opens(self):
        storage.save_state(make_schedule(pid=dead_pid()))
        self.script("q")
        self.assertEqual(self.app.run(), 0)
        self.assertFalse(self.state_path.exists())
        self.assertIn("Schedule with relative duration", self.text)

    def test_grace_period_schedule_is_reattached_with_banner(self):
        storage.save_state(make_schedule(seconds_from_now=60, pid=self.live_pid(),
                                         status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True))
        self.script("q")
        self.app.run()
        self.assertIn("GRACE PERIOD", self.text)


class CancellationTests(AppTestCase):
    def arm_live(self, action=PowerActionType.SHUTDOWN):
        pid = self.live_pid()
        storage.save_state(make_schedule(action=action, seconds_from_now=600, pid=pid))
        return pid

    def run_cancel_script(self, *keys):
        pid = self.arm_live()
        self.script(*keys)
        with mock.patch.object(app_module.subprocess, "run") as run:
            result = self.app.run()
        return pid, run, result

    def test_cancel_requires_second_confirmation_and_cleans_up(self):
        pid, run, result = self.run_cancel_script("c", "y", "x")
        self.assertEqual(result, 0)
        self.assertFalse(self.state_path.exists())
        self.assertIn("cancelled successfully", self.text.lower())
        killed = [call.args[0] for call in run.call_args_list]
        self.assertTrue(any(str(pid) in cmd and "taskkill" in cmd[0].lower() for cmd in killed), killed)

    def test_cancel_sends_os_abort_for_shutdown(self):
        with mock.patch.object(registry.get("shutdown"), "abort") as abort:
            self.run_cancel_script("c", "y", "x")
        abort.assert_called_once()

    def test_escape_opens_the_same_confirmation(self):
        _, _, result = self.run_cancel_script(ESC, ENTER, "x")
        self.assertFalse(self.state_path.exists())

    def test_declining_keeps_schedule_and_worker(self):
        for decline in ("n", ESC, "x"):
            with self.subTest(decline=decline):
                storage.clear_state()
                _, run, _ = self.run_cancel_script("c", decline, "q")
                self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)
                run.assert_not_called()
                self.assertIn("Cancel the scheduled shutdown", self.text)

    def test_accidental_keys_never_cancel(self):
        _, run, _ = self.run_cancel_script("y", ENTER, "n", UP, " ", "q")
        self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)
        run.assert_not_called()

    def test_q_hides_window_but_keeps_schedule(self):
        _, run, result = self.run_cancel_script("q")
        self.assertEqual(result, 0)
        self.assertTrue(self.state_path.exists())
        run.assert_not_called()


class ScheduleEndTests(AppTestCase):
    def finish_with(self, status, message=None):
        def _finish():
            schedule = storage.load_state()
            schedule.status = status
            schedule.error_message = message
            storage.save_state(schedule)
        return _finish

    def start(self, *keys):
        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script(*keys)
        return self.app.run()

    def test_overdue_wakeup_is_reported_to_the_user(self):
        message = "Cancelled because the system woke up after the scheduled time."
        self.start("", self.finish_with(ScheduleStatus.EXPIRED_SLEEP, message), "x")
        self.assertIn(message, self.text)
        self.assertFalse(self.state_path.exists())

    def test_failure_message_is_shown(self):
        self.start(self.finish_with(ScheduleStatus.FAILED, "Shutdown failed: Access is denied."), "x")
        self.assertIn("Access is denied", self.text)
        self.assertFalse(self.state_path.exists())

    def test_completed_schedule_is_cleaned_up(self):
        self.start(self.finish_with(ScheduleStatus.COMPLETED), "x")
        self.assertIn("completed", self.text.lower())
        self.assertFalse(self.state_path.exists())

    def test_external_cancellation_is_noticed_and_reported(self):
        self.start(storage.clear_state, "x")
        self.assertIn("no active schedule", self.text.lower())

    def test_other_schedule_replacing_ours_ends_the_view(self):
        replace = lambda: storage.save_state(make_schedule(schedule_id="different", seconds_from_now=600))
        self.start(replace, "x")
        self.assertIn("no active schedule", self.text.lower())


class CrashSafetyTests(AppTestCase):
    def test_unexpected_error_is_reported_without_traceback_and_returns_1(self):
        self.script("x")
        with mock.patch.object(app_module.storage, "prune_stale_state", side_effect=RuntimeError("kaput")):
            self.assertEqual(self.app.run(), 1)
        self.assertIn("kaput", self.text)
        self.assertNotIn("Traceback", self.text)

    def test_keyboard_interrupt_exits_quietly(self):
        with mock.patch.object(app_module.storage, "prune_stale_state", side_effect=KeyboardInterrupt):
            self.assertEqual(self.app.run(), 0)

    def test_worker_crash_during_cancel_does_not_crash_the_tui(self):
        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script("c", "y", "x")
        with mock.patch.object(app_module.subprocess, "run", side_effect=OSError("taskkill missing")), \
                mock.patch.object(registry.get("shutdown"), "abort", side_effect=OSError("abort failed")):
            self.assertEqual(self.app.run(), 0)
        self.assertFalse(self.state_path.exists())


class ReadKeyTests(unittest.TestCase):
    def feed(self, *chars):
        queue = list(chars)
        fake = mock.Mock()
        fake.kbhit.side_effect = lambda: bool(queue)
        fake.getwch.side_effect = lambda: queue.pop(0)
        return fake

    def read(self, *chars):
        with mock.patch.object(app_module, "msvcrt", self.feed(*chars)):
            return app_module._read_key(timeout=0.3)

    def test_arrow_keys(self):
        for prefix in ("\xe0", "\x00"):
            for code, name in (("H", "UP"), ("P", "DOWN"), ("K", "LEFT"), ("M", "RIGHT")):
                with self.subTest(prefix=prefix, code=code):
                    self.assertEqual(self.read(prefix, code), name)

    def test_unknown_special_key_is_ignored(self):
        self.assertEqual(self.read("\xe0", "S"), "")

    def test_enter_escape_and_plain_characters(self):
        self.assertEqual(self.read("\r"), "ENTER")
        self.assertEqual(self.read("\n"), "ENTER")
        self.assertEqual(self.read("\x1b"), "ESC")
        self.assertEqual(self.read("a"), "a")
        self.assertEqual(self.read("\x08"), "\x08")

    def test_timeout_returns_empty_string(self):
        self.assertEqual(self.read(), "")


if __name__ == "__main__":
    unittest.main()
