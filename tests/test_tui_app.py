"""tui.app: v0.2.0 3-screen hub, animated Home countdown, and 0.1.1 behavioral invariants (T015, T018, T019)."""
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

ENTER, ESC, UP, DOWN, LEFT, RIGHT = "ENTER", "ESC", "UP", "DOWN", "LEFT", "RIGHT"
TAB, SPACE, SHIFT_TAB, BACKSPACE = "TAB", "SPACE", "SHIFT_TAB", "BACKSPACE"


class ScriptEnded(BaseException):
    """Raised when the app asks for more keys than the script holds."""


class AppTestCase(IsolatedStateTestCase):
    def setUp(self):
        super().setUp()
        self.output = io.StringIO()
        self.app = app_module.SmartPowerApp(
            Console(file=self.output, width=100, height=30, force_terminal=False, color_system=None),
            arming_cue_seconds=0.0,
        )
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
        popen = mock.patch.object(
            app_module.subprocess, "Popen", return_value=mock.Mock(pid=pid or os.getpid())
        )
        self.popen = popen.start()
        self.addCleanup(popen.stop)

    @property
    def text(self):
        return self.output.getvalue()


class HubNavigationTests(AppTestCase):
    def test_screen_enum_has_exact_six_v2_screens(self):
        expected = {"HOME", "SETUP", "REVIEW", "CONFLICT", "CONFIRM_CANCEL", "EXIT"}
        self.assertEqual({s.name for s in app_module.Screen}, expected)

    def test_idle_home_quits_on_q_esc_or_exit_item(self):
        for keys in ((ESC,), ("q",), ("Q",), (DOWN, ENTER), (UP, ENTER)):
            with self.subTest(keys=keys):
                self.script(*keys)
                self.assertEqual(self.app.run(), 0)
                self.assertFalse(self.state_path.exists())

    def test_idle_home_n_opens_setup_and_esc_returns_cleanly(self):
        self.fake_worker()
        self.script("n", ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])
        self.assertFalse(self.state_path.exists())
        self.popen.assert_not_called()

    def test_step_by_step_back_from_review_to_idle_home_spawns_zero_workers(self):
        self.fake_worker()
        # Home(N) -> Setup(Enter using default 15m) -> Review(Esc -> Setup) -> Setup(Esc -> Home) -> Home(Q)
        self.script("n", ENTER, ESC, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])
        self.assertFalse(self.state_path.exists())
        self.popen.assert_not_called()

    def test_inline_invalid_time_stays_editable_in_place(self):
        self.fake_worker()
        captured = []
        real_live = app_module.Live

        class CapturingLive(real_live):
            def __init__(self, renderable=None, **kwargs):
                if renderable is not None:
                    captured.append(renderable)
                super().__init__(renderable, **kwargs)

            def update(self, renderable, *, refresh=False):
                captured.append(renderable)
                super().update(renderable, refresh=refresh)

        # Home(N) -> type '0' (moves Quick -> Duration) -> Enter (invalid) -> type '5' ('05' = 5m) -> Enter -> Confirm -> Q
        self.script("n", "0", ENTER, "5", ENTER, ENTER, "q")
        before = datetime.now()
        with mock.patch.object(app_module, "Live", CapturingLive):
            self.assertEqual(self.app.run(), 0)
        buf = io.StringIO()
        tmp_console = Console(file=buf, width=100, height=30, force_terminal=False, color_system=None)
        for frame in captured:
            tmp_console.print(frame)
        self.assertIn("at least 1 minute", buf.getvalue())
        state = storage.load_state()
        self.assertIsNotNone(state)
        self.assertEqual(state.status, ScheduleStatus.ARMED)
        self.assertAlmostEqual((state.target_datetime - before).total_seconds(), 300, delta=5)


