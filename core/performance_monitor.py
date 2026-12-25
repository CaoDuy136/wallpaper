"""Background system monitor for Auto-Pause and accurate full process-tree RAM/CPU telemetry."""

from __future__ import annotations

import ctypes
import os
import sys
import threading
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Set

import psutil


SHELL_CLASS_EXCLUSIONS: Set[str] = {
    "Progman",
    "WorkerW",
    "Shell_TrayWnd",
    "Shell_SecondaryTrayWnd",
    "NotifyIconOverflowWindow",
    "Windows.UI.Core.CoreWindow",
    "ApplicationFrameWindow",
}


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


@dataclass(frozen=True)
class TelemetrySnapshot:
    """Real-time performance & auto-pause state emitted to UI."""

    state: str  # "PLAYING" | "PAUSED_GAME" | "PAUSED_BATTERY" | "PAUSED_MANUAL" | "IDLE"
    reason: str
    ram_mb: float
    cpu_percent: float
    on_battery: bool
    fullscreen_app_detected: bool


def is_foreground_fullscreen(excluded_pids: Optional[Set[int]] = None) -> bool:
    """Return True if another application currently covers >= 98% of its monitor."""
    if sys.platform != "win32":
        return False

    try:
        u32 = ctypes.windll.user32
        hwnd = u32.GetForegroundWindow()
        if not hwnd:
            return False

        if not u32.IsWindowVisible(hwnd) or u32.IsIconic(hwnd):
            return False

        pid = wintypes.DWORD(0)
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if excluded_pids and pid.value in excluded_pids:
            return False

        class_buf = ctypes.create_unicode_buffer(256)
        u32.GetClassNameW(hwnd, class_buf, 256)
        if class_buf.value in SHELL_CLASS_EXCLUSIONS:
            return False

        win_rect = wintypes.RECT()
        if not u32.GetWindowRect(hwnd, ctypes.byref(win_rect)):
            return False

        win_w = win_rect.right - win_rect.left
        win_h = win_rect.bottom - win_rect.top
        if win_w <= 0 or win_h <= 0:
            return False

        hmon = u32.MonitorFromWindow(hwnd, 2)
        if not hmon:
            return False

        mon_info = MONITORINFO()
        mon_info.cbSize = ctypes.sizeof(MONITORINFO)
        if not u32.GetMonitorInfoW(hmon, ctypes.byref(mon_info)):
            return False

        mr = mon_info.rcMonitor
        mon_w = max(1, mr.right - mr.left)
        mon_h = max(1, mr.bottom - mr.top)

        inter_l = max(win_rect.left, mr.left)
        inter_t = max(win_rect.top, mr.top)
        inter_r = min(win_rect.right, mr.right)
        inter_b = min(win_rect.bottom, mr.bottom)

        if inter_r <= inter_l or inter_b <= inter_t:
            return False

        coverage = ((inter_r - inter_l) * (inter_b - inter_t)) / float(mon_w * mon_h)
        return coverage >= 0.98
    except Exception:
        return False


def is_running_on_battery() -> bool:
    """Return True if the machine has a battery and is currently unplugged."""
    try:
        batt = psutil.sensors_battery()
        if batt is None:
            return False
        return not bool(batt.power_plugged)
    except Exception:
        return False


class PerformanceMonitor:
    """Polls fullscreen state, battery status, and FULL process-tree RAM/CPU (UI + Player + children)."""

    def __init__(
        self,
        on_snapshot: Callable[[TelemetrySnapshot], None],
        poll_interval_sec: float = 1.0,
        fullscreen_detector: Optional[Callable[[], bool]] = None,
        battery_detector: Optional[Callable[[], bool]] = None,
    ) -> None:
        self._on_snapshot = on_snapshot
        self._poll_interval = max(0.3, poll_interval_sec)
        self._own_pid = os.getpid()
        self._cpu_count = max(1, os.cpu_count() or 1)
        self._process = psutil.Process(self._own_pid)
        self._player_root_pid: Optional[int] = None
        self._tracked_procs: Dict[int, psutil.Process] = {self._own_pid: self._process}

        self._fullscreen_detector = fullscreen_detector or self._detect_fullscreen
        self._battery_detector = battery_detector or is_running_on_battery

        self.auto_pause_fullscreen: bool = True
        self.auto_pause_battery: bool = True
        self.manual_paused: bool = False
        self.has_active_wallpaper: bool = False

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def set_player_pid(self, root_pid: Optional[int]) -> None:
        """Track the player process AND all of its recursive children (past Windows .venv stub)."""
        self._player_root_pid = root_pid
        if root_pid is None:
            self._tracked_procs = {self._own_pid: self._process}

    def _refresh_process_tree(self) -> Set[int]:
        active_pids: Set[int] = {self._own_pid}
        if self._player_root_pid is not None:
            try:
                root_p = self._tracked_procs.get(self._player_root_pid) or psutil.Process(
                    self._player_root_pid
                )
                active_pids.add(root_p.pid)
                if root_p.pid not in self._tracked_procs:
                    root_p.cpu_percent(interval=None)
                    self._tracked_procs[root_p.pid] = root_p

                for child in root_p.children(recursive=True):
                    active_pids.add(child.pid)
                    if child.pid not in self._tracked_procs:
                        child.cpu_percent(interval=None)
                        self._tracked_procs[child.pid] = child
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                self._player_root_pid = None

        # Drop dead PIDs from cache
        for pid in list(self._tracked_procs.keys()):
            if pid not in active_pids:
                self._tracked_procs.pop(pid, None)
        return active_pids

    def _detect_fullscreen(self) -> bool:
        return is_foreground_fullscreen(set(self._tracked_procs.keys()))

    def evaluate_once(self) -> TelemetrySnapshot:
        """Compute one honest process-tree telemetry & playback-policy snapshot."""
        self._refresh_process_tree()
        fullscreen = bool(self._fullscreen_detector())
        on_battery = bool(self._battery_detector())

        ram_bytes = 0
        cpu_raw = 0.0
        for pid, proc in list(self._tracked_procs.items()):
            try:
                ram_bytes += proc.memory_info().rss
                cpu_raw += proc.cpu_percent(interval=None)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                if pid != self._own_pid:
                    self._tracked_procs.pop(pid, None)

        ram_mb = ram_bytes / (1024 * 1024)
        cpu_total_pct = min(100.0, cpu_raw / float(self._cpu_count))

        if not self.has_active_wallpaper:
            state = "IDLE"
            reason = "Sẵn sàng"
        elif self.manual_paused:
            state = "PAUSED_MANUAL"
            reason = "Đã tạm dừng thủ công"
        elif self.auto_pause_fullscreen and fullscreen:
            state = "PAUSED_GAME"
            reason = "Tự tạm dừng — Chế độ Game (0%)"
        elif self.auto_pause_battery and on_battery:
            state = "PAUSED_BATTERY"
            reason = "Tự tạm dừng — Tiết kiệm pin"
        else:
            state = "PLAYING"
            reason = "Đang phát mượt trên Desktop"

        return TelemetrySnapshot(
            state=state,
            reason=reason,
            ram_mb=round(ram_mb, 1),
            cpu_percent=round(cpu_total_pct, 1),
            on_battery=on_battery,
            fullscreen_app_detected=fullscreen,
        )

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop, name="WallMotionPerfMonitor", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)

    def _run_loop(self) -> None:
        try:
            self._process.cpu_percent(interval=None)
        except Exception:
            pass

        while not self._stop_event.is_set():
            snap = self.evaluate_once()
            try:
                self._on_snapshot(snap)
            except Exception:
                pass
            self._stop_event.wait(self._poll_interval)
