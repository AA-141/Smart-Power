"""actions: exact commands, dry-run isolation, Windows result translation, registry (FR-003)."""
import os
import subprocess
import unittest
from unittest import mock

from src.smart_power.actions import registry, windows_ops
from src.smart_power.actions.windows_ops import (
    LOCK_ACTION, RESTART_ACTION, SHUTDOWN_ACTION, SLEEP_ACTION, abort_command, restart_command, shutdown_command)

EXE = windows_ops.SHUTDOWN_EXE


def completed(returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


class CommandTests(unittest.TestCase):
    def test_shutdown_commands_exact(self):
        self.assertEqual(shutdown_command(False), [EXE, "/s", "/t", "0"])
        self.assertEqual(shutdown_command(True), [EXE, "/s", "/f", "/t", "0"])

    def test_restart_commands_exact(self):
        self.assertEqual(restart_command(False), [EXE, "/r", "/t", "0"])
        self.assertEqual(restart_command(True), [EXE, "/r", "/f", "/t", "0"])

    def test_abort_command_exact(self):
        self.assertEqual(abort_command(), [EXE, "/a"])

    def test_executable_is_absolute_shutdown_exe(self):
        self.assertTrue(os.path.isabs(EXE))
        self.assertEqual(os.path.basename(EXE).lower(), "shutdown.exe")

    def test_commands_are_argument_lists_not_shell_strings(self):
        for cmd in (shutdown_command(True), restart_command(False), abort_command()):
            self.assertIsInstance(cmd, list)
            self.assertTrue(all(isinstance(part, str) for part in cmd))


class DryRunTests(unittest.TestCase):
    def test_dry_run_never_touches_the_os(self):
        with mock.patch.object(windows_ops.subprocess, "run") as run, \
                mock.patch.object(windows_ops, "_enable_shutdown_privilege") as privilege, \
                mock.patch("ctypes.windll", create=True) as windll:
            for action in registry.all_actions():
                for force in (False, True):
                    result = action.execute(force=force, dry_run=True)
                    self.assertTrue(result.success, action.action_id)
                    self.assertTrue(result.message.startswith("DRY RUN"), result.message)
                abort = action.abort(dry_run=True)
                self.assertTrue(abort.success)
            run.assert_not_called()
            privilege.assert_not_called()
            windll.assert_not_called()

    def test_env_var_enables_dry_run(self):
        with mock.patch.dict(os.environ, {"SMART_POWER_DRY_RUN": "1"}), \
                mock.patch.object(windows_ops.subprocess, "run") as run, \
                mock.patch.object(windows_ops, "_enable_shutdown_privilege") as privilege:
            self.assertTrue(SHUTDOWN_ACTION.execute().success)
            self.assertTrue(RESTART_ACTION.execute().success)
            self.assertTrue(SHUTDOWN_ACTION.abort().success)
            run.assert_not_called()
            privilege.assert_not_called()

    def test_env_var_other_values_do_not_enable_dry_run(self):
        for value in ("", "0", "true", "yes"):
            with self.subTest(value=value), mock.patch.dict(os.environ, {"SMART_POWER_DRY_RUN": value}):
                self.assertFalse(windows_ops.dry_run_enabled())
        self.assertTrue(windows_ops.dry_run_enabled(True))

    def test_dry_run_message_shows_the_command(self):
        with mock.patch.dict(os.environ, {"SMART_POWER_DRY_RUN": "1"}):
            self.assertIn("/s /f /t 0", SHUTDOWN_ACTION.execute(force=True).message)
            self.assertIn("/a", SHUTDOWN_ACTION.abort().message)


@mock.patch.dict(os.environ, {"SMART_POWER_DRY_RUN": ""})
class RunTranslationTests(unittest.TestCase):
    def run_shutdown(self, **kwargs):
        with mock.patch.object(windows_ops, "_enable_shutdown_privilege"), \
                mock.patch.object(windows_ops.subprocess, "run", **kwargs) as run:
            result = SHUTDOWN_ACTION.execute(force=False)
        return result, run

    def test_exit_zero_is_success(self):
        result, run = self.run_shutdown(return_value=completed(0))
        self.assertTrue(result.success)
        self.assertFalse(result.blocked)
        argv = run.call_args.args[0]
        self.assertEqual(argv, shutdown_command(False))
        self.assertFalse(run.call_args.kwargs.get("shell", False))
        self.assertIn("timeout", run.call_args.kwargs)
        if os.name == "nt":
            self.assertEqual(run.call_args.kwargs.get("creationflags"), subprocess.CREATE_NO_WINDOW)

    def test_known_block_messages_are_flagged_blocked(self):
        for text in ("This app is preventing shutdown", "unsaved documents", "The operation did not complete"):
            with self.subTest(text=text):
                result, _ = self.run_shutdown(return_value=completed(1, stderr=text))
                self.assertFalse(result.success)
                self.assertTrue(result.blocked)

    def test_access_denied_is_failure_not_blocked(self):
        result, _ = self.run_shutdown(return_value=completed(5, stderr="Access is denied.(5)"))
        self.assertFalse(result.success)
        self.assertFalse(result.blocked)
        self.assertIn("Access is denied", result.message)

    def test_failure_without_output_reports_exit_code(self):
        result, _ = self.run_shutdown(return_value=completed(1314))
        self.assertIn("1314", result.message)

    def test_missing_executable_timeout_and_oserror_never_raise(self):
        for exc, fragment in ((FileNotFoundError("nope"), "not found"),
                              (subprocess.TimeoutExpired("shutdown", 30), "timed out"),
                              (PermissionError("denied"), "failed to start")):
            with self.subTest(exc=type(exc).__name__):
                result, _ = self.run_shutdown(side_effect=exc)
                self.assertFalse(result.success)
                self.assertIn(fragment, result.message)

    def test_force_flag_reaches_the_command(self):
        with mock.patch.object(windows_ops, "_enable_shutdown_privilege"), \
                mock.patch.object(windows_ops.subprocess, "run", return_value=completed(0)) as run:
            RESTART_ACTION.execute(force=True)
        self.assertEqual(run.call_args.args[0], restart_command(True))

    def test_abort_runs_shutdown_dash_a(self):
        with mock.patch.object(windows_ops.subprocess, "run", return_value=completed(0)) as run:
            self.assertTrue(SHUTDOWN_ACTION.abort().success)
            self.assertTrue(RESTART_ACTION.abort().success)
        self.assertEqual(run.call_args.args[0], abort_command())

    def test_abort_with_nothing_pending_reports_failure_cleanly(self):
        with mock.patch.object(windows_ops.subprocess, "run",
                               return_value=completed(1116, stderr="Unable to abort the system shutdown")):
            result = SHUTDOWN_ACTION.abort()
        self.assertFalse(result.success)


@mock.patch.dict(os.environ, {"SMART_POWER_DRY_RUN": ""})
class NativeCallTests(unittest.TestCase):
    def test_lock_calls_lockworkstation(self):
        with mock.patch("ctypes.windll", create=True) as windll:
            windll.user32.LockWorkStation.return_value = 1
            self.assertTrue(LOCK_ACTION.execute().success)
            windll.user32.LockWorkStation.assert_called_once_with()

    def test_lock_declined_by_windows(self):
        with mock.patch("ctypes.windll", create=True) as windll:
            windll.user32.LockWorkStation.return_value = 0
            result = LOCK_ACTION.execute()
        self.assertFalse(result.success)
        self.assertIn("declined", result.message)

    def test_lock_exception_is_translated(self):
        with mock.patch("ctypes.windll", create=True) as windll:
            windll.user32.LockWorkStation.side_effect = OSError("boom")
            result = LOCK_ACTION.execute()
        self.assertFalse(result.success)
        self.assertIn("boom", result.message)

    def test_sleep_calls_setsuspendstate_without_force_or_hibernate(self):
        with mock.patch("ctypes.windll", create=True) as windll:
            windll.powrprof.SetSuspendState.return_value = 1
            self.assertTrue(SLEEP_ACTION.execute().success)
            args = windll.powrprof.SetSuspendState.call_args.args
        self.assertEqual(args[0], False, "must not hibernate")
        self.assertEqual(args[2], False)

    def test_sleep_declined_and_exception(self):
        with mock.patch("ctypes.windll", create=True) as windll:
            windll.powrprof.SetSuspendState.return_value = 0
            self.assertFalse(SLEEP_ACTION.execute().success)
            windll.powrprof.SetSuspendState.side_effect = OSError("x")
            self.assertFalse(SLEEP_ACTION.execute().success)

    def test_lock_and_sleep_have_nothing_to_abort(self):
        self.assertTrue(LOCK_ACTION.abort().success)
        self.assertTrue(SLEEP_ACTION.abort().success)


class RegistryTests(unittest.TestCase):
    def test_four_actions_in_menu_order(self):
        self.assertEqual([a.action_id for a in registry.all_actions()], ["shutdown", "restart", "sleep", "lock"])

    def test_metadata_is_english_and_complete(self):
        for action in registry.all_actions():
            with self.subTest(action=action.action_id):
                self.assertTrue(action.display_name.isascii() and action.display_name)
                self.assertTrue(action.description.isascii() and action.description)
                self.assertEqual(action.is_supported()[0], True)

    def test_destructive_flags(self):
        flags = {a.action_id: a.is_destructive for a in registry.all_actions()}
        self.assertEqual(flags, {"shutdown": True, "restart": True, "sleep": False, "lock": False})

    def test_get_unknown_action_raises_keyerror(self):
        with self.assertRaises(KeyError):
            registry.get("hibernate")

    def test_registered_ids_match_model_enum(self):
        from src.smart_power.core.models import PowerActionType
        self.assertEqual({a.action_id for a in registry.all_actions()}, {t.value for t in PowerActionType})

    def test_every_action_implements_the_contract(self):
        for action in registry.all_actions():
            for attr in ("action_id", "display_name", "description", "is_destructive"):
                self.assertTrue(hasattr(action, attr), (action, attr))
            for method in ("is_supported", "execute", "abort"):
                self.assertTrue(callable(getattr(action, method)), (action, method))


if __name__ == "__main__":
    unittest.main()
