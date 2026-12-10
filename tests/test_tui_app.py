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

    def test_escape_from_action_menu_returns_to_time_input_then_main_menu(self):
        self.script(ENTER, "5", ENTER, ESC, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])
        self.assertFalse(self.state_path.exists())

    def test_step_by_step_back_from_review_to_main_menu(self):
        self.fake_worker()
        self.script(ENTER, "5", ENTER, ENTER, ESC, ESC, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])
        self.assertFalse(self.state_path.exists())
        self.popen.assert_not_called()

    def test_inline_invalid_time_stays_editable_in_place(self):
        self.fake_worker()
        # Type '0', press Enter (invalid -> stays with '0'), append '5' -> '05' (5 min), continue to arm.
        self.script(ENTER, "0", ENTER, "5", ENTER, ENTER, ENTER, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn("at least 1 minute", self.text)
        state = storage.load_state()
        self.assertIsNotNone(state)
        self.assertEqual(state.status, ScheduleStatus.ARMED)


class TimeInputTests(AppTestCase):
    def test_relative_valid_input_arms_expected_duration(self):
        self.fake_worker()
        self.script(ENTER, "2", "5", ENTER, ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        target = storage.load_state().target_datetime
        self.assertAlmostEqual((target - before).total_seconds(), 1500, delta=3)

    def test_invalid_relative_input_shows_english_error_then_can_cancel(self):
        self.script(ENTER, "0", ENTER, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn("at least 1 minute", self.text)
        self.assertNotIn("Traceback", self.text)
        self.assertFalse(self.state_path.exists())

    def test_garbage_exact_input_shows_error(self):
        self.script(DOWN, ENTER, "a", "b", ENTER, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn("valid time", self.text)
        self.assertFalse(self.state_path.exists())

    def test_backspace_edits_input(self):
        self.fake_worker()
        self.script(ENTER, "9", "9", "\x08", "5", ENTER, ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        self.assertAlmostEqual((storage.load_state().target_datetime - before).total_seconds(), 95 * 60, delta=3)

    def test_input_length_is_capped(self):
        self.script(ENTER, *(["1"] * 40), ENTER, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertFalse(self.state_path.exists())

    def test_exact_time_rollover_is_announced_as_tomorrow_at_time(self):
        self.fake_worker()
        self.script(DOWN, ENTER, "0", "0", ":", "0", "0", ENTER, "x", ENTER, ENTER, "q")
        self.assertEqual(self.app.run(), 0)
        target = storage.load_state().target_datetime
        self.assertEqual((target.hour, target.minute), (0, 0))
        self.assertGreater(target, datetime.now())
        self.assertIn("Tomorrow at 12:00 AM", self.text)


class TimingAccuracyAndCountdownTests(AppTestCase):
    def test_relative_duration_is_anchored_only_at_final_confirmation(self):
        clock = [datetime(2026, 12, 9, 16, 0, 0)]

        def advance_60s():
            clock[0] = datetime(2026, 12, 9, 16, 1, 0)

        class FakeDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        self.fake_worker()
        # Enter 25m at 16:00:00, pause 60s before choosing action & confirming at 16:01:00.
        self.script(ENTER, "2", "5", ENTER, advance_60s, ENTER, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDateTime), \
                mock.patch.object(app_module.timing, "datetime", FakeDateTime):
            self.assertEqual(self.app.run(), 0)
        self.assertIn("25 minutes", self.text)
        state = storage.load_state()
        self.assertEqual(state.target_datetime, datetime(2026, 12, 9, 16, 26, 0))
        self.assertEqual(state.created_datetime, datetime(2026, 12, 9, 16, 1, 0))

    def test_exact_time_expiring_on_review_rolls_to_tomorrow_and_requires_second_confirm(self):
        clock = [datetime(2026, 12, 9, 16, 0, 30)]

        def expire_clock():
            clock[0] = datetime(2026, 12, 9, 16, 1, 10)

        class FakeDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        self.fake_worker()
        # Exact 16:01 -> Action Select -> Review -> clock passes 16:01 -> Enter (rolls over, NOT armed yet) -> Enter (arms for tomorrow) -> Q
        self.script(DOWN, ENTER, "1", "6", ":", "0", "1", ENTER, ENTER, expire_clock, ENTER, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDateTime), \
                mock.patch.object(app_module.timing, "datetime", FakeDateTime):
            self.assertEqual(self.app.run(), 0)
        self.assertIn("Tomorrow at 04:01 PM", self.text)
        self.assertEqual(self.popen.call_count, 1)
        state = storage.load_state()
        self.assertEqual(state.target_datetime, datetime(2026, 12, 10, 16, 1, 0))

    def test_active_countdown_uses_manual_refresh_and_redraws_only_on_second_change(self):
        base = datetime(2026, 12, 9, 16, 0, 0)
        ticks = [
            base,
            base + timedelta(milliseconds=80),
            base + timedelta(milliseconds=160),
            base + timedelta(seconds=1, milliseconds=10),
            base + timedelta(seconds=2, milliseconds=10),
            base + timedelta(seconds=3, milliseconds=10),
        ]
        idx = {"i": 0}

        class StepDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                val = ticks[min(idx["i"], len(ticks) - 1)]
                return val

        def step_and_noop():
            idx["i"] += 1

        schedule = make_schedule(action=PowerActionType.LOCK, pid=self.live_pid())
        schedule.target_time_iso = (base + timedelta(seconds=5)).isoformat(timespec="seconds")
        storage.save_state(schedule)

        updates = []
        live_kwargs = {}

        class SpyLive:
            def __init__(self, renderable, **kwargs):
                live_kwargs.update(kwargs)
                updates.append((renderable, True))

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def update(self, renderable, *, refresh=False):
                updates.append((renderable, refresh))

            def stop(self):
                pass

        self.script(step_and_noop, step_and_noop, step_and_noop, step_and_noop, step_and_noop, "q")
        with mock.patch.object(app_module, "Live", SpyLive), \
                mock.patch.object(app_module, "datetime", StepDateTime):
            self.assertEqual(self.app.run(), 0)
        self.assertIs(live_kwargs.get("auto_refresh"), False)
        # Initial render (5s) + 3 whole-second transitions (4s, 3s, 2s) -> 4 renders total, never duplicate 5s polls.
        self.assertEqual(len(updates), 4)
        self.assertTrue(all(refresh for _, refresh in updates))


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
        self.fake_worker()
        self.script(ENTER, "5", ENTER, UP, ENTER, ENTER, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(storage.load_state().action, PowerActionType.LOCK)

    def test_nothing_is_armed_before_confirmation(self):
        self.fake_worker()
        self.script(ENTER, "5", ENTER, ENTER, "n", ESC, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertFalse(self.state_path.exists())
        self.popen.assert_not_called()

    def test_escape_on_review_goes_back_instead_of_quitting(self):
        self.fake_worker()
        self.script(ENTER, "5", ENTER, ENTER, ESC, DOWN, ENTER, ENTER, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [], "app quit on Esc instead of returning to action selection")
        self.assertEqual(storage.load_state().action, PowerActionType.RESTART)

    def test_double_enter_on_confirmation_spawns_one_worker_and_does_not_cancel(self):
        self.fake_worker()
        self.script(ENTER, "5", ENTER, ENTER, ENTER, ENTER, ENTER, "q")
        self.app.run()
        self.assertEqual(self.popen.call_count, 1)
        self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)

    def test_confirmation_refused_when_a_schedule_is_already_live(self):
        # FR-007/FR-008: a second window must block duplicate schedules and offer Edit/Cancel/View.
        other_pid = self.live_pid()

        def arm_from_window_a():
            storage.save_state(make_schedule(seconds_from_now=600, pid=other_pid, schedule_id="first"))

        self.fake_worker()
        # Window B starts idle, enters 5m + Lock, Window A arms right before Confirm, Window B presses Enter -> Conflict -> V -> Q.
        self.script(ENTER, "5", ENTER, UP, ENTER, arm_from_window_a, ENTER, "v", "q")
        self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertEqual(storage.load_state().schedule_id, "first")
        self.assertIn("ACTIVE SCHEDULE EXISTS", self.text)

    def test_conflict_allows_cancelling_existing_schedule(self):
        other_pid = self.live_pid()

        def arm_from_window_a():
            storage.save_state(make_schedule(seconds_from_now=600, pid=other_pid, schedule_id="first"))

        self.fake_worker()
        self.script(ENTER, "5", ENTER, ENTER, arm_from_window_a, ENTER, "c", "y", "x", "q")
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertFalse(self.state_path.exists())


class SpawnWorkerTests(AppTestCase):
    def test_command_environment_and_hidden_spawn_flags(self):
        self.fake_worker(pid=4321)
        schedule = make_schedule(action=PowerActionType.RESTART, schedule_id="sp-1", seconds_from_now=300)
        storage.save_state(schedule)
        self.app.spawn_worker(schedule)
        args, kwargs = self.popen.call_args
        cmd = args[0]
        self.assertEqual(cmd[1:3], ["-m", "smart_power.worker"])
        for flag, value in (("--schedule-id", "sp-1"), ("--action", "restart"),
                            ("--target", schedule.target_time_iso), ("--mode", "relative")):
            self.assertEqual(cmd[cmd.index(flag) + 1], value)
        src_dir = os.path.join(str(app_module._project_root()), "src")
        self.assertTrue(kwargs["env"]["PYTHONPATH"].startswith(src_dir))
        self.assertEqual(kwargs["cwd"], str(app_module._project_root()))
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stdout"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)
        self.assertTrue(kwargs["close_fds"])
        if os.name == "nt":
            flags = kwargs["creationflags"]
            self.assertTrue(flags & subprocess.CREATE_NO_WINDOW)
            self.assertTrue(flags & subprocess.CREATE_NEW_PROCESS_GROUP)
            self.assertFalse(flags & subprocess.DETACHED_PROCESS)
        self.assertEqual(storage.load_state().worker_pid, 4321)

    def test_prefers_pythonw_when_present_and_falls_back_to_sys_executable(self):
        self.fake_worker(pid=4321)
        schedule = make_schedule(schedule_id="sp-pyw", seconds_from_now=300)
        storage.save_state(schedule)
        if os.name == "nt":
            with mock.patch.object(app_module.Path, "exists", return_value=True):
                self.app.spawn_worker(schedule)
            self.assertTrue(self.popen.call_args.args[0][0].lower().endswith("pythonw.exe"))
            with mock.patch.object(app_module.Path, "exists", return_value=False):
                self.app.spawn_worker(schedule)
            self.assertEqual(self.popen.call_args.args[0][0], sys.executable)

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
        self.assertEqual(self.app.run(), 0)
        self.assertIn("Lock Session", self.text)
        self.assertNotIn("Schedule with relative duration", self.text)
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

    def test_failed_schedule_from_previous_worker_is_reported_on_reopen_then_opens_main_menu(self):
        storage.save_state(make_schedule(
            pid=dead_pid(),
            status=ScheduleStatus.FAILED,
            error_message="Background worker stopped unexpectedly: disk fault",
        ))
        self.script("x", "q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn("disk fault", self.text)
        self.assertIn("Log file:", self.text)
        self.assertIn("Schedule with relative duration", self.text)
        self.assertFalse(self.state_path.exists())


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

    def test_cancel_requires_second_confirmation_and_returns_to_main_menu(self):
        pid, run, result = self.run_cancel_script("c", "y", "x", "q")
        self.assertEqual(result, 0)
        self.assertEqual(self._keys, [])
        self.assertFalse(self.state_path.exists())
        self.assertIn("cancelled successfully", self.text.lower())
        self.assertIn("Schedule with relative duration", self.text)
        killed = [call.args[0] for call in run.call_args_list]
        self.assertTrue(any(str(pid) in cmd and "taskkill" in cmd[0].lower() for cmd in killed), killed)
        if os.name == "nt":
            taskkill_calls = [c for c in run.call_args_list if "taskkill" in c.args[0][0].lower()]
            self.assertEqual(taskkill_calls[0].kwargs.get("creationflags"), subprocess.CREATE_NO_WINDOW)

    def test_cancel_sends_os_abort_for_shutdown(self):
        with mock.patch.object(registry.get("shutdown"), "abort") as abort:
            self.run_cancel_script("c", "y", "x", "q")
        abort.assert_called_once()

    def test_escape_opens_the_same_confirmation(self):
        _, _, result = self.run_cancel_script(ESC, ENTER, "x", "q")
        self.assertEqual(result, 0)
        self.assertFalse(self.state_path.exists())

    def test_declining_keeps_schedule_and_worker(self):
        for decline in ("n", ESC, "x"):
            with self.subTest(decline=decline):
                storage.clear_state()
                _, run, _ = self.run_cancel_script("c", decline, "q")
                self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)
                run.assert_not_called()
                self.assertIn("Cancel the scheduled shutdown", self.text)

    def test_repeated_cancel_declines_do_not_recurse(self):
        keys = []
        for _ in range(30):
            keys.extend(["c", "n"])
        keys.append("q")
        _, run, result = self.run_cancel_script(*keys)
        self.assertEqual(result, 0)
        self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)
        run.assert_not_called()

    def test_accidental_keys_never_cancel(self):
        _, run, _ = self.run_cancel_script("y", ENTER, "n", UP, " ", "q")
        self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)
        run.assert_not_called()

    def test_q_hides_window_but_keeps_schedule(self):
        _, run, result = self.run_cancel_script("q")
        self.assertEqual(result, 0)
        self.assertTrue(self.state_path.exists())
        run.assert_not_called()


class EditFlowTests(AppTestCase):
    def test_edit_change_time_can_switch_from_relative_to_exact_and_replaces_schedule(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, mode=ScheduleMode.RELATIVE,
                                 seconds_from_now=600, pid=old_pid, schedule_id="orig-1")
        storage.save_state(original)
        self.fake_worker(pid=os.getpid())
        # E -> Change time (0) -> Exact clock time (1) -> 23:59 -> Enter -> Confirm (Enter) -> Q
        self.script("e", ENTER, DOWN, ENTER, "2", "3", ":", "5", "9", ENTER, ENTER, "q")
        with mock.patch.object(app_module.subprocess, "run") as run:
            self.assertEqual(self.app.run(), 0)
        updated = storage.load_state()
        self.assertNotEqual(updated.schedule_id, "orig-1")
        self.assertEqual(updated.action, PowerActionType.LOCK)
        self.assertEqual(updated.mode, ScheduleMode.EXACT)
        self.assertEqual((updated.target_datetime.hour, updated.target_datetime.minute), (23, 59))
        self.assertEqual(self.popen.call_count, 1)
        killed = [call.args[0] for call in run.call_args_list]
        self.assertTrue(any(str(old_pid) in cmd for cmd in killed), killed)

    def test_edit_change_action_keeps_target_time(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.SHUTDOWN, mode=ScheduleMode.RELATIVE,
                                 seconds_from_now=600, pid=old_pid, schedule_id="orig-2")
        storage.save_state(original)
        self.fake_worker(pid=os.getpid())
        # E -> Change power action (1) -> Sleep (index 2) -> Confirm (Enter) -> Q
        self.script("e", DOWN, ENTER, DOWN, DOWN, ENTER, ENTER, "q")
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        updated = storage.load_state()
        self.assertNotEqual(updated.schedule_id, "orig-2")
        self.assertEqual(updated.action, PowerActionType.SLEEP)
        self.assertEqual(updated.target_time_iso, original.target_time_iso)

    def test_aborting_edit_leaves_original_schedule_untouched(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, seconds_from_now=600, pid=old_pid, schedule_id="keep-1")
        storage.save_state(original)
        self.fake_worker()
        # E -> Change power action -> Select Restart -> Review -> Esc -> Esc -> Esc -> Q
        self.script("e", DOWN, ENTER, DOWN, ENTER, ESC, ESC, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        kept = storage.load_state()
        self.assertEqual(kept.schedule_id, "keep-1")
        self.assertEqual(kept.action, PowerActionType.LOCK)

    def test_original_schedule_finishing_mid_edit_aborts_edit_and_returns_to_main_menu(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, seconds_from_now=600, pid=old_pid, schedule_id="orig-exp")
        storage.save_state(original)

        def finish_original():
            s = storage.load_state()
            s.status = ScheduleStatus.COMPLETED
            storage.save_state(s)

        self.fake_worker()
        # Enter Edit -> Change power action -> Review -> original finishes while on Review -> auto-returns to Main Menu -> Q
        self.script("e", DOWN, ENTER, DOWN, ENTER, finish_original, "q")
        self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertFalse(self.state_path.exists())
        self.assertIn("Schedule with relative duration", self.text)

    def test_original_schedule_finishing_at_confirm_blocks_stale_edit(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, seconds_from_now=600, pid=old_pid, schedule_id="orig-cfm")
        storage.save_state(original)

        self.fake_worker()
        # Enter Edit -> Change power action -> Review -> on Confirm key, original already finished -> aborts to Main Menu -> Q
        def confirm_after_finish(timeout=0.1):
            if not self._keys:
                raise ScriptEnded()
            item = self._keys.pop(0)
            if item == "FINISH_AND_ENTER":
                s = storage.load_state()
                s.status = ScheduleStatus.COMPLETED
                storage.save_state(s)
                return ENTER
            return item

        self._keys = ["e", DOWN, ENTER, DOWN, ENTER, "FINISH_AND_ENTER", "q"]
        with mock.patch.object(app_module, "_read_key", side_effect=confirm_after_finish):
            self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertFalse(self.state_path.exists())
        self.assertIn("Schedule with relative duration", self.text)

    def test_backing_out_of_change_time_then_choosing_change_action_preserves_target_time(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, mode=ScheduleMode.RELATIVE,
                                 seconds_from_now=600, pid=old_pid, schedule_id="orig-sw-1")
        storage.save_state(original)
        self.fake_worker(pid=os.getpid())
        # E -> Change time -> Relative -> Esc -> Esc -> Change power action -> Restart -> Confirm -> Q
        self.script("e", ENTER, ENTER, ESC, ESC, DOWN, ENTER, DOWN, ENTER, ENTER, "q")
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        updated = storage.load_state()
        self.assertNotEqual(updated.schedule_id, "orig-sw-1")
        self.assertEqual(updated.action, PowerActionType.RESTART)
        self.assertEqual(updated.target_time_iso, original.target_time_iso)
        self.assertEqual(self.popen.call_count, 1)
        self.assertNotIn("0 seconds", self.text)

    def test_backing_out_of_change_action_then_choosing_change_time_preserves_original_action(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, mode=ScheduleMode.RELATIVE,
                                 seconds_from_now=600, pid=old_pid, schedule_id="orig-sw-2")
        storage.save_state(original)
        self.fake_worker(pid=os.getpid())
        # E -> Change power action -> Shutdown (Review) -> Esc -> Esc -> Change time -> Relative -> 10 -> Confirm -> Q
        self.script("e", DOWN, ENTER, ENTER, ESC, ESC, UP, ENTER, ENTER, "1", "0", ENTER, ENTER, "q")
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        updated = storage.load_state()
        self.assertNotEqual(updated.schedule_id, "orig-sw-2")
        self.assertEqual(updated.action, PowerActionType.LOCK)
        self.assertEqual(self.popen.call_count, 1)

    def test_edit_action_at_zero_while_original_still_live_returns_to_active_not_main_menu(self):
        clock = [datetime(2026, 12, 10, 16, 0, 50)]

        def advance_past_target():
            clock[0] = datetime(2026, 12, 10, 16, 1, 5)

        class FakeDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, mode=ScheduleMode.RELATIVE,
                                 pid=old_pid, schedule_id="orig-live-zero")
        original.target_time_iso = datetime(2026, 12, 10, 16, 1, 0).isoformat(timespec="seconds")
        original.created_at_iso = datetime(2026, 12, 10, 15, 55, 0).isoformat(timespec="seconds")
        storage.save_state(original)
        self.fake_worker()
        # E -> Change power action -> Sleep -> Review -> clock passes target while original stays ARMED -> Enter -> back to ACTIVE -> Q
        self.script("e", DOWN, ENTER, DOWN, DOWN, ENTER, advance_past_target, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDateTime):
            self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        kept = storage.load_state()
        self.assertEqual(kept.schedule_id, "orig-live-zero")
        self.assertEqual(kept.action, PowerActionType.LOCK)
        self.assertNotIn("Schedule with relative duration", self.text)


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

    def test_overdue_wakeup_is_reported_and_returns_to_main_menu(self):
        message = "Cancelled because the system woke up after the scheduled time."
        self.assertEqual(self.start("", self.finish_with(ScheduleStatus.EXPIRED_SLEEP, message), "x", "q"), 0)
        self.assertIn(message, self.text)
        self.assertIn("Schedule with relative duration", self.text)
        self.assertFalse(self.state_path.exists())

    def test_failure_message_is_shown_with_log_path_and_returns_to_main_menu(self):
        self.assertEqual(self.start(self.finish_with(ScheduleStatus.FAILED, "Shutdown failed: Access is denied."), "x", "q"), 0)
        self.assertIn("Access is denied", self.text)
        self.assertIn("Log file:", self.text)
        self.assertIn("Schedule with relative duration", self.text)
        self.assertFalse(self.state_path.exists())

    def test_completed_schedule_is_cleaned_up_and_returns_to_main_menu(self):
        self.assertEqual(self.start(self.finish_with(ScheduleStatus.COMPLETED), "x", "q"), 0)
        self.assertIn("completed", self.text.lower())
        self.assertIn("Schedule with relative duration", self.text)
        self.assertFalse(self.state_path.exists())

    def test_external_cancellation_is_noticed_and_returns_to_main_menu(self):
        self.assertEqual(self.start(storage.clear_state, "x", "q"), 0)
        self.assertIn("no active schedule", self.text.lower())
        self.assertIn("Schedule with relative duration", self.text)

    def test_other_schedule_replacing_ours_ends_the_view(self):
        replace = lambda: storage.save_state(make_schedule(schedule_id="different", seconds_from_now=600))
        self.assertEqual(self.start(replace, "x", "q"), 0)
        self.assertIn("no active schedule", self.text.lower())


class CrashSafetyTests(AppTestCase):
    def test_unexpected_error_is_reported_without_traceback_and_returns_1(self):
        self.script("x")
        with mock.patch.object(app_module.storage, "prune_stale_state", side_effect=RuntimeError("kaput")):
            self.assertEqual(self.app.run(), 1)
        self.assertIn("kaput", self.text)
        self.assertIn("Log file:", self.text)
        self.assertNotIn("Traceback", self.text)

    def test_keyboard_interrupt_exits_quietly(self):
        with mock.patch.object(app_module.storage, "prune_stale_state", side_effect=KeyboardInterrupt):
            self.assertEqual(self.app.run(), 0)

    def test_worker_crash_during_cancel_does_not_crash_the_tui(self):
        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script("c", "y", "x", "q")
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

    def test_ctrl_c_byte_raises_keyboard_interrupt(self):
        with self.assertRaises(KeyboardInterrupt):
            self.read("\x03")


if __name__ == "__main__":
    unittest.main()
