"""Shared test helpers: isolated state file, schedule factory, dead/live PIDs."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from src.smart_power.core import storage
from src.smart_power.core.models import ActiveSchedule, PowerActionType, ScheduleMode, ScheduleStatus

ROOT = Path(__file__).resolve().parents[1]


def make_schedule(action=PowerActionType.SHUTDOWN, seconds_from_now=-1, status=ScheduleStatus.ARMED,
                  pid=None, schedule_id="test-schedule", mode=ScheduleMode.RELATIVE, **extra):
    now = datetime.now()
    return ActiveSchedule(
        schedule_id=schedule_id,
        action=action,
        mode=mode,
        target_time_iso=(now + timedelta(seconds=seconds_from_now)).isoformat(timespec="seconds"),
        created_at_iso=now.isoformat(timespec="seconds"),
        status=status,
        worker_pid=pid if pid is not None else os.getpid(),
        **extra,
    )


def dead_pid() -> int:
    """PID of a process that has just exited."""
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


class IsolatedStateTestCase(unittest.TestCase):
    """Redirects state and diagnostic log paths to temp dirs and forces dry-run."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        state_dir = Path(self._tmp.name) / "state"
        state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = state_dir / "state.json"
        self.local_app_data = Path(self._tmp.name) / "localappdata"
        self.local_app_data.mkdir(parents=True, exist_ok=True)
        self.log_path = self.local_app_data / "SmartPower" / "smart_power.log"
        patcher = mock.patch.object(storage, "default_state_path", return_value=self.state_path)
        patcher.start()
        self.addCleanup(patcher.stop)
        env = mock.patch.dict(os.environ, {
            "SMART_POWER_DRY_RUN": "1",
            "LOCALAPPDATA": str(self.local_app_data),
        })
        env.start()
        self.addCleanup(env.stop)
