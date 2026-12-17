"""Interactive v0.2.0 TUI controller with flat 6-screen hub and animated Home dashboard."""
from __future__ import annotations

import ctypes
import math
import os
import subprocess
import sys
import time
import unicodedata
import uuid
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from rich.console import Console
from rich.live import Live

from ..actions import registry
from ..actions.base import PowerActionHandler
from ..core import logging_utils, storage, timing
from ..core.models import ActiveSchedule, PowerActionType, ScheduleMode, ScheduleStatus
from . import composer, theme, views
from .composer import ComposerDraft

try:
    import msvcrt
except ImportError:  # pragma: no cover - non-Windows fallback for tests
    msvcrt = None

VK_SHIFT = 0x10
_PERSIAN_SHORTCUT_FALLBACK = {
    "\u0636": "Q",
    "\u062b": "E",
    "\u0632": "C",
    "\u062f": "N",
    "\u0626": "M",
    "\u063a": "Y",
    "\u0631": "V",
}


class Screen(Enum):
    HOME = "home"
    SETUP = "setup"
    REVIEW = "review"
    CONFLICT = "conflict"
    CONFIRM_CANCEL = "confirm_cancel"
    EXIT = "exit"


def _worker_executable() -> str:
    if os.name == "nt":
        candidate = Path(sys.executable).with_name("pythonw.exe")
        if candidate.exists():
            return str(candidate)
    return sys.executable


def _project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _worker_launch_spec(schedule: ActiveSchedule) -> Tuple[List[str], Dict[str, str], str]:
    worker_args = [
        "--schedule-id", schedule.schedule_id,
        "--action", schedule.action.value,
        "--target", schedule.target_time_iso,
        "--mode", schedule.mode.value,
    ]
    env = dict(os.environ)
    if getattr(sys, "frozen", False):
        exe_path = Path(sys.executable).resolve()
        cmd = [sys.executable, "--worker", *worker_args]
        # Reset PyInstaller env so the detached worker extracts to an independent _MEI directory.
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        return cmd, env, str(exe_path.parent)
    cmd = [_worker_executable(), "-m", "smart_power.worker", *worker_args]
    src_dir = str(_project_root() / "src")
    env["PYTHONPATH"] = src_dir + os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else src_dir
    return cmd, env, str(_project_root())


def _is_shift_pressed() -> bool:
    if os.name != "nt":
        return False
    try:
        return bool(ctypes.windll.user32.GetKeyState(VK_SHIFT) & 0x8000)
    except Exception:
        return False


def _vk_lookup_latin(ch: str) -> Optional[str]:
    if os.name != "nt":
        return None
    try:
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.argtypes = []
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        user32.GetWindowThreadProcessId.restype = ctypes.c_uint32
        user32.GetKeyboardLayout.argtypes = [ctypes.c_uint32]
        user32.GetKeyboardLayout.restype = ctypes.c_void_p
        user32.GetKeyboardLayoutList.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]
        user32.GetKeyboardLayoutList.restype = ctypes.c_int
        user32.VkKeyScanExW.argtypes = [ctypes.c_wchar, ctypes.c_void_p]
        user32.VkKeyScanExW.restype = ctypes.c_short

        hkls: List[int] = []
        hwnd = user32.GetForegroundWindow()
        if hwnd:
            tid = user32.GetWindowThreadProcessId(hwnd, None)
            fg_hkl = user32.GetKeyboardLayout(tid)
            if fg_hkl:
                hkls.append(int(fg_hkl))
        count = user32.GetKeyboardLayoutList(0, None)
        if count > 0:
            buf = (ctypes.c_void_p * count)()
            got = user32.GetKeyboardLayoutList(count, buf)
            for idx in range(got):
                hkl = int(buf[idx])
                if hkl and hkl not in hkls:
                    hkls.append(hkl)
        for hkl in hkls:
            res = user32.VkKeyScanExW(ch, hkl)
            if res != -1:
                vk = res & 0xFF
                if 0x41 <= vk <= 0x5A:
                    return chr(vk)
    except Exception:
        return None
    return None


