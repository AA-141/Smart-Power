"""Interactive TUI controller with synchronous Windows keyboard input."""
from __future__ import annotations

import math
import os
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import List, Optional

from rich.console import Console
from rich.live import Live

from ..actions import registry
from ..actions.base import PowerActionHandler
from ..core import logging_utils, storage, timing
from ..core.models import ActiveSchedule, PowerActionType, ScheduleMode, ScheduleStatus
from . import theme, views

try:
    import msvcrt
except ImportError:  # pragma: no cover - non-Windows fallback for tests
    msvcrt = None


class Screen(Enum):
    MAIN_MENU = "main_menu"
    EDIT_MENU = "edit_menu"
    EDIT_MODE_SELECT = "edit_mode_select"
    TIME_INPUT = "time_input"
    ACTION_SELECT = "action_select"
    REVIEW = "review"
    CONFLICT = "conflict"
    ACTIVE = "active"
    CONFIRM_CANCEL = "confirm_cancel"
    EXIT = "exit"


@dataclass
class PendingScheduleDraft:
    mode: ScheduleMode = ScheduleMode.RELATIVE
    duration_seconds: Optional[float] = None
    exact_target: Optional[datetime] = None
    action: Optional[PowerActionHandler] = None
    editing_schedule_id: Optional[str] = None
    edit_kind: Optional[str] = None
    rollover_notice: str = ""


def _worker_executable() -> str:
    if os.name == "nt":
        candidate = Path(sys.executable).with_name("pythonw.exe")
        if candidate.exists():
            return str(candidate)
    return sys.executable


def _project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _read_key(timeout: float = 0.1) -> str:
    if msvcrt is None:
        time.sleep(timeout)
        return ""
    end = time.time() + timeout
    while time.time() < end:
        if msvcrt.kbhit():
            ch = msvcrt.getwch()
            if ch == "\x03":
                raise KeyboardInterrupt
            if ch in ("\x00", "\xe0"):
                extra = msvcrt.getwch()
                mapping = {"H": "UP", "P": "DOWN", "K": "LEFT", "M": "RIGHT"}
                return mapping.get(extra, "")
            if ch in ("\r", "\n"):
                return "ENTER"
            if ch == "\x1b":
                return "ESC"
            return ch
        time.sleep(0.02)
    return ""


