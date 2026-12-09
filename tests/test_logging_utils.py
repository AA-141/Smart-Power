"""core.logging_utils: rotating UTF-8 diagnostic logging under LOCALAPPDATA (FR-006)."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.smart_power.core import logging_utils


class LogPathTests(unittest.TestCase):
    def test_default_log_path_uses_localappdata(self):
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\tester\AppData\Local"}):
            self.assertEqual(
                logging_utils.default_log_path(),
                Path(r"C:\Users\tester\AppData\Local") / "SmartPower" / "smart_power.log",
            )

    def test_default_log_path_falls_back_to_home(self):
        env = {k: v for k, v in os.environ.items() if k != "LOCALAPPDATA"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(
                logging_utils.default_log_path(),
                Path.home() / ".smartpower" / "smart_power.log",
            )


class LoggingBehaviorTests(unittest.TestCase):
    def test_log_error_creates_parent_dirs_and_formats_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "nested" / "smart_power.log"
            returned = logging_utils.log_error("worker", "Shutdown failed: Access is denied.", path=log_file)
            self.assertEqual(returned, log_file)
            self.assertTrue(log_file.exists())
            content = log_file.read_text(encoding="utf-8")
            self.assertIn("[ERROR]", content)
            self.assertIn("[worker]", content)
            self.assertIn("Shutdown failed: Access is denied.", content)

    def test_log_exception_writes_traceback_to_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "smart_power.log"
            try:
                raise RuntimeError("boom inside worker")
            except RuntimeError as exc:
                returned = logging_utils.log_exception("worker", exc, path=log_file)
            self.assertEqual(returned, log_file)
            content = log_file.read_text(encoding="utf-8")
            self.assertIn("[ERROR]", content)
            self.assertIn("[worker]", content)
            self.assertIn("boom inside worker", content)
            self.assertIn("Traceback", content)

    def test_log_rotates_at_max_bytes_with_two_backups(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "smart_power.log"
            with mock.patch.object(logging_utils, "MAX_LOG_BYTES", 256):
                for idx in range(25):
                    logging_utils.log_error("test", f"entry-{idx} " + ("x" * 60), path=log_file)
            self.assertTrue(log_file.exists())
            self.assertTrue((Path(tmp) / "smart_power.log.1").exists())
            self.assertTrue((Path(tmp) / "smart_power.log.2").exists())
            self.assertFalse((Path(tmp) / "smart_power.log.3").exists())

    def test_logging_constants_match_design_contract(self):
        self.assertEqual(logging_utils.MAX_LOG_BYTES, 512 * 1024)
        self.assertEqual(logging_utils.BACKUP_COUNT, 2)


if __name__ == "__main__":
    unittest.main()