def normalize_key_char(ch: str) -> str:
    if not ch or len(ch) != 1 or ord(ch) < 128:
        return ch
    digit = unicodedata.digit(ch, None)
    if digit is not None:
        return str(digit)
    latin = _vk_lookup_latin(ch)
    if latin is not None:
        return latin
    return _PERSIAN_SHORTCUT_FALLBACK.get(ch, ch)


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
            if ch in ("\x08", "\x7f"):
                return "BACKSPACE"
            if ch == " ":
                return "SPACE"
            if ch == "\t":
                return "SHIFT_TAB" if _is_shift_pressed() else "TAB"
            if ch == "\x1b":
                if msvcrt.kbhit():
                    nxt = msvcrt.getwch()
                    if nxt == "[" and msvcrt.kbhit() and msvcrt.getwch() == "Z":
                        return "SHIFT_TAB"
                    return ""
                return "ESC"
            return normalize_key_char(ch)
        time.sleep(0.02)
    return ""


def _wait_for_keypress() -> str:
    while True:
        key = _read_key(timeout=0.5)
        if key:
            return key


class SmartPowerApp:
    def __init__(self, console: Optional[Console] = None, arming_cue_seconds: float = 2.0):
        self.console = console or Console()
        self.actions: List[PowerActionHandler] = registry.all_actions()
        self.arming_cue_seconds = max(0.0, float(arming_cue_seconds))
        self._live: Optional[Live] = None
        self._last_size: Optional[Tuple[int, int]] = None

    def _size(self) -> Tuple[int, int]:
        return (self.console.width, self.console.height)

    def _unicode(self) -> bool:
        return theme.supports_unicode(self.console)

    def _render_once(self, renderable) -> None:
        size = self._size()
        if self._live is not None:
            if self._last_size is not None and size != self._last_size:
                self.console.clear()
            self._last_size = size
            self._live.update(renderable, refresh=True)
            # Rich Live(screen=True) skips writing to non-interactive streams; mirror for pipes/tests.
            if not getattr(self.console, "is_interactive", True):
                self.console.print(renderable)
            return
        self._last_size = size
        self.console.clear()
        self.console.print(renderable)

    def run(self) -> int:
        try:
            return self._loop()
        except KeyboardInterrupt:
            return 0
        except Exception as exc:
            log_path = logging_utils.log_exception("tui", exc)
            self._render_once(
                views.error_view(
                    f"Unexpected error: {exc}",
                    log_path=log_path,
                    now=datetime.now(),
                    console_size=self._size(),
                    unicode_ok=self._unicode(),
                )
            )
            try:
                _wait_for_keypress()
            except KeyboardInterrupt:
                return 0
            return 1

    def _loop(self) -> int:
        # Single alternate-screen Live session avoids bottom-half ERASE_IN_LINE flicker and screen-switch flashes.
        with Live(console=self.console, auto_refresh=False, screen=True) as live:
            self._live = live
            self._last_size = self._size()
            try:
                return self._loop_body()
            finally:
                self._live = None

    def _loop_body(self) -> int:
        existing = storage.prune_stale_state()
        active: Optional[ActiveSchedule] = None
        conflict: Optional[ActiveSchedule] = None
        draft: Optional[ComposerDraft] = None
        review_duration: Optional[float] = None
        review_target: Optional[datetime] = None

        if existing is not None and existing.is_live:
            active = existing
        elif existing is not None and not existing.is_live:
            self._show_finished_schedule(existing)

        screen = Screen.HOME
        idle_index = 0

        while screen != Screen.EXIT:
            if screen == Screen.HOME:
                if active is not None:
                    screen, active, draft = self._run_active_home(active)
                else:
                    screen, idle_index, draft = self._run_idle_home(idle_index)

            elif screen == Screen.SETUP:
                if draft is None:
                    screen = Screen.HOME
                    continue
                outcome, review_duration, review_target = self._run_setup_screen(draft)
                if outcome == "STALE":
                    draft, active = None, None
                    screen = Screen.HOME
                elif outcome == "CANCEL":
                    draft = None
                    screen = Screen.HOME
                elif outcome == "SUBMIT":
                    screen = Screen.REVIEW

            elif screen == Screen.REVIEW:
                if draft is None:
                    screen = Screen.HOME
                    continue
                outcome, final_target, live_existing = self._run_review_screen(
                    draft, review_duration, review_target
                )
                if outcome == "STALE":
                    draft, active = None, None
                    screen = Screen.HOME
                elif outcome == "BACK":
                    screen = Screen.SETUP
                elif outcome == "KEEP_ACTIVE":
                    draft = None
                    active = live_existing
                    screen = Screen.HOME
                elif outcome == "CONFIRM" and final_target is not None:
                    now = datetime.now()
                    action = self.actions[draft.action_index]
                    if draft.editing_schedule_id is not None and live_existing is not None:
                        self._stop_schedule(live_existing, show_panel=False)
                    else:
                        live_existing = storage.prune_stale_state()
                        if live_existing is not None and live_existing.is_live:
                            conflict = live_existing
                            screen = Screen.CONFLICT
                            continue

                    preserve_created = (
                        draft.editing_schedule_id is not None
                        and not draft.time_modified
                        and live_existing is not None
                    )
                    created_at_iso = (
                        live_existing.created_at_iso
                        if preserve_created
                        else now.isoformat(timespec="seconds")
                    )
                    schedule = ActiveSchedule(
                        schedule_id=f"sp-{uuid.uuid4().hex[:8]}",
                        action=PowerActionType(action.action_id),
                        mode=draft.mode,
                        target_time_iso=final_target.isoformat(timespec="seconds"),
                        created_at_iso=created_at_iso,
                        status=ScheduleStatus.ARMED,
                    )
                    storage.save_state(schedule)
                    if self.spawn_worker(schedule):
                        if self.arming_cue_seconds > 0:
                            self._render_once(
                                views.arming_cue_view(
                                    action,
                                    final_target,
                                    now=now,
                                    console_size=self._size(),
                                    unicode_ok=self._unicode(),
                                )
                            )
                            _read_key(timeout=self.arming_cue_seconds)
                        active = storage.load_state() or schedule
                        draft = None
                        screen = Screen.HOME
                    else:
                        active = None
                        draft = None
                        screen = Screen.HOME

            elif screen == Screen.CONFLICT:
                if conflict is None:
                    screen = Screen.HOME
                    continue
                self._render_once(
                    views.conflict_view(
                        conflict,
                        self.actions,
                        now=datetime.now(),
                        console_size=self._size(),
                        unicode_ok=self._unicode(),
                    )
                )
                key = _read_key(timeout=60)
                if not key:
                    continue
                key_up = key.upper() if len(key) == 1 else key
                if key_up == "E":
                    active = conflict
                    draft = composer.draft_from_schedule(conflict, self.actions, datetime.now())
                    screen = Screen.SETUP
                elif key_up == "C":
                    active = conflict
                    screen = Screen.CONFIRM_CANCEL
                elif key_up in ("V", "ESC"):
                    active = conflict
                    draft = None
                    screen = Screen.HOME

            elif screen == Screen.CONFIRM_CANCEL:
                if active is None:
                    screen = Screen.HOME
                    continue
                self._render_once(
                    views.confirm_cancel_view(
                        active,
                        self.actions,
                        now=datetime.now(),
                        console_size=self._size(),
                        unicode_ok=self._unicode(),
                    )
                )
                key = _read_key(timeout=30)
                if not key:
                    continue
                key_up = key.upper() if len(key) == 1 else key
                if key_up in ("Y", "ENTER"):
                    self.cancel_schedule(active)
                    active = None
                    draft = None
                    screen = Screen.HOME
                else:
                    screen = Screen.HOME

        return 0

    def _run_idle_home(
        self, selected: int
    ) -> Tuple[Screen, int, Optional[ComposerDraft]]:
        unicode_ok = self._unicode()

        def build():
            return views.home_idle_view(
                selected=selected,
                now=datetime.now(),
                console_size=self._size(),
                unicode_ok=unicode_ok,
            )

        self._render_once(build())
        while True:
            key = _read_key(timeout=30)
            if not key:
                self._render_once(build())
                continue
            key_up = key.upper() if len(key) == 1 else key
            if key_up in ("Q", "ESC"):
                return Screen.EXIT, selected, None
            if key_up == "N":
                return Screen.SETUP, selected, ComposerDraft()
            if key == "UP":
                selected = (selected - 1) % 2
                self._render_once(build())
            elif key == "DOWN":
                selected = (selected + 1) % 2
                self._render_once(build())
            elif key == "ENTER":
                if selected == 1:
                    return Screen.EXIT, selected, None
                return Screen.SETUP, selected, ComposerDraft()

    def _run_setup_screen(
        self, draft: ComposerDraft
    ) -> Tuple[str, Optional[float], Optional[datetime]]:
        if not self._edit_source_live(draft):
            return "STALE", None, None
        unicode_ok = self._unicode()

        def build():
            now = datetime.now()
            preview = composer.parse_composer_time(draft, now)
            return views.setup_view(
                draft, preview, self.actions, now=now, console_size=self._size(), unicode_ok=unicode_ok
            )

        self._render_once(build())
        while True:
            key = _read_key(timeout=1.0 if draft.editing_schedule_id else 60)
            if not self._edit_source_live(draft):
                return "STALE", None, None
            if not key:
                self._render_once(build())
                continue
            result = composer.handle_composer_key(draft, key, len(self.actions), datetime.now())
            if result == "CANCEL":
                return "CANCEL", None, None
            if result == "SUBMIT":
                submit_now = datetime.now()
                submitted = composer.parse_composer_time(draft, submit_now)
                draft.rollover_notice = ""
                if draft.editing_schedule_id is not None and not draft.time_modified:
                    return "SUBMIT", None, draft.original_target
                if draft.mode == ScheduleMode.RELATIVE:
                    return "SUBMIT", submitted.duration_seconds, None
                return "SUBMIT", None, submitted.exact_target
            self._render_once(build())

    def _run_review_screen(
        self,
        draft: ComposerDraft,
        review_duration: Optional[float],
        review_target: Optional[datetime],
    ) -> Tuple[str, Optional[datetime], Optional[ActiveSchedule]]:
        if not self._edit_source_live(draft):
            return "STALE", None, None
        action = self.actions[draft.action_index]
        unicode_ok = self._unicode()

        def build():
            preview_now = datetime.now()
            if draft.mode == ScheduleMode.RELATIVE and review_duration is not None:
                seconds = review_duration
                target = timing.target_from_duration(seconds, preview_now)
            else:
                target = review_target or preview_now
                seconds = max(0.0, (target - preview_now).total_seconds())
            return views.review_view(
                action,
                target,
                seconds,
                rollover_notice=draft.rollover_notice,
                is_edit=draft.editing_schedule_id is not None,
                now=preview_now,
                console_size=self._size(),
                unicode_ok=unicode_ok,
            )

        self._render_once(build())
        while True:
            key = _read_key(timeout=1.0 if draft.editing_schedule_id else 120)
            if not key:
                if not self._edit_source_live(draft):
                    return "STALE", None, None
                self._render_once(build())
                continue
            if key in ("n", "N", "ESC"):
                draft.rollover_notice = ""
                return "BACK", None, None
            if key in ("ENTER", "y", "Y"):
                live_existing: Optional[ActiveSchedule] = None
                if draft.editing_schedule_id is not None:
                    live_existing = storage.prune_stale_state()
                    if (
                        live_existing is None
                        or live_existing.schedule_id != draft.editing_schedule_id
                        or not live_existing.is_live
                    ):
                        if (
                            live_existing is not None
                            and live_existing.schedule_id == draft.editing_schedule_id
                            and not live_existing.is_live
                        ):
                            storage.clear_state()
                        return "STALE", None, None

                now = datetime.now()
                if draft.editing_schedule_id is not None and not draft.time_modified:
                    final_target = draft.original_target or now
                    if final_target <= now:
                        return "KEEP_ACTIVE", None, live_existing
                    return "CONFIRM", final_target, live_existing
                if draft.mode == ScheduleMode.RELATIVE and review_duration is not None:
                    return "CONFIRM", timing.target_from_duration(review_duration, now), live_existing

                final_target = review_target or now
                if final_target <= now:
                    while final_target <= now:
                        final_target += timedelta(days=1)
                    review_target = final_target
                    draft.rollover_notice = (
                        f"Selected time passed. Updated to Tomorrow at "
                        f"{timing.format_clock_time(final_target)}. Confirm again."
                    )
                    self._render_once(build())
                    continue
                return "CONFIRM", final_target, live_existing

    def _edit_source_live(self, draft: Optional[ComposerDraft]) -> bool:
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
        self._render_once(
            views.status_view(
                "SCHEDULE FINISHED",
                [detail],
                style=f"bold {theme.ERROR_RED}" if is_failed else "",
                log_path=logging_utils.default_log_path() if is_failed else None,
                border_style=theme.ERROR_RED if is_failed else theme.BORDER_BLUE,
                now=datetime.now(),
                console_size=self._size(),
                unicode_ok=self._unicode(),
            )
        )
        storage.clear_state()
        _wait_for_keypress()

    def _run_active_home(
        self, schedule: ActiveSchedule
    ) -> Tuple[Screen, Optional[ActiveSchedule], Optional[ComposerDraft]]:
        start_now = datetime.now()
        now = start_now
        size = self._size()
        unicode_ok = self._unicode()
        frame_idx = 0
        last_key = (
            math.ceil(max(0.0, schedule.remaining_seconds(now))),
            frame_idx,
            schedule.status,
            size,
        )
        self._render_once(
            views.home_active_view(
                schedule, self.actions, now=now, frame=frame_idx, console_size=size, unicode_ok=unicode_ok
            )
        )
        while True:
            current = storage.load_state()
            if current is None or current.schedule_id != schedule.schedule_id:
                self._render_once(
                    views.status_view(
                        "SCHEDULE ENDED",
                        ["No active schedule remains."],
                        now=datetime.now(),
                        console_size=self._size(),
                        unicode_ok=unicode_ok,
                    )
                )
                _wait_for_keypress()
                return Screen.HOME, None, None
            if not current.is_live:
                self._show_finished_schedule(current)
                return Screen.HOME, None, None
            now = datetime.now()
            size = self._size()
            elapsed_s = max(0.0, (now - start_now).total_seconds())
            frame_idx = int(elapsed_s * 4) % 4
            render_key = (
                math.ceil(max(0.0, current.remaining_seconds(now))),
                frame_idx,
                current.status,
                size,
            )
            if render_key != last_key:
                self._render_once(
                    views.home_active_view(
                        current, self.actions, now=now, frame=frame_idx,
                        console_size=size, unicode_ok=unicode_ok,
                    )
                )
                last_key = render_key
            key = _read_key(timeout=0.05)
            if not key:
                continue
            key_up = key.upper() if len(key) == 1 else key
            if key_up == "Q":
                return Screen.EXIT, current, None
            if key_up == "E":
                return Screen.SETUP, current, composer.draft_from_schedule(current, self.actions, now)
            if key_up in ("C", "ESC"):
                return Screen.CONFIRM_CANCEL, current, None

    def spawn_worker(self, schedule: ActiveSchedule) -> bool:
        cmd, env, cwd = _worker_launch_spec(schedule)
        kwargs = {
            "cwd": cwd,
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
            self._render_once(
                views.error_view(
                    f"Could not start background worker: {exc}",
                    log_path=log_path,
                    now=datetime.now(),
                    console_size=self._size(),
                    unicode_ok=self._unicode(),
                )
            )
            _wait_for_keypress()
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
                    # Terminate process tree (/T) so PyInstaller onefile bootloader + child worker both exit.
                    subprocess.run(
                        ["taskkill", "/PID", str(pid), "/T", "/F"],
                        capture_output=True,
                        timeout=10,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                else:
                    os.kill(int(pid), 15)
            except Exception:
                pass
        storage.clear_state()
        if show_panel:
            self._render_once(
                views.status_view(
                    "CANCELLED",
                    ["Schedule cancelled successfully."],
                    style=f"bold {theme.SUCCESS_GREEN}",
                    border_style=theme.SUCCESS_GREEN,
                    now=datetime.now(),
                    console_size=self._size(),
                    unicode_ok=self._unicode(),
                )
            )
            _wait_for_keypress()

    def cancel_schedule(self, schedule: ActiveSchedule) -> None:
        self._stop_schedule(schedule, show_panel=True)


def run() -> int:
    return SmartPowerApp().run()
