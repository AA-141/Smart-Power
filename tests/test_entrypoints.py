"""CLI dispatch, error boundary, source/asset/README hygiene, and launch commands."""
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


class EntrypointAndCliTests(unittest.TestCase):
    def call_main(self, argv=None, **patch):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("src.smart_power.tui.app.run", **patch), redirect_stdout(out), redirect_stderr(err):
            code = main_module.main([] if argv is None else argv)
        return code, out.getvalue() + err.getvalue()

    def test_exit_codes_keyboard_interrupt_and_error_boundary(self):
        self.assertEqual(self.call_main(return_value=0)[0], 0)
        self.assertEqual(self.call_main(return_value=1)[0], 1)
        self.assertEqual(self.call_main(side_effect=KeyboardInterrupt), (0, ""))

        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "SmartPower" / "smart_power.log"
            with mock.patch.dict(os.environ, {"LOCALAPPDATA": tmp}):
                code, output = self.call_main(side_effect=RuntimeError("kaput"))
            self.assertEqual(code, 1)
            self.assertIn("kaput", output)
            self.assertIn("Log file:", output)
            self.assertNotIn("Traceback", output)
            self.assertTrue(log_file.exists() and "Traceback" in log_file.read_text(encoding="utf-8"))

    def test_cli_flags_worker_dispatch_and_frozen_error_pause(self):
        for flag in ("--version", "-V"):
            out = io.StringIO()
            with mock.patch("src.smart_power.tui.app.run") as run_mock, redirect_stdout(out):
                self.assertEqual(main_module.main([flag]), 0)
            self.assertEqual(out.getvalue().strip(), f"Smart Power {smart_power.__version__}")
            run_mock.assert_not_called()

        seen = {}
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SMART_POWER_DRY_RUN", None)
            code, _ = self.call_main(["--dry-run"], side_effect=lambda: (seen.update(v=os.environ.get("SMART_POWER_DRY_RUN")), 0)[1])
        self.assertEqual((code, seen.get("v")), (0, "1"))

        with mock.patch("src.smart_power.worker.worker_main", return_value=0) as wm, \
                mock.patch.dict(sys.modules, {"src.smart_power.tui.app": None}):
            self.assertEqual(main_module.main(["--worker", "--schedule-id", "s1"]), 0)
        wm.assert_called_once_with(["--schedule-id", "s1"])

        code, out = self.call_main(["--bogus"])
        self.assertEqual(code, 2)
        self.assertIn("Usage: SmartPower", out)

        with tempfile.TemporaryDirectory() as tmp:
            for is_tty, expected_calls in ((True, 1), (False, 0)):
                with mock.patch.dict(os.environ, {"LOCALAPPDATA": tmp}), \
                        mock.patch.object(sys, "frozen", True, create=True), \
                        mock.patch.object(sys, "stdin", mock.Mock(isatty=mock.Mock(return_value=is_tty))), \
                        mock.patch("builtins.input", return_value="") as inp:
                    self.assertEqual(self.call_main(side_effect=RuntimeError("boom"))[0], 1)
                self.assertEqual(inp.call_count, expected_calls)


class RepoHygieneTests(unittest.TestCase):
    def test_version_assets_gitignore_and_pure_ascii_python_files(self):
        self.assertEqual(smart_power.__version__, "0.3.0")
        self.assertTrue((ROOT / "assets" / "logo.png").is_file())
        self.assertTrue((ROOT / "assets" / "smart_power.ico").is_file())
        self.assertFalse((ROOT / "Image.png").exists())

        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for pat in ("__pycache__/", "*.py[cod]", "*.bak", ".venv-build/", "build/", "dist/"):
            self.assertIn(pat, ignore)

        offenders = [str(p.relative_to(ROOT)) for folder in ("src", "tests", "packaging")
                     for p in (ROOT / folder).rglob("*.py") if not p.read_bytes().isascii()]
        self.assertEqual(offenders, [])

    def test_readme_constraints_and_out_of_scope_guard(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        lines = readme.splitlines()
        control_rows = [l for l in lines if l.startswith("| ") and not l.startswith("| Context") and not l.startswith("|---")]
        self.assertIn("assets/logo.png", readme)
        self.assertIn("SmartScreen", readme)
        self.assertIn("SHA256SUMS.txt", readme)
        self.assertLessEqual(len(lines), 104)
        self.assertLessEqual(len(control_rows), 15)

        for path in [ROOT / "README.md", ROOT / ".specify" / "memory" / "constitution.md", *(ROOT / "specs").rglob("*.md")]:
            text = path.read_text(encoding="utf-8").lower()
            for word in ("hibernate", "sign-out", "sign out", "signout"):
                self.assertNotIn(word, text, f"{path.relative_to(ROOT)} mentions {word}")


class CommandLineTests(unittest.TestCase):
    def _env(self, tmp, pythonpath=None):
        env = dict(os.environ, LOCALAPPDATA=tmp, SMART_POWER_DRY_RUN="1")
        env.pop("PYTHONPATH", None)
        if pythonpath:
            env["PYTHONPATH"] = pythonpath
        return env

    def test_worker_help_and_documented_source_launch_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = subprocess.run([sys.executable, "-m", "smart_power.worker", "--help"], cwd=str(ROOT),
                                 env=self._env(tmp, str(ROOT / "src")), capture_output=True, text=True, timeout=30)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("--schedule-id", res.stdout)

            procs = {
                "src.smart_power": subprocess.Popen([sys.executable, "-m", "src.smart_power"], cwd=str(ROOT),
                                                    env=self._env(tmp), stdin=subprocess.DEVNULL,
                                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True),
                "smart_power": subprocess.Popen([sys.executable, "-m", "smart_power"], cwd=str(ROOT),
                                                env=self._env(tmp, str(ROOT / "src")), stdin=subprocess.DEVNULL,
                                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True),
            }
            time.sleep(3)
            for name, proc in procs.items():
                alive = proc.poll() is None
                if alive:
                    proc.kill()
                out, _ = proc.communicate(timeout=10)
                self.assertTrue(alive, f"{name} exited early:\n{out[-400:]}")
                self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