class DynamicTimeAndArmingTests(AppTestCase):
    def test_relative_quick_preset_arms_in_three_screens(self):
        self.fake_worker()
        # Home(N) -> Setup(RIGHT to 30m preset, Enter -> Review) -> Review(Enter -> Active Home) -> Q
        self.script("n", RIGHT, ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        state = storage.load_state()
        self.assertEqual(state.status, ScheduleStatus.ARMED)
        self.assertEqual(state.action, PowerActionType.SHUTDOWN)
        self.assertEqual(state.mode, ScheduleMode.RELATIVE)
        self.assertAlmostEqual((state.target_datetime - before).total_seconds(), 1800, delta=5)
        self.assertEqual(self.popen.call_count, 1)

    def test_relative_digit_from_quick_and_colon_duration_arms_exact_seconds(self):
        self.fake_worker()
        # Home(N) -> type 1:30 directly from Quick -> Enter -> Confirm -> Q
        self.script("n", "1", ":", "3", "0", ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        state = storage.load_state()
        self.assertAlmostEqual((state.target_datetime - before).total_seconds(), 5400, delta=5)

    def test_relative_unit_selector_hr_and_lock_action(self):
        self.fake_worker()
        # Home(N) -> type '2' -> RIGHT (selector) -> UP (hr) -> TAB (action list) -> UP (Lock) -> Enter -> Confirm -> Q
        self.script("n", "2", RIGHT, UP, TAB, UP, ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        state = storage.load_state()
        self.assertEqual(state.action, PowerActionType.LOCK)
        self.assertAlmostEqual((state.target_datetime - before).total_seconds(), 7200, delta=5)

    def test_exact_24h_flow_with_m_switch_and_lock_action(self):
        self.fake_worker()
        # Home(N) -> M (Exact, empty) -> type 23:59 -> TAB (skips dimmed selector -> Action) -> UP (Lock) -> Enter -> y -> Q
        self.script("n", "m", "2", "3", ":", "5", "9", TAB, UP, ENTER, "y", "q")
        self.assertEqual(self.app.run(), 0)
        state = storage.load_state()
        self.assertEqual(state.action, PowerActionType.LOCK)
        self.assertEqual(state.mode, ScheduleMode.EXACT)
        self.assertEqual((state.target_datetime.hour, state.target_datetime.minute), (23, 59))

    def test_backspace_edits_time_input(self):
        self.fake_worker()
        self.script("n", "9", "9", BACKSPACE, "5", ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        self.assertAlmostEqual((storage.load_state().target_datetime - before).total_seconds(), 95 * 60, delta=5)

    def test_double_enter_on_confirmation_spawns_one_worker_and_does_not_cancel(self):
        self.fake_worker()
        self.script("n", ENTER, ENTER, ENTER, ENTER, "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self.popen.call_count, 1)
        self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)

    def test_arming_cue_defaults_to_2s_and_supports_timeout_and_early_skip(self):
        self.assertEqual(app_module.SmartPowerApp(Console(file=io.StringIO())).arming_cue_seconds, 2.0)
        self.fake_worker()
        self.app.arming_cue_seconds = 2.0
        timeouts = []

        # Full 2s timeout ("" returned on Armed) -> transitions cleanly to Active Home -> Q
        keys_timeout = ["n", ENTER, ENTER, "", "q"]
        def reader_timeout(timeout=0.1):
            timeouts.append(timeout)
            if not keys_timeout:
                raise ScriptEnded()
            return keys_timeout.pop(0)

        with mock.patch.object(app_module, "_read_key", side_effect=reader_timeout):
            self.assertEqual(self.app.run(), 0)
        self.assertIn("SCHEDULE ARMED", self.text)
        self.assertIn(2.0, timeouts)

        # Early keypress ("x") skips Armed wait immediately and enters Active Home -> Q
        storage.clear_state()
        self.script("n", ENTER, ENTER, "x", "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])

        # Ctrl+C during Armed exits cleanly with code 0 without disturbing the armed schedule.
        storage.clear_state()
        def ctrl_c():
            raise KeyboardInterrupt
        self.script("n", ENTER, ENTER, ctrl_c)
        self.assertEqual(self.app.run(), 0)
        armed = storage.load_state()
        self.assertIsNotNone(armed)
        self.assertEqual(armed.status, ScheduleStatus.ARMED)

    def test_post_action_status_screens_wait_indefinitely_until_keypress_and_exit_cleanly_on_ctrl_c(self):
        # Empty timeouts ("", "", "") must NOT dismiss finished status; only a real keypress ("x") dismisses it.
        storage.save_state(make_schedule(
            pid=dead_pid(), status=ScheduleStatus.COMPLETED, error_message="Sleep completed.",
        ))
        self.script("", "", "", "x", "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])
        self.assertIn("Sleep completed.", self.text)

        # Ctrl+C on a status screen exits cleanly with code 0.
        storage.save_state(make_schedule(
            pid=dead_pid(), status=ScheduleStatus.COMPLETED, error_message="Lock completed.",
        ))
        def ctrl_c():
            raise KeyboardInterrupt
        self.script("", ctrl_c)
        self.assertEqual(self.app.run(), 0)

        # Empty timeouts must not dismiss CANCELLED, SCHEDULE ENDED, spawn error, or top-level error.
        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script("c", "y", "", "", "x", "q")
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])

        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script(storage.clear_state, "", "", "x", "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])

        with mock.patch.object(app_module.subprocess, "Popen", side_effect=OSError("no python")):
            self.script("", "", "x")
            self.assertFalse(self.app.spawn_worker(make_schedule()))
        self.assertEqual(self._keys, [])

        self.script("", "", "x")
        with mock.patch.object(app_module.storage, "prune_stale_state", side_effect=RuntimeError("boom")):
            self.assertEqual(self.app.run(), 1)
        self.assertEqual(self._keys, [])


class TimingAccuracyAndAnimatedCountdownTests(AppTestCase):
    def test_relative_duration_is_anchored_only_at_final_confirmation(self):
        clock = [datetime(2026, 12, 12, 16, 0, 0)]

        def advance_60s():
            clock[0] = datetime(2026, 12, 12, 16, 1, 0)

        class FakeDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        self.fake_worker()
        # Enter 25m at 16:00:00, pause 60s before confirming on Review at 16:01:00.
        self.script("n", "2", "5", ENTER, advance_60s, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDateTime), \
                mock.patch.object(app_module.composer, "datetime", FakeDateTime), \
                mock.patch.object(app_module.timing, "datetime", FakeDateTime):
            self.assertEqual(self.app.run(), 0)
        state = storage.load_state()
        self.assertEqual(state.target_datetime, datetime(2026, 12, 12, 16, 26, 0))
        self.assertEqual(state.created_datetime, datetime(2026, 12, 12, 16, 1, 0))

    def test_exact_time_expiring_on_review_rolls_to_tomorrow_and_requires_second_confirm(self):
        clock = [datetime(2026, 12, 12, 16, 0, 30)]

        def expire_clock():
            clock[0] = datetime(2026, 12, 12, 16, 1, 10)

        class FakeDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        self.fake_worker()
        # Home(N) -> M(Exact) -> 16:01 -> Enter(Review) -> clock passes 16:01 -> Enter(rollover, NOT armed) -> Enter(arms tomorrow) -> Q
        self.script("n", "m", "1", "6", ":", "0", "1", ENTER, expire_clock, ENTER, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDateTime), \
                mock.patch.object(app_module.composer, "datetime", FakeDateTime), \
                mock.patch.object(app_module.timing, "datetime", FakeDateTime):
            self.assertEqual(self.app.run(), 0)
        self.assertIn("Tomorrow at 04:01 PM", self.text)
        self.assertEqual(self.popen.call_count, 1)
        state = storage.load_state()
        self.assertEqual(state.target_datetime, datetime(2026, 12, 13, 16, 1, 0))

    def test_active_home_uses_manual_refresh_redraws_on_4hz_and_second_without_skipping(self):
        base = datetime(2026, 12, 12, 16, 0, 0)
        ticks = [
            base,
            base + timedelta(milliseconds=80),   # same 250ms bucket, same sec -> no redraw
            base + timedelta(milliseconds=160),  # same 250ms bucket, same sec -> no redraw
            base + timedelta(milliseconds=260),  # 4Hz frame 1 -> redraw
            base + timedelta(seconds=1, milliseconds=10),  # sec 4, frame 0 -> redraw
            base + timedelta(seconds=2, milliseconds=10),  # sec 3, frame 0 -> redraw
            base + timedelta(seconds=3, milliseconds=10),  # sec 2, frame 0 -> redraw
        ]
        idx = {"i": 0}

        class StepDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return ticks[min(idx["i"], len(ticks) - 1)]

        def step():
            idx["i"] += 1

        schedule = make_schedule(action=PowerActionType.LOCK, pid=self.live_pid())
        schedule.created_at_iso = (base - timedelta(seconds=55)).isoformat(timespec="seconds")
        schedule.target_time_iso = (base + timedelta(seconds=5)).isoformat(timespec="seconds")
        storage.save_state(schedule)

        updates = []
        live_kwargs = {}

        class SpyLive:
            def __init__(self, renderable=None, **kwargs):
                live_kwargs.update(kwargs)
                if renderable is not None:
                    updates.append((renderable, True))

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def update(self, renderable, *, refresh=False):
                updates.append((renderable, refresh))

            def stop(self):
                pass

        self.script(step, step, step, step, step, step, "q")
        with mock.patch.object(app_module, "Live", SpyLive), \
                mock.patch.object(app_module, "datetime", StepDateTime):
            self.assertEqual(self.app.run(), 0)
        self.assertIs(live_kwargs.get("auto_refresh"), False)
        self.assertIs(live_kwargs.get("screen"), True)
        # Initial (5s,f0) + 260ms (5s,f1) + 1.01s (4s,f0) + 2.01s (3s,f0) + 3.01s (2s,f0) = 5 renders.
        self.assertEqual(len(updates), 5)
        self.assertTrue(all(refresh for _, refresh in updates))

    def test_setup_and_review_use_live_updates_without_repeated_console_clear(self):
        clock = [datetime(2026, 12, 12, 16, 0, 0)]

        def tick_1s():
            clock[0] = clock[0] + timedelta(seconds=1)

        class FakeDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.SHUTDOWN, mode=ScheduleMode.RELATIVE,
                                 pid=old_pid, schedule_id="orig-live-ui")
        original.created_at_iso = datetime(2026, 12, 12, 15, 50, 0).isoformat(timespec="seconds")
        original.target_time_iso = datetime(2026, 12, 12, 16, 10, 0).isoformat(timespec="seconds")
        storage.save_state(original)

        live_sessions = []

        class SpyLive:
            def __init__(self, renderable=None, **kwargs):
                self.kwargs = kwargs
                self.updates = 0
                live_sessions.append(self)

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def update(self, renderable, *, refresh=False):
                self.updates += 1

            def stop(self):
                pass

        # Active Home -> E -> Setup (3 keypresses) -> Review (2 ticks) -> Esc -> Setup -> Esc -> Active Home -> Q
        self.script("e", TAB, DOWN, DOWN, ENTER, tick_1s, tick_1s, ESC, ESC, "q")
        with mock.patch.object(app_module, "Live", SpyLive), \
                mock.patch.object(app_module, "datetime", FakeDateTime), \
                mock.patch.object(app_module.composer, "datetime", FakeDateTime), \
                mock.patch.object(self.app.console, "clear") as clear_mock:
            self.assertEqual(self.app.run(), 0)

        # Single persistent session-level Live(screen=True) with zero console.clear() when size is unchanged.
        self.assertEqual(clear_mock.call_count, 0)
        self.assertEqual(len(live_sessions), 1)
        self.assertIs(live_sessions[0].kwargs.get("auto_refresh"), False)
        self.assertIs(live_sessions[0].kwargs.get("screen"), True)
        self.assertGreaterEqual(live_sessions[0].updates, 10)

    def test_idle_home_uses_live_updates_without_repeated_console_clear(self):
        live_sessions = []

        class SpyLive:
            def __init__(self, renderable=None, **kwargs):
                self.kwargs = kwargs
                self.updates = 0
                live_sessions.append(self)

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def update(self, renderable, *, refresh=False):
                self.updates += 1

            def stop(self):
                pass

        # Idle Home: 4 arrow moves + 1 timeout tick + Q -> 1 persistent Live(screen=True), 0 console.clear().
        self.script(DOWN, UP, DOWN, UP, "", "q")
        with mock.patch.object(app_module, "Live", SpyLive), \
                mock.patch.object(self.app.console, "clear") as clear_mock:
            self.assertEqual(self.app.run(), 0)

        self.assertEqual(clear_mock.call_count, 0)
        self.assertEqual(len(live_sessions), 1)
        self.assertIs(live_sessions[0].kwargs.get("auto_refresh"), False)
        self.assertIs(live_sessions[0].kwargs.get("screen"), True)
        self.assertGreaterEqual(live_sessions[0].updates, 5)

    def test_single_persistent_live_screen_covers_all_screens_clears_only_on_resize_and_restores_on_exit(self):
        live_sessions = []

        class SpyLive:
            def __init__(self, renderable=None, **kwargs):
                self.kwargs = kwargs
                self.updates = 0
                self.exited = False
                live_sessions.append(self)

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                self.exited = True
                return False

            def update(self, renderable, *, refresh=False):
                self.updates += 1

            def stop(self):
                pass

        # Full journey: Idle Home -> Setup -> Review -> Armed -> Active Home -> Confirm Cancel -> Cancelled -> Idle -> Q
        self.fake_worker()
        self.app.arming_cue_seconds = 2.0
        self.script("n", ENTER, ENTER, "x", "c", "y", "x", "q")
        with mock.patch.object(app_module, "Live", SpyLive), \
                mock.patch.object(app_module.subprocess, "run"), \
                mock.patch.object(self.app.console, "clear") as clear_mock:
            self.assertEqual(self.app.run(), 0)

        self.assertEqual(len(live_sessions), 1)
        self.assertIs(live_sessions[0].kwargs.get("auto_refresh"), False)
        self.assertIs(live_sessions[0].kwargs.get("screen"), True)
        self.assertTrue(live_sessions[0].exited)
        self.assertEqual(clear_mock.call_count, 0)
        self.assertGreaterEqual(live_sessions[0].updates, 8)

        # Resize clears exactly once, then stays at 0 clears on subsequent renders at the new size.
        live_sessions.clear()
        def resize_console():
            self.app.console.width = 120
            self.app.console.height = 35

        self.script(DOWN, resize_console, UP, DOWN, "q")
        with mock.patch.object(app_module, "Live", SpyLive), \
                mock.patch.object(self.app.console, "clear") as clear_mock:
            self.assertEqual(self.app.run(), 0)
        self.assertEqual(len(live_sessions), 1)
        self.assertEqual(clear_mock.call_count, 1)

        # Ctrl+C exits cleanly with code 0 and exits the persistent Live session (restoring terminal).
        live_sessions.clear()
        def ctrl_c():
            raise KeyboardInterrupt
        self.script(ctrl_c)
        with mock.patch.object(app_module, "Live", SpyLive):
            self.assertEqual(self.app.run(), 0)
        self.assertEqual(len(live_sessions), 1)
        self.assertTrue(live_sessions[0].exited)


class ConflictAndCancelTests(AppTestCase):
    def arm_live(self, action=PowerActionType.SHUTDOWN):
        pid = self.live_pid()
        storage.save_state(make_schedule(action=action, seconds_from_now=600, pid=pid))
        return pid

    def test_conflict_blocks_duplicate_and_supports_view_edit_cancel(self):
        other_pid = self.live_pid()

        def arm_from_window_a():
            storage.save_state(make_schedule(seconds_from_now=600, pid=other_pid, schedule_id="first"))

        self.fake_worker()
        # Window B creates 15m -> Review -> Window A arms right before Enter -> Conflict -> V (Active Home) -> Q
        self.script("n", ENTER, arm_from_window_a, ENTER, "v", "q")
        self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertEqual(storage.load_state().schedule_id, "first")
        self.assertIn("ACTIVE SCHEDULE EXISTS", self.text)

    def test_conflict_allows_cancelling_existing_schedule(self):
        other_pid = self.live_pid()

        def arm_from_window_a():
            storage.save_state(make_schedule(seconds_from_now=600, pid=other_pid, schedule_id="first"))

        self.fake_worker()
        self.script("n", ENTER, arm_from_window_a, ENTER, "c", "y", "x", "q")
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertFalse(self.state_path.exists())

    def test_conflict_allows_editing_existing_schedule(self):
        other_pid = self.live_pid()

        def arm_from_window_a():
            storage.save_state(make_schedule(action=PowerActionType.SHUTDOWN, seconds_from_now=600,
                                             pid=other_pid, schedule_id="first"))

        self.fake_worker(pid=os.getpid())
        # Conflict -> E (Edit Setup) -> TAB (Action) -> DOWN (Restart) -> Enter (Review) -> Enter (Confirm) -> Q
        self.script("n", ENTER, arm_from_window_a, ENTER, "e", TAB, DOWN, ENTER, ENTER, "q")
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        updated = storage.load_state()
        self.assertNotEqual(updated.schedule_id, "first")
        self.assertEqual(updated.action, PowerActionType.RESTART)

    def test_cancel_requires_confirmation_aborts_and_returns_to_idle_home(self):
        pid = self.arm_live()
        self.script("c", "y", "x", "q")
        with mock.patch.object(app_module.subprocess, "run") as run, \
                mock.patch.object(registry.get("shutdown"), "abort") as abort:
            self.assertEqual(self.app.run(), 0)
        abort.assert_called_once()
        self.assertFalse(self.state_path.exists())
        self.assertIn("cancelled successfully", self.text.lower())
        self.assertIn("IDLE", self.text)
        killed = [call.args[0] for call in run.call_args_list]
        self.assertTrue(any(str(pid) in cmd and "taskkill" in cmd[0].lower() for cmd in killed), killed)

    def test_repeated_cancel_declines_do_not_recurse_and_q_hides(self):
        self.arm_live()
        keys = []
        for _ in range(25):
            keys.extend(["c", "n"])
        keys.append("q")
        self.script(*keys)
        with mock.patch.object(app_module.subprocess, "run") as run:
            self.assertEqual(self.app.run(), 0)
        self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)
        run.assert_not_called()


class UnifiedEditFlowTests(AppTestCase):
    def test_edit_action_only_preserves_exact_original_target_and_ticks_live_on_review(self):
        clock = [datetime(2026, 12, 12, 16, 0, 0)]

        def tick_5s():
            clock[0] = datetime(2026, 12, 12, 16, 0, 5)

        class FakeDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.SHUTDOWN, mode=ScheduleMode.RELATIVE,
                                 pid=old_pid, schedule_id="orig-act")
        original.created_at_iso = datetime(2026, 12, 12, 15, 50, 0).isoformat(timespec="seconds")
        original.target_time_iso = datetime(2026, 12, 12, 16, 10, 0).isoformat(timespec="seconds")
        storage.save_state(original)
        self.fake_worker(pid=os.getpid())

        # E (Edit Setup, focus=TIME_INPUT) -> TAB (ACTION_LIST) -> DOWN, DOWN (Sleep) -> Enter (Review) -> tick 5s -> Enter (Confirm) -> Q
        self.script("e", TAB, DOWN, DOWN, ENTER, tick_5s, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDateTime), \
                mock.patch.object(app_module.composer, "datetime", FakeDateTime), \
                mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        updated = storage.load_state()
        self.assertNotEqual(updated.schedule_id, "orig-act")
        self.assertEqual(updated.action, PowerActionType.SLEEP)
        self.assertEqual(updated.target_time_iso, original.target_time_iso)
        self.assertEqual(updated.created_at_iso, original.created_at_iso)
        self.assertIn("9 minutes 55 seconds", self.text)

    def test_edit_action_only_preserves_40_percent_progress_while_time_edit_resets_to_0(self):
        # 10-minute schedule with 4 minutes elapsed (40% progress).
        clock = [datetime(2026, 12, 12, 16, 4, 0)]

        class FakeDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.SLEEP, mode=ScheduleMode.RELATIVE,
                                 pid=old_pid, schedule_id="orig-40pct")
        original.created_at_iso = datetime(2026, 12, 12, 16, 0, 0).isoformat(timespec="seconds")
        original.target_time_iso = datetime(2026, 12, 12, 16, 10, 0).isoformat(timespec="seconds")
        storage.save_state(original)
        self.fake_worker(pid=os.getpid())

        # Action-only edit: Sleep -> Lock preserves created_at_iso (progress remains 40%).
        self.script("e", TAB, DOWN, ENTER, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDateTime), \
                mock.patch.object(app_module.composer, "datetime", FakeDateTime), \
                mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        updated = storage.load_state()
        self.assertEqual(updated.action, PowerActionType.LOCK)
        self.assertEqual(updated.created_at_iso, original.created_at_iso)
        self.assertEqual(updated.target_time_iso, original.target_time_iso)
        self.assertIn("40%", self.text)

        # Time-modified edit resets created_at_iso to now (0% progress).
        updated.worker_pid = self.live_pid()
        storage.save_state(updated)
        self.script("e", BACKSPACE, "2", "0", ENTER, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDateTime), \
                mock.patch.object(app_module.composer, "datetime", FakeDateTime), \
                mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        reset_sched = storage.load_state()
        self.assertEqual(reset_sched.created_at_iso, clock[0].isoformat(timespec="seconds"))

    def test_edit_time_switches_relative_to_exact_and_replaces_worker_atomically(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, mode=ScheduleMode.RELATIVE,
                                 seconds_from_now=600, pid=old_pid, schedule_id="orig-time")
        storage.save_state(original)
        self.fake_worker(pid=os.getpid())
        # E -> M (Exact) -> 23:59 -> Enter (Review) -> Enter (Confirm) -> Q
        self.script("e", "m", "2", "3", ":", "5", "9", ENTER, ENTER, "q")
        with mock.patch.object(app_module.subprocess, "run") as run:
            self.assertEqual(self.app.run(), 0)
        updated = storage.load_state()
        self.assertNotEqual(updated.schedule_id, "orig-time")
        self.assertEqual(updated.action, PowerActionType.LOCK)
        self.assertEqual(updated.mode, ScheduleMode.EXACT)
        self.assertEqual((updated.target_datetime.hour, updated.target_datetime.minute), (23, 59))
        killed = [call.args[0] for call in run.call_args_list]
        self.assertTrue(any(str(old_pid) in cmd for cmd in killed), killed)

    def test_edit_both_time_and_action_replaces_both(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.SHUTDOWN, mode=ScheduleMode.RELATIVE,
                                 seconds_from_now=600, pid=old_pid, schedule_id="orig-both")
        storage.save_state(original)
        self.fake_worker(pid=os.getpid())
        # E -> BACKSPACE, BACKSPACE -> '2','0' -> TAB (action) -> DOWN (Restart) -> Enter -> Enter -> Q
        self.script("e", BACKSPACE, BACKSPACE, "2", "0", TAB, DOWN, ENTER, ENTER, "q")
        before = datetime.now()
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        updated = storage.load_state()
        self.assertEqual(updated.action, PowerActionType.RESTART)
        self.assertAlmostEqual((updated.target_datetime - before).total_seconds(), 1200, delta=5)

    def test_aborting_edit_with_esc_leaves_active_schedule_untouched(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, seconds_from_now=600, pid=old_pid, schedule_id="keep-1")
        storage.save_state(original)
        self.fake_worker()
        self.script("e", TAB, DOWN, ENTER, ESC, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        kept = storage.load_state()
        self.assertEqual(kept.schedule_id, "keep-1")
        self.assertEqual(kept.action, PowerActionType.LOCK)

    def test_original_schedule_finishing_during_edit_aborts_to_idle_home(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, seconds_from_now=600, pid=old_pid, schedule_id="orig-exp")
        storage.save_state(original)

        def finish_original():
            s = storage.load_state()
            s.status = ScheduleStatus.COMPLETED
            storage.save_state(s)

        self.fake_worker()
        self.script("e", finish_original, "q")
        self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertFalse(self.state_path.exists())
        self.assertIn("IDLE", self.text)

    def test_original_schedule_finishing_at_review_confirm_blocks_stale_edit(self):
        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, seconds_from_now=600, pid=old_pid, schedule_id="orig-cfm")
        storage.save_state(original)
        self.fake_worker()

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

        self._keys = ["e", ENTER, "FINISH_AND_ENTER", "q"]
        with mock.patch.object(app_module, "_read_key", side_effect=confirm_after_finish):
            self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertFalse(self.state_path.exists())
        self.assertIn("IDLE", self.text)

    def test_edit_action_at_zero_while_original_still_live_returns_to_active_home(self):
        clock = [datetime(2026, 12, 12, 16, 0, 50)]

        def advance_past_target():
            clock[0] = datetime(2026, 12, 12, 16, 1, 5)

        class FakeDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        old_pid = self.live_pid()
        original = make_schedule(action=PowerActionType.LOCK, mode=ScheduleMode.RELATIVE,
                                 pid=old_pid, schedule_id="orig-live-zero")
        original.target_time_iso = datetime(2026, 12, 12, 16, 1, 0).isoformat(timespec="seconds")
        original.created_at_iso = datetime(2026, 12, 12, 15, 55, 0).isoformat(timespec="seconds")
        storage.save_state(original)
        self.fake_worker()
        # E -> TAB (action) -> UP (Sleep) -> Enter (Review) -> clock passes target -> Enter -> Active Home -> Q
        self.script("e", TAB, UP, ENTER, advance_past_target, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDateTime), \
                mock.patch.object(app_module.composer, "datetime", FakeDateTime):
            self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        kept = storage.load_state()
        self.assertEqual(kept.schedule_id, "orig-live-zero")
        self.assertEqual(kept.action, PowerActionType.LOCK)
        self.assertNotIn("IDLE", self.text)


class ReattachEndAndCrashTests(AppTestCase):
    def test_reattach_live_schedule_and_stale_discard(self):
        storage.save_state(make_schedule(action=PowerActionType.LOCK, seconds_from_now=125, pid=self.live_pid()))
        self.script("q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn("Lock Session", self.text)
        self.assertIn("ACTIVE SCHEDULE", self.text)
        self.assertNotIn("Remaining", self.text)

        storage.save_state(make_schedule(pid=dead_pid()))
        self.script("q")
        self.assertEqual(self.app.run(), 0)
        self.assertFalse(self.state_path.exists())
        self.assertIn("IDLE", self.text)

    def test_failed_schedule_displays_log_path_and_returns_to_idle_home(self):
        storage.save_state(make_schedule(
            pid=dead_pid(),
            status=ScheduleStatus.FAILED,
            error_message="Background worker stopped unexpectedly: disk fault",
        ))
        self.script("x", "q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn("disk fault", self.text)
        self.assertIn("Log file:", self.text)
        self.assertIn("IDLE", self.text)
        self.assertFalse(self.state_path.exists())

    def test_active_schedule_ending_transitions_cleanly_to_idle_home(self):
        def complete():
            s = storage.load_state()
            s.status = ScheduleStatus.COMPLETED
            storage.save_state(s)

        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script(complete, "x", "q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn("completed", self.text.lower())
        self.assertIn("IDLE", self.text)
        self.assertFalse(self.state_path.exists())

    def test_unexpected_error_reports_without_traceback_and_keyboard_interrupt_exits_0(self):
        self.script("x")
        with mock.patch.object(app_module.storage, "prune_stale_state", side_effect=RuntimeError("kaput")):
            self.assertEqual(self.app.run(), 1)
        self.assertIn("kaput", self.text)
        self.assertIn("Log file:", self.text)
        self.assertNotIn("Traceback", self.text)

        with mock.patch.object(app_module.storage, "prune_stale_state", side_effect=KeyboardInterrupt):
            self.assertEqual(self.app.run(), 0)

    def test_grace_reattach_overdue_wakeup_external_cancel_and_cancel_crash_safety(self):
        # Grace period reattach
        storage.save_state(make_schedule(
            seconds_from_now=60, pid=self.live_pid(),
            status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True,
        ))
        self.script("q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn("GRACE PERIOD", self.text)

        # Overdue wakeup reporting
        msg = "Cancelled because the system woke up after the scheduled time."
        def expire_sleep():
            s = storage.load_state()
            s.status = ScheduleStatus.EXPIRED_SLEEP
            s.error_message = msg
            storage.save_state(s)
        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script(expire_sleep, "x", "q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn(msg, self.text)

        # External cancellation
        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script(storage.clear_state, "x", "q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn("no active schedule", self.text.lower())

        # Worker/abort errors during cancel never crash TUI
        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script("c", "y", "x", "q")
        with mock.patch.object(app_module.subprocess, "run", side_effect=OSError("taskkill missing")), \
                mock.patch.object(registry.get("shutdown"), "abort", side_effect=OSError("abort failed")):
            self.assertEqual(self.app.run(), 0)
        self.assertFalse(self.state_path.exists())


class SpawnWorkerTests(AppTestCase):
    def test_hidden_spawn_flags_pythonw_pythonpath_and_start_failure(self):
        self.fake_worker(pid=4321)
        schedule = make_schedule(action=PowerActionType.RESTART, schedule_id="sp-1", seconds_from_now=300)
        storage.save_state(schedule)
        with mock.patch.dict(os.environ, {"PYTHONPATH": r"C:\custom"}):
            self.app.spawn_worker(schedule)
        args, kwargs = self.popen.call_args
        self.assertEqual(args[0][1:3], ["-m", "smart_power.worker"])
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stdout"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)
        self.assertTrue(kwargs["env"]["PYTHONPATH"].endswith(r"C:\custom"))
        if os.name == "nt":
            flags = kwargs["creationflags"]
            self.assertTrue(flags & subprocess.CREATE_NO_WINDOW)
            self.assertTrue(flags & subprocess.CREATE_NEW_PROCESS_GROUP)
            self.assertFalse(flags & subprocess.DETACHED_PROCESS)
            with mock.patch.object(app_module.Path, "exists", return_value=True):
                self.app.spawn_worker(schedule)
            self.assertTrue(self.popen.call_args.args[0][0].lower().endswith("pythonw.exe"))
            with mock.patch.object(app_module.Path, "exists", return_value=False):
                self.app.spawn_worker(schedule)
            self.assertEqual(self.popen.call_args.args[0][0], sys.executable)
        self.assertEqual(storage.load_state().worker_pid, 4321)

        with mock.patch.object(app_module.subprocess, "Popen", side_effect=OSError("no python")):
            self.script("x")
            self.assertFalse(self.app.spawn_worker(schedule))
        self.assertFalse(self.state_path.exists())
        self.assertIn("Could not start background worker", self.text)
        self.assertIn("Log file:", self.text)


class ReadKeyTests(unittest.TestCase):
    def feed(self, *chars):
        queue = list(chars)
        fake = mock.Mock()
        fake.kbhit.side_effect = lambda: bool(queue)
        fake.getwch.side_effect = lambda: queue.pop(0)
        return fake

    def read(self, *chars, shift_pressed=False):
        with mock.patch.object(app_module, "msvcrt", self.feed(*chars)), \
                mock.patch.object(app_module, "_is_shift_pressed", return_value=shift_pressed):
            return app_module._read_key(timeout=0.3)

    def test_arrow_keys_enter_esc_space_backspace_tab_and_shift_tab(self):
        for prefix in ("\xe0", "\x00"):
            for code, name in (("H", "UP"), ("P", "DOWN"), ("K", "LEFT"), ("M", "RIGHT")):
                with self.subTest(prefix=prefix, code=code):
                    self.assertEqual(self.read(prefix, code), name)
        self.assertEqual(self.read("\r"), "ENTER")
        self.assertEqual(self.read("\n"), "ENTER")
        self.assertEqual(self.read("\x1b"), "ESC")
        self.assertEqual(self.read(" "), "SPACE")
        self.assertEqual(self.read("\x08"), "BACKSPACE")
        self.assertEqual(self.read("\x7f"), "BACKSPACE")
        self.assertEqual(self.read("\t", shift_pressed=False), "TAB")
        self.assertEqual(self.read("\t", shift_pressed=True), "SHIFT_TAB")
        self.assertEqual(self.read("\x1b", "[", "Z"), "SHIFT_TAB")
        self.assertEqual(self.read("a"), "a")
        self.assertEqual(self.read("\xe0", "S"), "")
        self.assertEqual(self.read(), "")

    def test_ctrl_c_byte_raises_keyboard_interrupt(self):
        with self.assertRaises(KeyboardInterrupt):
            self.read("\x03")

    def test_normalize_key_char_handles_ascii_persian_digits_and_shortcuts(self):
        self.assertEqual(app_module.normalize_key_char("n"), "n")
        self.assertEqual(app_module.normalize_key_char("5"), "5")
        # Persian digits U+06F0..U+06F9 and Arabic-Indic digits U+0660..U+0669
        for i in range(10):
            self.assertEqual(app_module.normalize_key_char(chr(0x06F0 + i)), str(i))
            self.assertEqual(app_module.normalize_key_char(chr(0x0660 + i)), str(i))
        # Persian layout shortcut keys map to Latin shortcuts
        persian_map = {
            "\u0636": "Q",
            "\u062b": "E",
            "\u0632": "C",
            "\u062f": "N",
            "\u0626": "M",
            "\u063a": "Y",
            "\u0631": "V",
        }
        for fa_ch, latin in persian_map.items():
            with self.subTest(ch=fa_ch, expected=latin):
                self.assertEqual(app_module.normalize_key_char(fa_ch), latin)
                self.assertEqual(self.read(fa_ch), latin)

    def test_normalize_key_char_uses_vk_lookup_for_other_non_latin_layouts(self):
        # Simulated Cyrillic 'q' (\u0439) resolved via Win32 VkKeyScanExW helper.
        with mock.patch.object(app_module, "_vk_lookup_latin", return_value="Q"):
            self.assertEqual(app_module.normalize_key_char("\u0439"), "Q")

    def test_persian_shortcuts_and_digits_work_end_to_end(self):
        # Verify _read_key normalizes Persian 'N' (\u062f), digits '2' (\u06f2), '5' (\u06f5), 'Q' (\u0636).
        self.assertEqual(self.read("\u062f"), "N")
        self.assertEqual(self.read("\u06f2"), "2")
        self.assertEqual(self.read("\u06f5"), "5")
        self.assertEqual(self.read("\u0636"), "Q")

        # Full end-to-end SmartPowerApp.run() using Persian shortcuts & digits fed via msvcrt.
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            log_path = Path(tmp) / "smart_power.log"
            # Persian N (\u062f) -> Persian '2' (\u06f2), '5' (\u06f5) -> Enter -> Persian Y (\u063a) -> Persian Q (\u0636)
            fake_msvcrt = self.feed("\u062f", "\u06f2", "\u06f5", "\r", "\u063a", "\u0636")
            app = app_module.SmartPowerApp(
                Console(file=io.StringIO(), width=100, height=30, force_terminal=False, color_system=None),
                arming_cue_seconds=0.0,
            )
            before = datetime.now()
            with mock.patch.object(storage, "default_state_path", return_value=state_path), \
                    mock.patch.object(app_module.logging_utils, "default_log_path", return_value=log_path), \
                    mock.patch.object(app_module, "msvcrt", fake_msvcrt), \
                    mock.patch.object(app_module.subprocess, "Popen", return_value=mock.Mock(pid=os.getpid())):
                self.assertEqual(app.run(), 0)
                state = storage.load_state()
            self.assertIsNotNone(state)
            self.assertEqual(state.status, ScheduleStatus.ARMED)
            self.assertAlmostEqual((state.target_datetime - before).total_seconds(), 1500, delta=5)


if __name__ == "__main__":
    unittest.main()
