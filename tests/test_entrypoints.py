"""Entry points, error boundary (FR-015), English-only source (FR-014), documented commands."""
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from src import smart_power
from src.smart_power import main as main_module
from tests.helpers import ROOT


class ErrorBoundaryTests(unittest.TestCase):
    def call_main(self, **patch):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("src.smart_power.tui.app.run", **patch), redirect_stdout(out), redirect_stderr(err):
            code = main_module.main([])
        return code, out.getvalue() + err.getvalue()

    def test_returns_app_exit_code(self):
        self.assertEqual(self.call_main(return_value=0)[0], 0)
        self.assertEqual(self.call_main(return_value=1)[0], 1)

    def test_keyboard_interrupt_exits_quietly(self):
        code, output = self.call_main(side_effect=KeyboardInterrupt)
        self.assertEqual(code, 0)
        self.assertEqual(output, "")

    def test_unexpected_error_shows_clean_english_message_and_logs_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "SmartPower" / "smart_power.log"
            with mock.patch.dict(os.environ, {"LOCALAPPDATA": tmp}):
                code, output = self.call_main(side_effect=RuntimeError("kaput"))
            self.assertEqual(code, 1)
            self.assertIn("kaput", output)
            self.assertIn("No power action was executed", output)
            self.assertIn("Log file:", output)
            self.assertIn(str(log_file), output)
            self.assertNotIn("Traceback", output)
            self.assertTrue(log_file.exists())
            log_text = log_file.read_text(encoding="utf-8")
            self.assertIn("kaput", log_text)
            self.assertIn("Traceback", log_text)


class SourceHygieneTests(unittest.TestCase):
    def test_release_version_is_0_1_1(self):
        self.assertEqual(smart_power.__version__, "0.1.1")

    def test_source_files_are_ascii_only(self):
        offenders = []
        for path in (ROOT / "src").rglob("*.py"):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if not line.isascii():
                    offenders.append(f"{path.relative_to(ROOT)}:{number}")
        self.assertEqual(offenders, [])

    def test_no_python_bytecode_or_backups_would_be_committed(self):
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for pattern in ("__pycache__/", "*.py[cod]", "*.bak"):
            self.assertIn(pattern, ignore)

    def test_constitution_and_specs_do_not_promise_out_of_scope_actions(self):
        for path in [ROOT / ".specify" / "memory" / "constitution.md", *(ROOT / "specs").rglob("*.md")]:
            text = path.read_text(encoding="utf-8").lower()
            for word in ("hibernate", "sign-out", "sign out", "signout"):
                self.assertNotIn(word, text, f"{path.relative_to(ROOT)} mentions {word}")


class CommandLineTests(unittest.TestCase):
    def env(self, tmp, pythonpath=None):
        env = dict(os.environ, LOCALAPPDATA=tmp, SMART_POWER_DRY_RUN="1")
        env.pop("PYTHONPATH", None)
        if pythonpath:
            env["PYTHONPATH"] = pythonpath
        return env

    def test_worker_module_runs_with_documented_pythonpath(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, "-m", "smart_power.worker", "--help"], cwd=str(ROOT),
                                    env=self.env(tmp, str(ROOT / "src")), capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--schedule-id", result.stdout)

    def test_documented_launch_commands_start_the_tui(self):
        commands = {
            "README: python -m src.smart_power": ([sys.executable, "-m", "src.smart_power"], None),
            "README: PYTHONPATH=src python -m smart_power": ([sys.executable, "-m", "smart_power"], str(ROOT / "src")),
        }
        with tempfile.TemporaryDirectory() as tmp:
            procs = {name: subprocess.Popen(cmd, cwd=str(ROOT), env=self.env(tmp, path), stdin=subprocess.DEVNULL,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                     for name, (cmd, path) in commands.items()}
            time.sleep(5)
            results = {}
            for name, proc in procs.items():
                still_running = proc.poll() is None
                if still_running:
                    proc.kill()
                output, _ = proc.communicate(timeout=10)
                results[name] = (still_running, output)
        for name, (still_running, output) in results.items():
            with self.subTest(command=name):
                self.assertTrue(still_running, f"exited early:\n{output[-600:]}")
                self.assertNotIn("Traceback", output)


if __name__ == "__main__":
    unittest.main()