class SmartPowerApp:
    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()
        self.actions: List[PowerActionHandler] = registry.all_actions()

    def run(self) -> int:
        try:
            return self._loop()
        except KeyboardInterrupt:
            return 0
        except Exception as exc:
            log_path = logging_utils.log_exception("tui", exc)
            self.console.print(views.error_panel(f"Unexpected error: {exc}", log_path=log_path))
            self.console.print("[dim]Press any key to exit.[/dim]")
            _read_key(timeout=30)
            return 1

    def _loop(self) -> int:
        existing = storage.prune_stale_state()
        active: Optional[ActiveSchedule] = None
        conflict: Optional[ActiveSchedule] = None
        draft: Optional[PendingScheduleDraft] = None

        if existing is not None and existing.is_live:
            active = existing
            screen = Screen.ACTIVE
        else:
            if existing is not None and not existing.is_live:
                self._show_finished_schedule(existing)
            screen = Screen.MAIN_MENU

        menu_index = 0
        edit_index = 0
        edit_mode_index = 0
        action_index = 0
        time_text = ""
        time_error = ""

        while screen != Screen.EXIT:
            if screen == Screen.MAIN_MENU:
                self.console.clear()
                self.console.print(views.main_menu(menu_index))
                key = _read_key(timeout=30)
                if key in ("q", "Q", "ESC"):
                    screen = Screen.EXIT
                elif key == "UP":
                    menu_index = (menu_index - 1) % 3
                elif key == "DOWN":
                    menu_index = (menu_index + 1) % 3
                elif key == "ENTER":
                    if menu_index == 2:
                        screen = Screen.EXIT
                    else:
                        mode = ScheduleMode.RELATIVE if menu_index == 0 else ScheduleMode.EXACT
                        draft = PendingScheduleDraft(mode=mode)
                        time_text, time_error = "", ""
                        action_index = 0
                        screen = Screen.TIME_INPUT

            elif screen == Screen.EDIT_MENU:
                if not self._edit_source_live(draft):
                    draft, active = None, None
                    screen = Screen.MAIN_MENU
                    continue
                self.console.clear()
                self.console.print(views.edit_menu(edit_index))
                key = _read_key(timeout=1.0)
                if not key:
                    continue
                if key == "ESC":
                    draft = None
                    screen = Screen.ACTIVE
                elif key == "UP":
                    edit_index = (edit_index - 1) % 3
                elif key == "DOWN":
                    edit_index = (edit_index + 1) % 3
                elif key == "ENTER":
                    if not self._edit_source_live(draft):
                        draft, active = None, None
                        screen = Screen.MAIN_MENU
                        continue
                    if edit_index == 0:
                        if active is not None:
                            draft = self._start_edit_draft(active)
                        draft.edit_kind = "time"
                        edit_mode_index = 0 if draft.mode == ScheduleMode.RELATIVE else 1
                        screen = Screen.EDIT_MODE_SELECT
                    elif edit_index == 1:
                        if active is not None:
                            draft = self._start_edit_draft(active)
                        draft.edit_kind = "action"
                        action_index = 0
                        screen = Screen.ACTION_SELECT
                    else:
                        draft = None
                        screen = Screen.ACTIVE

            elif screen == Screen.EDIT_MODE_SELECT:
                if not self._edit_source_live(draft):
                    draft, active = None, None
                    screen = Screen.MAIN_MENU
                    continue
                self.console.clear()
                self.console.print(views.edit_mode_menu(edit_mode_index))
                key = _read_key(timeout=1.0)
                if not key:
                    continue
                if key == "ESC":
                    screen = Screen.EDIT_MENU
                elif key == "UP":
                    edit_mode_index = (edit_mode_index - 1) % 2
                elif key == "DOWN":
                    edit_mode_index = (edit_mode_index + 1) % 2
                elif key == "ENTER":
                    if not self._edit_source_live(draft):
                        draft, active = None, None
                        screen = Screen.MAIN_MENU
                        continue
                    draft.mode = ScheduleMode.RELATIVE if edit_mode_index == 0 else ScheduleMode.EXACT
                    draft.duration_seconds = None
                    draft.exact_target = None
                    draft.rollover_notice = ""
                    time_text, time_error = "", ""
                    screen = Screen.TIME_INPUT

            elif screen == Screen.TIME_INPUT:
                if draft is None:
                    screen = Screen.MAIN_MENU
                    continue
                if not self._edit_source_live(draft):
                    draft, active = None, None
                    screen = Screen.MAIN_MENU
                    continue
                relative = draft.mode == ScheduleMode.RELATIVE
                title = "RELATIVE DURATION" if relative else "EXACT CLOCK TIME"
                prompt = "Duration (minutes/hours):" if relative else "Clock time:"
                example = "25, 25m, 2h" if relative else "15:30 or 3:30 PM"
                self.console.clear()
                self.console.print(views.text_input(title, prompt, time_text, time_error, example))
                key = _read_key(timeout=1.0 if draft.editing_schedule_id else 60)
                if not key or key in ("UP", "DOWN", "LEFT", "RIGHT"):
                    continue
                if key == "ESC":
                    if draft.editing_schedule_id and draft.edit_kind == "time":
                        screen = Screen.EDIT_MODE_SELECT
                    else:
                        draft = None
                        screen = Screen.MAIN_MENU
                elif key == "\x08":
                    time_text = time_text[:-1]
                    time_error = ""
                elif key == "ENTER":
                    if not self._edit_source_live(draft):
                        draft, active = None, None
                        screen = Screen.MAIN_MENU
                        continue
                    if relative:
                        ok, message, seconds = timing.parse_relative_duration(time_text)
                        if not ok:
                            time_error = message
                            continue
                        draft.duration_seconds = seconds
                        draft.exact_target = None
                        draft.rollover_notice = ""
                    else:
                        ok, extra, target = timing.parse_exact_time(time_text)
                        if not ok:
                            time_error = extra
                            continue
                        draft.exact_target = target
                        draft.duration_seconds = None
                        draft.rollover_notice = ""
                        if extra and target is not None:
                            self.console.clear()
                            self.console.print(views.info_panel(
                                "ROLLOVER",
                                [f"Scheduled for Tomorrow at {timing.format_clock_time(target)}."],
                            ))
                            _read_key(timeout=2)
                    if draft.editing_schedule_id and draft.edit_kind == "time":
                        screen = Screen.REVIEW
                    else:
                        action_index = 0
                        screen = Screen.ACTION_SELECT
                elif len(key) == 1 and key.isprintable() and len(time_text) < 24:
                    time_text += key
                    time_error = ""

            elif screen == Screen.ACTION_SELECT:
                if draft is None:
                    screen = Screen.MAIN_MENU
                    continue
                if not self._edit_source_live(draft):
                    draft, active = None, None
                    screen = Screen.MAIN_MENU
                    continue
                self.console.clear()
                self.console.print(views.action_menu(self.actions, action_index))
                key = _read_key(timeout=1.0 if draft.editing_schedule_id else 60)
                if not key:
                    continue
                if key == "ESC":
                    if draft.editing_schedule_id and draft.edit_kind == "action":
                        screen = Screen.EDIT_MENU
                    else:
                        screen = Screen.TIME_INPUT
                elif key == "UP":
                    action_index = (action_index - 1) % len(self.actions)
                elif key == "DOWN":
                    action_index = (action_index + 1) % len(self.actions)
                elif key == "ENTER":
                    if not self._edit_source_live(draft):
                        draft, active = None, None
                        screen = Screen.MAIN_MENU
                        continue
                    draft.action = self.actions[action_index]
                    draft.rollover_notice = ""
                    screen = Screen.REVIEW

            elif screen == Screen.REVIEW:
                if draft is None or draft.action is None:
                    screen = Screen.MAIN_MENU
                    continue
                if not self._edit_source_live(draft):
                    draft, active = None, None
                    screen = Screen.MAIN_MENU
                    continue
                preview_now = datetime.now()
                if draft.mode == ScheduleMode.RELATIVE and draft.duration_seconds is not None:
                    seconds = draft.duration_seconds
                    target = timing.target_from_duration(seconds, preview_now)
                else:
                    target = draft.exact_target or preview_now
                    seconds = max(0.0, (target - preview_now).total_seconds())
                self.console.clear()
                self.console.print(views.review_panel(
                    draft.action, target, seconds, rollover_notice=draft.rollover_notice
                ))
                key = _read_key(timeout=1.0 if draft.editing_schedule_id else 120)
                if not key:
                    continue
                if key in ("n", "N", "ESC"):
                    draft.rollover_notice = ""
                    if draft.editing_schedule_id and draft.edit_kind == "time":
                        screen = Screen.TIME_INPUT
                    else:
                        screen = Screen.ACTION_SELECT
                elif key in ("ENTER", "y", "Y"):
                    live_existing: Optional[ActiveSchedule] = None
                    if draft.editing_schedule_id is not None:
                        live_existing = storage.prune_stale_state()
                        if (live_existing is None
                                or live_existing.schedule_id != draft.editing_schedule_id
                                or not live_existing.is_live):
                            if (live_existing is not None
                                    and live_existing.schedule_id == draft.editing_schedule_id
                                    and not live_existing.is_live):
                                storage.clear_state()
                            draft, active = None, None
                            screen = Screen.MAIN_MENU
                            continue
                    now = datetime.now()
                    if draft.mode == ScheduleMode.RELATIVE and draft.duration_seconds is not None:
                        final_target = timing.target_from_duration(draft.duration_seconds, now)
                    else:
                        final_target = draft.exact_target or now
                        if final_target <= now:
                            if draft.editing_schedule_id is not None and draft.edit_kind == "action":
                                draft = None
                                active = live_existing
                                screen = Screen.ACTIVE
                                continue
                            while final_target <= now:
                                final_target += timedelta(days=1)
                            draft.exact_target = final_target
                            draft.rollover_notice = (
                                f"Selected time passed. Updated to Tomorrow at "
                                f"{timing.format_clock_time(final_target)}. Confirm again."
                            )
                            continue
                    if draft.editing_schedule_id is not None and live_existing is not None:
                        self._stop_schedule(live_existing, show_panel=False)
                    else:
                        live_existing = storage.prune_stale_state()
                        if live_existing is not None and live_existing.is_live:
                            conflict = live_existing
                            screen = Screen.CONFLICT
                            continue
                    schedule = ActiveSchedule(
                        schedule_id=f"sp-{uuid.uuid4().hex[:8]}",
                        action=PowerActionType(draft.action.action_id),
                        mode=draft.mode,
                        target_time_iso=final_target.isoformat(timespec="seconds"),
                        created_at_iso=now.isoformat(timespec="seconds"),
                        status=ScheduleStatus.ARMED,
                    )
                    storage.save_state(schedule)
                    if self.spawn_worker(schedule):
                        active = storage.load_state() or schedule
                        draft = None
                        screen = Screen.ACTIVE
                    else:
                        active = None
                        draft = None
                        screen = Screen.MAIN_MENU

            elif screen == Screen.CONFLICT:
                if conflict is None:
                    screen = Screen.MAIN_MENU
                    continue
                self.console.clear()
                self.console.print(views.conflict_panel(conflict, self.actions))
                key = _read_key(timeout=60)
                if not key:
                    continue
                key_up = key.upper() if len(key) == 1 else key
                if key_up == "E":
                    active = conflict
                    draft = self._start_edit_draft(active)
                    edit_index = 0
                    screen = Screen.EDIT_MENU
                elif key_up == "C":
                    active = conflict
                    screen = Screen.CONFIRM_CANCEL
                elif key_up in ("V", "ESC"):
                    active = conflict
                    draft = None
                    screen = Screen.ACTIVE

            elif screen == Screen.ACTIVE:
                if active is None:
                    screen = Screen.MAIN_MENU
                    continue
                screen, active, draft = self._run_active_screen(active)
                if screen == Screen.EDIT_MENU:
                    edit_index = 0

            elif screen == Screen.CONFIRM_CANCEL:
                if active is None:
                    screen = Screen.MAIN_MENU
                    continue
                self.console.clear()
                self.console.print(views.confirm_panel(
                    "CANCEL SCHEDULE",
                    f"Cancel the scheduled {active.action.value}?",
                ))
                key = _read_key(timeout=30)
                if not key:
                    continue
                key_up = key.upper() if len(key) == 1 else key
                if key_up in ("Y", "ENTER"):
                    self.cancel_schedule(active)
                    active = None
                    draft = None
                    screen = Screen.MAIN_MENU
                else:
                    screen = Screen.ACTIVE

        return 0

    def _start_edit_draft(self, schedule: ActiveSchedule) -> PendingScheduleDraft:
        action = registry.get(schedule.action.value)
        return PendingScheduleDraft(
            mode=schedule.mode,
            duration_seconds=None,
            exact_target=schedule.target_datetime,
            action=action,
            editing_schedule_id=schedule.schedule_id,
            edit_kind=None,
            rollover_notice="",
        )

    def _edit_source_live(self, draft: Optional[PendingScheduleDraft]) -> bool:
        if draft is None or draft.editing_schedule_id is None:
            return True
        current = storage.prune_stale_state()
        if current is not None and current.schedule_id == draft.editing_schedule_id and current.is_live:
            return True
        if current is not None and current.schedule_id == draft.editing_schedule_id and not current.is_live:
            storage.clear_state()
        return False

    def _show_finished_schedule(self, schedule: ActiveSchedule) -> None:
        if schedule.status == ScheduleStatus.CANCELLED:
            storage.clear_state()
            return
        detail = schedule.error_message or f"Final status: {schedule.status.value}."
        is_failed = schedule.status == ScheduleStatus.FAILED
        self.console.clear()
        self.console.print(views.info_panel(
            "SCHEDULE FINISHED",
            [detail],
            style=f"bold {theme.ERROR_RED}" if is_failed else "",
            log_path=logging_utils.default_log_path() if is_failed else None,
        ))
        storage.clear_state()
        _read_key(timeout=8)

    def _run_active_screen(
        self, schedule: ActiveSchedule
    ) -> tuple[Screen, Optional[ActiveSchedule], Optional[PendingScheduleDraft]]:
        now = datetime.now()
        last_key = (math.ceil(max(0.0, schedule.remaining_seconds(now))), schedule.status)
        with Live(views.countdown_panel(schedule, self.actions, now), console=self.console,
                  auto_refresh=False, screen=False) as live:
            while True:
                current = storage.load_state()
                if current is None or current.schedule_id != schedule.schedule_id:
                    live.stop()
                    self.console.clear()
                    self.console.print(views.info_panel("SCHEDULE ENDED", ["No active schedule remains."]))
                    _read_key(timeout=5)
                    return Screen.MAIN_MENU, None, None
                if not current.is_live:
                    live.stop()
                    self._show_finished_schedule(current)
                    return Screen.MAIN_MENU, None, None
                now = datetime.now()
                render_key = (math.ceil(max(0.0, current.remaining_seconds(now))), current.status)
                if render_key != last_key:
                    live.update(views.countdown_panel(current, self.actions, now), refresh=True)
                    last_key = render_key
                key = _read_key(timeout=0.08)
                if not key:
                    continue
                key_up = key.upper() if len(key) == 1 else key
                if key_up == "Q":
                    return Screen.EXIT, current, None
                if key_up == "E":
                    return Screen.EDIT_MENU, current, self._start_edit_draft(current)
                if key_up in ("C", "ESC"):
                    return Screen.CONFIRM_CANCEL, current, None

    def spawn_worker(self, schedule: ActiveSchedule) -> bool:
        cmd = [_worker_executable(), "-m", "smart_power.worker",
               "--schedule-id", schedule.schedule_id,
               "--action", schedule.action.value,
               "--target", schedule.target_time_iso,
               "--mode", schedule.mode.value]
        env = dict(os.environ)
        src_dir = str(_project_root() / "src")
        if env.get("PYTHONPATH"):
            env["PYTHONPATH"] = src_dir + os.pathsep + env["PYTHONPATH"]
        else:
            env["PYTHONPATH"] = src_dir
        kwargs = {
            "cwd": str(_project_root()),
            "env": env,
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "close_fds": True,
        }
        if os.name == "nt":
            # Avoid DETACHED_PROCESS + CREATE_NO_WINDOW conflict so Windows never opens a console.
            kwargs["creationflags"] = (
                getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            )
        else:
            kwargs["start_new_session"] = True
        try:
            proc = subprocess.Popen(cmd, **kwargs)
            schedule.worker_pid = proc.pid
            storage.save_state(schedule)
            return True
        except Exception as exc:
            log_path = logging_utils.log_exception("spawn_worker", exc)
            storage.clear_state()
            self.console.clear()
            self.console.print(views.error_panel(f"Could not start background worker: {exc}", log_path=log_path))
            _read_key(timeout=10)
            return False

    def _stop_schedule(self, schedule: ActiveSchedule, show_panel: bool) -> None:
        try:
            action = registry.get(schedule.action.value)
            action.abort(dry_run=False)
        except Exception:
            pass
        pid = schedule.worker_pid
        if pid and pid != os.getpid():
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                                   capture_output=True, timeout=10,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                else:
                    os.kill(int(pid), 15)
            except Exception:
                pass
        storage.clear_state()
        if show_panel:
            self.console.clear()
            self.console.print(views.info_panel("CANCELLED", ["Schedule cancelled successfully."]))
            _read_key(timeout=4)

    def cancel_schedule(self, schedule: ActiveSchedule) -> None:
        self._stop_schedule(schedule, show_panel=True)


def run() -> int:
    return SmartPowerApp().run()
