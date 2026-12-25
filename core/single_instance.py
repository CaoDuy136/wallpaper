"""Windows Single-Instance guard using a named Win32 Mutex + wake signal."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path
from typing import Optional

from core.config import get_data_dir


ERROR_ALREADY_EXISTS = 183
SW_SHOW = 5
SW_RESTORE = 9


class SingleInstanceGuard:
    """Prevents multiple WallMotion instances from cloning tray icons or players."""

    def __init__(
        self,
        mutex_name: str = "Local\\WallMotionDesktopSingleInstanceMutex_v1",
        wake_file: Optional[Path] = None,
    ) -> None:
        self.mutex_name = mutex_name
        self.wake_file = wake_file or (get_data_dir() / "wake.signal")
        self._handle: int = 0
        self._acquired: bool = False

    def acquire(self) -> bool:
        """Return True if this process is the sole instance, False if another already runs."""
        if sys.platform != "win32":
            self._acquired = True
            return True

        k32 = ctypes.windll.kernel32
        k32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
        k32.CreateMutexW.restype = wintypes.HANDLE
        k32.GetLastError.restype = wintypes.DWORD
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.CloseHandle.restype = wintypes.BOOL

        handle = int(k32.CreateMutexW(None, False, self.mutex_name) or 0)
        last_err = int(k32.GetLastError())

        if last_err == ERROR_ALREADY_EXISTS:
            if handle:
                k32.CloseHandle(handle)
            self._handle = 0
            self._acquired = False
            return False

        self._handle = handle
        self._acquired = bool(handle)
        return self._acquired

    def signal_existing_instance(self, window_title: str = "WallMotion — Hình Nền Động Windows") -> None:
        """Notify the already-running instance to restore and focus its window."""
        try:
            self.wake_file.parent.mkdir(parents=True, exist_ok=True)
            self.wake_file.write_text("wake", encoding="utf-8")
        except OSError:
            pass

        if sys.platform != "win32":
            return
        try:
            u32 = ctypes.windll.user32
            u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
            u32.FindWindowW.restype = wintypes.HWND
            hwnd = int(u32.FindWindowW(None, window_title) or 0)
            if hwnd:
                u32.ShowWindow(hwnd, SW_SHOW)
                u32.ShowWindow(hwnd, SW_RESTORE)
                u32.SetForegroundWindow(hwnd)
        except Exception:
            pass

    def consume_wake_signal(self) -> bool:
        """Check and clear pending wake signal written by a blocked second launch."""
        if not self.wake_file.exists():
            return False
        try:
            self.wake_file.unlink(missing_ok=True)
        except OSError:
            pass
        return True

    def release(self) -> None:
        if sys.platform == "win32" and self._handle:
            try:
                k32 = ctypes.windll.kernel32
                k32.CloseHandle.argtypes = [wintypes.HANDLE]
                k32.CloseHandle(self._handle)
            except Exception:
                pass
        self._handle = 0
        self._acquired = False
        try:
            self.wake_file.unlink(missing_ok=True)
        except OSError:
            pass
