"""Streamlined integration tests for SmartPowerApp flows, Live screen, edit, and worker spawn."""
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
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
        time.sleep(0.35)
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


class CoreHubAndArmingFlowTests(AppTestCase):
    def test_hub_screens_idle_quit_back_navigation_and_inline_validation(self):
        self.assertEqual({s.name for s in app_module.Screen},
                         {"HOME", "SETUP", "REVIEW", "CONFLICT", "CONFIRM_CANCEL", "EXIT"})
        for keys in ((ESC,), ("q",), (DOWN, ENTER)):
            self.script(*keys)
            self.assertEqual(self.app.run(), 0)
            self.assertFalse(self.state_path.exists())

        self.fake_worker()
        self.script("n", ENTER, ESC, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()

        # Inline invalid duration stays editable in place and arms cleanly once corrected.
        self.script("n", "0", ENTER, "5", ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        self.assertIn("at least 1 minute", self.text)
        self.assertAlmostEqual((storage.load_state().target_datetime - before).total_seconds(), 300, delta=5)

    def test_create_relative_exact_selector_backspace_and_double_enter(self):
        self.fake_worker()
        # Quick preset (30m) in 3 screens.
        self.script("n", RIGHT, ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        self.assertAlmostEqual((storage.load_state().target_datetime - before).total_seconds(), 1800, delta=5)

        # Unit selector hr + Lock action + single TAB past selector.
        storage.clear_state()
        self.script("n", "2", RIGHT, UP, TAB, UP, ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        st = storage.load_state()
        self.assertEqual(st.action, PowerActionType.LOCK)
        self.assertAlmostEqual((st.target_datetime - before).total_seconds(), 7200, delta=5)

        # Exact 24h flow + Lock + double Enter spawns only one worker.
        storage.clear_state()
        self.popen.reset_mock()
        self.script("n", "m", "2", "3", ":", "5", "9", TAB, UP, ENTER, "y", ENTER, "q")
        self.assertEqual(self.app.run(), 0)
        st2 = storage.load_state()
        self.assertEqual((st2.mode, st2.target_datetime.hour, st2.target_datetime.minute), (ScheduleMode.EXACT, 23, 59))
        self.assertEqual(self.popen.call_count, 1)

        # Backspace editing in Duration.
        storage.clear_state()
        self.script("n", "9", "9", BACKSPACE, "5", ENTER, ENTER, "q")
        before = datetime.now()
        self.assertEqual(self.app.run(), 0)
        self.assertAlmostEqual((storage.load_state().target_datetime - before).total_seconds(), 95 * 60, delta=5)

    def test_arming_cue_2s_timeout_early_skip_and_ctrl_c(self):
        self.assertEqual(app_module.SmartPowerApp(Console(file=io.StringIO())).arming_cue_seconds, 2.0)
        self.fake_worker()
        self.app.arming_cue_seconds = 2.0
        timeouts = []
        keys = ["n", ENTER, ENTER, "", "q"]

        def reader(timeout=0.1):
            timeouts.append(timeout)
            return keys.pop(0)

        with mock.patch.object(app_module, "_read_key", side_effect=reader):
            self.assertEqual(self.app.run(), 0)
        self.assertIn("SCHEDULE ARMED", self.text)
        self.assertIn(2.0, timeouts)

        # Early keypress skips immediately; Ctrl+C exits 0 without disturbing armed schedule.
        storage.clear_state()
        self.script("n", ENTER, ENTER, "x", "q")
        self.assertEqual(self.app.run(), 0)
        storage.clear_state()
        self.script("n", ENTER, ENTER, lambda: (_ for _ in ()).throw(KeyboardInterrupt()))
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)

    def test_status_screens_wait_indefinitely_until_keypress_or_ctrl_c(self):
        storage.save_state(make_schedule(pid=dead_pid(), status=ScheduleStatus.COMPLETED, error_message="Sleep done."))
        self.script("", "", "", "x", "q")
        self.assertEqual(self.app.run(), 0)
        self.assertEqual(self._keys, [])
        self.assertIn("Sleep done.", self.text)

        storage.save_state(make_schedule(pid=dead_pid(), status=ScheduleStatus.FAILED, error_message="disk fault"))
        self.script("", lambda: (_ for _ in ()).throw(KeyboardInterrupt()))
        self.assertEqual(self.app.run(), 0)
        self.assertIn("Log file:", self.text)

        # CANCELLED, SCHEDULE ENDED, spawn error, and top-level run() error all wait for keypress.
        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script("c", "y", "", "", "x", "q")
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid()))
        self.script(storage.clear_state, "", "", "x", "q")
        self.assertEqual(self.app.run(), 0)
        with mock.patch.object(app_module.subprocess, "Popen", side_effect=OSError("no exe")):
            self.script("", "", "x")
            self.assertFalse(self.app.spawn_worker(make_schedule()))
        self.script("", "", "x")
        with mock.patch.object(app_module.storage, "prune_stale_state", side_effect=RuntimeError("boom")):
            self.assertEqual(self.app.run(), 1)
        self.assertNotIn("Traceback", self.text)


class TimingLiveAndConflictTests(AppTestCase):
    def test_relative_anchoring_and_exact_review_expiry_rollover(self):
        clock = [datetime(2026, 12, 12, 16, 0, 30)]

        class FakeDT(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        self.fake_worker()
        self.script("n", "2", "5", ENTER, lambda: clock.__setitem__(0, datetime(2026, 12, 12, 16, 1, 30)), ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDT), \
                mock.patch.object(app_module.composer, "datetime", FakeDT), \
                mock.patch.object(app_module.timing, "datetime", FakeDT):
            self.assertEqual(self.app.run(), 0)
        self.assertEqual(storage.load_state().target_datetime, datetime(2026, 12, 12, 16, 26, 30))

        # Exact time expiring on Review rolls to tomorrow and requires a second confirmation.
        storage.clear_state()
        self.popen.reset_mock()
        clock[0] = datetime(2026, 12, 12, 16, 0, 30)
        self.script("n", "m", "1", "6", ":", "0", "1", ENTER,
                    lambda: clock.__setitem__(0, datetime(2026, 12, 12, 16, 1, 10)), ENTER, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDT), \
                mock.patch.object(app_module.composer, "datetime", FakeDT), \
                mock.patch.object(app_module.timing, "datetime", FakeDT):
            self.assertEqual(self.app.run(), 0)
        self.assertIn("Tomorrow at 04:01 PM", self.text)
        self.assertEqual(storage.load_state().target_datetime, datetime(2026, 12, 13, 16, 1, 0))
        self.assertEqual(self.popen.call_count, 1)

    def test_persistent_live_screen_4hz_ticks_resize_only_clear_and_exit_restore(self):
        live_sessions = []

        class SpyLive:
            def __init__(self, renderable=None, **kwargs):
                self.kwargs = kwargs
                self.updates = 0
                self.exited = False
                live_sessions.append(self)

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.exited = True
                return False

            def update(self, renderable, *, refresh=False):
                self.updates += 1

            def stop(self):
                pass

        # Full journey: Idle -> Setup -> Review -> Armed -> Active -> Confirm Cancel -> Cancelled -> Idle -> Q.
        self.fake_worker()
        self.app.arming_cue_seconds = 2.0
        self.script("n", ENTER, ENTER, "x", "c", "y", "x", "q")
        with mock.patch.object(app_module, "Live", SpyLive), \
                mock.patch.object(app_module.subprocess, "run"), \
                mock.patch.object(self.app.console, "clear") as clear_mock:
            self.assertEqual(self.app.run(), 0)
        self.assertEqual(len(live_sessions), 1)
        self.assertEqual((live_sessions[0].kwargs.get("auto_refresh"), live_sessions[0].kwargs.get("screen")), (False, True))
        self.assertTrue(live_sessions[0].exited)
        self.assertEqual(clear_mock.call_count, 0)
        self.assertGreaterEqual(live_sessions[0].updates, 8)

        # Resize clears exactly once; Ctrl+C restores terminal via __exit__.
        live_sessions.clear()
        def resize():
            self.app.console.width, self.app.console.height = 120, 35
        self.script(DOWN, resize, UP, "q")
        with mock.patch.object(app_module, "Live", SpyLive), \
                mock.patch.object(self.app.console, "clear") as clear_mock:
            self.assertEqual(self.app.run(), 0)
        self.assertEqual(clear_mock.call_count, 1)

        live_sessions.clear()
        self.script(lambda: (_ for _ in ()).throw(KeyboardInterrupt()))
        with mock.patch.object(app_module, "Live", SpyLive):
            self.assertEqual(self.app.run(), 0)
        self.assertTrue(live_sessions[0].exited)

    def test_conflict_view_edit_cancel_and_grace_reattach(self):
        other_pid = self.live_pid()
        self.fake_worker()
        arm_other = lambda: storage.save_state(make_schedule(seconds_from_now=600, pid=other_pid, schedule_id="first"))
        self.script("n", ENTER, arm_other, ENTER, "v", "q")
        self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertIn("ACTIVE SCHEDULE EXISTS", self.text)

        # Cancel from conflict + Edit from conflict + Confirm Cancel decline (N) + reattach to grace.
        self.script("n", ENTER, arm_other, ENTER, "c", "y", "x", "q")
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        self.assertFalse(self.state_path.exists())

        self.fake_worker(pid=os.getpid())
        self.script("n", ENTER, arm_other, ENTER, "e", TAB, DOWN, ENTER, ENTER, "q")
        with mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        edited = storage.load_state()
        self.assertEqual(edited.action, PowerActionType.RESTART)
        self.assertNotEqual(edited.schedule_id, "first")

        storage.save_state(make_schedule(seconds_from_now=600, pid=self.live_pid(), schedule_id="keep-armed"))
        self.script("c", "n", "c", "n", "q")
        with mock.patch.object(app_module.subprocess, "run") as run_mock:
            self.assertEqual(self.app.run(), 0)
        self.assertEqual(storage.load_state().status, ScheduleStatus.ARMED)
        run_mock.assert_not_called()

        storage.save_state(make_schedule(seconds_from_now=60, pid=self.live_pid(),
                                         status=ScheduleStatus.GRACE_PERIOD, grace_period_granted=True))
        self.script("q")
        self.assertEqual(self.app.run(), 0)
        self.assertIn("GRACE PERIOD", self.text)


class EditFlowAndWorkerSpawnTests(AppTestCase):
    def test_action_only_edit_preserves_40_percent_progress_and_time_edit_resets(self):
        clock = [datetime(2026, 12, 12, 16, 4, 0)]

        class FakeDT(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        orig = make_schedule(action=PowerActionType.SLEEP, mode=ScheduleMode.RELATIVE,
                             pid=self.live_pid(), schedule_id="orig-40")
        orig.created_at_iso = datetime(2026, 12, 12, 16, 0, 0).isoformat(timespec="seconds")
        orig.target_time_iso = datetime(2026, 12, 12, 16, 10, 0).isoformat(timespec="seconds")
        storage.save_state(orig)
        self.fake_worker(pid=os.getpid())

        # Action-only edit preserves both target_time_iso and created_at_iso (40% progress).
        self.script("e", TAB, DOWN, ENTER, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDT), \
                mock.patch.object(app_module.composer, "datetime", FakeDT), \
                mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        updated = storage.load_state()
        self.assertEqual((updated.action, updated.created_at_iso, updated.target_time_iso),
                         (PowerActionType.LOCK, orig.created_at_iso, orig.target_time_iso))
        self.assertIn("40%", self.text)

        # Time-modified edit resets created_at_iso to now (0% progress); Esc abort leaves schedule untouched.
        updated.worker_pid = self.live_pid()
        storage.save_state(updated)
        self.script("e", BACKSPACE, "2", "0", ENTER, ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDT), \
                mock.patch.object(app_module.composer, "datetime", FakeDT), \
                mock.patch.object(app_module.subprocess, "run"):
            self.assertEqual(self.app.run(), 0)
        reset_sched = storage.load_state()
        self.assertEqual(reset_sched.created_at_iso, clock[0].isoformat(timespec="seconds"))

        reset_sched.worker_pid = self.live_pid()
        storage.save_state(reset_sched)
        self.popen.reset_mock()
        self.script("e", TAB, DOWN, ENTER, ESC, ESC, "q")
        self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()

    def test_stale_edit_aborts_and_zero_target_keeps_live_schedule(self):
        live = self.live_pid()
        orig = make_schedule(action=PowerActionType.LOCK, seconds_from_now=600, pid=live, schedule_id="s-exp")
        storage.save_state(orig)
        self.fake_worker()
        def finish():
            s = storage.load_state()
            s.status = ScheduleStatus.COMPLETED
            storage.save_state(s)
        self.script("e", finish, "q")
        self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertFalse(self.state_path.exists())

        # Schedule finishing right at Review confirmation blocks stale edit.
        storage.save_state(make_schedule(action=PowerActionType.LOCK, seconds_from_now=600,
                                         pid=live, schedule_id="s-cfm"))
        keys = ["e", ENTER, "FINISH_AND_ENTER", "q"]

        def confirm_after_finish(timeout=0.1):
            if not keys:
                raise ScriptEnded()
            item = keys.pop(0)
            if item == "FINISH_AND_ENTER":
                finish()
                return ENTER
            return item

        with mock.patch.object(app_module, "_read_key", side_effect=confirm_after_finish):
            self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        self.assertFalse(self.state_path.exists())

        # Action-only edit reaching 0s while original is still live keeps active schedule.
        clock = [datetime(2026, 12, 12, 16, 0, 50)]

        class FakeDT(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]

        live_zero = make_schedule(action=PowerActionType.LOCK, mode=ScheduleMode.RELATIVE,
                                  pid=live, schedule_id="s-zero")
        live_zero.created_at_iso = datetime(2026, 12, 12, 15, 55, 0).isoformat(timespec="seconds")
        live_zero.target_time_iso = datetime(2026, 12, 12, 16, 1, 0).isoformat(timespec="seconds")
        storage.save_state(live_zero)
        self.script("e", TAB, UP, ENTER, lambda: clock.__setitem__(0, datetime(2026, 12, 12, 16, 1, 5)), ENTER, "q")
        with mock.patch.object(app_module, "datetime", FakeDT), \
                mock.patch.object(app_module.composer, "datetime", FakeDT):
            self.assertEqual(self.app.run(), 0)
        self.popen.assert_not_called()
        kept = storage.load_state()
        self.assertEqual((kept.schedule_id, kept.action), ("s-zero", PowerActionType.LOCK))

    def test_worker_launch_spec_frozen_vs_source_spawn_flags_and_windows_tree_cancel(self):
        schedule = make_schedule(action=PowerActionType.RESTART, schedule_id="sp-frz", seconds_from_now=120)
        # Source mode preserves -m smart_power.worker, PYTHONPATH, and hidden Windows flags.
        self.fake_worker(pid=4321)
        storage.save_state(schedule)
        with mock.patch.object(sys, "frozen", False, create=True), \
                mock.patch.dict(os.environ, {"PYTHONPATH": r"C:\custom"}):
            self.assertTrue(self.app.spawn_worker(schedule))
        args, kwargs = self.popen.call_args
        self.assertEqual(args[0][1:3], ["-m", "smart_power.worker"])
        self.assertTrue(kwargs["env"]["PYTHONPATH"].endswith(r"C:\custom"))
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        if os.name == "nt":
            self.assertTrue(kwargs["creationflags"] & subprocess.CREATE_NO_WINDOW)
            self.assertTrue(kwargs["creationflags"] & subprocess.CREATE_NEW_PROCESS_GROUP)
            self.assertFalse(kwargs["creationflags"] & subprocess.DETACHED_PROCESS)

        # Frozen mode uses [sys.executable, "--worker", ...], PYINSTALLER_RESET_ENVIRONMENT=1, exe parent cwd.
        fake_exe = "C:\\Users\\Test User \u0641\u0627\u0631\u0633\u06cc\\SmartPower.exe"
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "executable", fake_exe):
            cmd_f, env_f, cwd_f = app_module._worker_launch_spec(schedule)
        self.assertEqual(cmd_f[:2], [fake_exe, "--worker"])
        self.assertEqual(env_f.get("PYINSTALLER_RESET_ENVIRONMENT"), "1")
        self.assertEqual(cwd_f, str(Path(fake_exe).resolve().parent))
        self.assertTrue(any(ord(ch) > 127 for ch in cwd_f))

        # Windows cancellation kills process tree (/T /F) for PyInstaller onefile bootloader + child.
        schedule.worker_pid = 98765
        with mock.patch.object(app_module.os, "name", "nt"), \
                mock.patch.object(app_module.subprocess, "run") as run_mock, \
                mock.patch.object(registry.get("restart"), "abort"):
            self.app._stop_schedule(schedule, show_panel=False)
        self.assertEqual(run_mock.call_args.args[0], ["taskkill", "/PID", "98765", "/T", "/F"])


class KeyboardAndPersianInputTests(unittest.TestCase):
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

    def test_special_keys_ctrl_c_and_persian_layout_end_to_end(self):
        for prefix in ("\xe0", "\x00"):
            for code, name in (("H", "UP"), ("P", "DOWN"), ("K", "LEFT"), ("M", "RIGHT")):
                self.assertEqual(self.read(prefix, code), name)
        self.assertEqual((self.read("\r"), self.read("\x1b"), self.read(" "), self.read("\x08")),
                         ("ENTER", "ESC", "SPACE", "BACKSPACE"))
        self.assertEqual(self.read("\t", shift_pressed=False), "TAB")
        self.assertEqual(self.read("\t", shift_pressed=True), "SHIFT_TAB")
        self.assertEqual(self.read("\x1b", "[", "Z"), "SHIFT_TAB")
        with self.assertRaises(KeyboardInterrupt):
            self.read("\x03")

        # Persian & Arabic digits + Persian shortcuts + Win32 VkKeyScanExW fallback.
        for i in range(10):
            self.assertEqual(app_module.normalize_key_char(chr(0x06F0 + i)), str(i))
            self.assertEqual(app_module.normalize_key_char(chr(0x0660 + i)), str(i))
        for fa_ch, latin in (("\u0636", "Q"), ("\u062b", "E"), ("\u0632", "C"), ("\u062f", "N"),
                             ("\u0626", "M"), ("\u063a", "Y"), ("\u0631", "V")):
            self.assertEqual(self.read(fa_ch), latin)
        with mock.patch.object(app_module, "_vk_lookup_latin", return_value="Q"):
            self.assertEqual(app_module.normalize_key_char("\u0439"), "Q")

        # End-to-end SmartPowerApp.run() using Persian shortcuts & digits via msvcrt.
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            log_path = Path(tmp) / "smart_power.log"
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
                st = storage.load_state()
            self.assertEqual(st.status, ScheduleStatus.ARMED)
            self.assertAlmostEqual((st.target_datetime - before).total_seconds(), 1500, delta=5)


if __name__ == "__main__":
    unittest.main()
