"""Win32 API WorkerW desktop layer controller (inspired by Lively Wallpaper).

Supports both:
- Classic Windows 10 / Windows 11 (< 24H2) top-level sibling WorkerW parenting.
- Windows 11 24H2+ "Raised Desktop" with WS_EX_NOREDIRECTIONBITMAP on Progman
  and layered SHELLDLL_DefView Z-ordering.
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


# Win32 Constants
WM_SPAWN_WORKERW = 0x052C
SMTO_NORMAL = 0x0000

GWL_STYLE = -16
GWL_EXSTYLE = -20

WS_CHILD = 0x40000000
WS_POPUP = 0x80000000
WS_VISIBLE = 0x10000000
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
WS_EX_NOREDIRECTIONBITMAP = 0x00200000

LWA_ALPHA = 0x00000002

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040

SPI_SETDESKWALLPAPER = 0x0014
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDWININICHANGE = 0x02

MONITORINFOF_PRIMARY = 0x00000001
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
        ("szDevice", wintypes.WCHAR * 32),
    ]


@dataclass(frozen=True)
class MonitorInfo:
    """Represents a physical Windows display monitor."""

    index: int
    device_name: str
    x: int
    y: int
    width: int
    height: int
    is_primary: bool

    @property
    def label(self) -> str:
        primary_tag = " (Chính)" if self.is_primary else ""
        return f"Màn hình {self.index + 1}{primary_tag} — {self.width}x{self.height}"


def is_windows() -> bool:
    return sys.platform == "win32"


def enable_dpi_awareness() -> None:
    """Make process Per-Monitor DPI aware so wallpaper coordinates stay pixel-accurate."""
    if not is_windows():
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_virtual_screen_bounds() -> Tuple[int, int, int, int]:
    """Return (x, y, width, height) of the entire Windows virtual desktop."""
    if not is_windows():
        return (0, 0, 1920, 1080)
    user32 = ctypes.windll.user32
    x = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    y = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    w = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    h = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    return (x, y, max(w, 1), max(h, 1))


def enumerate_monitors() -> List[MonitorInfo]:
    """Enumerate all active display monitors on Windows."""
    if not is_windows():
        return [MonitorInfo(0, "DISPLAY1", 0, 0, 1920, 1080, True)]

    user32 = ctypes.windll.user32
    monitors: List[MonitorInfo] = []

    MONITORENUMPROC = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(wintypes.RECT),
        wintypes.LPARAM,
    )

    def _callback(hmonitor, _hdc, _lprect, _lparam):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            r = info.rcMonitor
            monitors.append(
                MonitorInfo(
                    index=len(monitors),
                    device_name=info.szDevice or f"DISPLAY{len(monitors) + 1}",
                    x=r.left,
                    y=r.top,
                    width=max(1, r.right - r.left),
                    height=max(1, r.bottom - r.top),
                    is_primary=bool(info.dwFlags & MONITORINFOF_PRIMARY),
                )
            )
        return True

    user32.EnumDisplayMonitors(0, 0, MONITORENUMPROC(_callback), 0)

    if not monitors:
        vx, vy, vw, vh = get_virtual_screen_bounds()
        monitors.append(MonitorInfo(0, "PRIMARY", vx, vy, vw, vh, True))

    # Keep primary display first for intuitive UI selection
    monitors.sort(key=lambda m: (not m.is_primary, m.x, m.y))
    return [
        MonitorInfo(
            index=i,
            device_name=m.device_name,
            x=m.x,
            y=m.y,
            width=m.width,
            height=m.height,
            is_primary=m.is_primary,
        )
        for i, m in enumerate(monitors)
    ]


class WorkerWDesktopManager:
    """Manages Win32 Progman/WorkerW handle discovery and wallpaper window parenting."""

    def __init__(self) -> None:
        self.progman: int = 0
        self.workerw: int = 0
        self.shelldll_defview: int = 0
        self.is_raised_desktop: bool = False
        self._user32 = ctypes.windll.user32 if is_windows() else None
        if self._user32 is not None:
            self._configure_prototypes()

    def _configure_prototypes(self) -> None:
        u32 = self._user32
        u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        u32.FindWindowW.restype = wintypes.HWND

        u32.FindWindowExW.argtypes = [
            wintypes.HWND,
            wintypes.HWND,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
        ]
        u32.FindWindowExW.restype = wintypes.HWND

        u32.SendMessageTimeoutW.argtypes = [
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
            wintypes.UINT,
            wintypes.UINT,
            ctypes.POINTER(ctypes.c_size_t),
        ]
        u32.SendMessageTimeoutW.restype = ctypes.c_ssize_t

        u32.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
        u32.SetParent.restype = wintypes.HWND

        u32.SetWindowPos.argtypes = [
            wintypes.HWND,
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ]
        u32.SetWindowPos.restype = wintypes.BOOL

        u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u32.GetWindowRect.restype = wintypes.BOOL

        u32.EnumWindows.argtypes = [ctypes.c_void_p, wintypes.LPARAM]
        u32.EnumWindows.restype = wintypes.BOOL

        u32.SetLayeredWindowAttributes.argtypes = [
            wintypes.HWND,
            wintypes.COLORREF,
            ctypes.c_ubyte,
            wintypes.DWORD,
        ]
        u32.SetLayeredWindowAttributes.restype = wintypes.BOOL

    def _get_window_long(self, hwnd: int, index: int) -> int:
        if self._user32 is None:
            return 0
        if hasattr(self._user32, "GetWindowLongPtrW"):
            self._user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
            self._user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
            return int(self._user32.GetWindowLongPtrW(hwnd, index))
        return int(self._user32.GetWindowLongW(hwnd, index))

    def _set_window_long(self, hwnd: int, index: int, value: int) -> int:
        if self._user32 is None:
            return 0
        if hasattr(self._user32, "SetWindowLongPtrW"):
            self._user32.SetWindowLongPtrW.argtypes = [
                wintypes.HWND,
                ctypes.c_int,
                ctypes.c_ssize_t,
            ]
            self._user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
            return int(self._user32.SetWindowLongPtrW(hwnd, index, value))
        return int(self._user32.SetWindowLongW(hwnd, index, value))

    def initialize_workerw(self) -> bool:
        """Spawn and locate the desktop WorkerW handle behind desktop icons."""
        if self._user32 is None:
            return False

        u32 = self._user32
        self.progman = int(u32.FindWindowW("Progman", None) or 0)
        if not self.progman:
            return False

        ex_style = self._get_window_long(self.progman, GWL_EXSTYLE)
        self.is_raised_desktop = bool(ex_style & WS_EX_NOREDIRECTIONBITMAP)

        # Send undocumented message 0x052C to Progman to split WorkerW behind SHELLDLL_DefView
        result = ctypes.c_size_t(0)
        u32.SendMessageTimeoutW(
            self.progman,
            WM_SPAWN_WORKERW,
            0xD,
            0x1,
            SMTO_NORMAL,
            1000,
            ctypes.byref(result),
        )

        self.workerw = 0
        self.shelldll_defview = 0

        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _enum_cb(top_hwnd, _lparam):
            defview = u32.FindWindowExW(top_hwnd, 0, "SHELLDLL_DefView", None)
            if defview:
                self.shelldll_defview = int(defview)
                sibling = u32.FindWindowExW(0, top_hwnd, "WorkerW", None)
                if sibling:
                    self.workerw = int(sibling)
            return True

        enum_cb = WNDENUMPROC(_enum_cb)
        u32.EnumWindows(ctypes.cast(enum_cb, ctypes.c_void_p), 0)

        # Fallback: inspect SHELLDLL_DefView directly under Progman
        if not self.shelldll_defview:
            direct_defview = u32.FindWindowExW(self.progman, 0, "SHELLDLL_DefView", None)
            if direct_defview:
                self.shelldll_defview = int(direct_defview)

        # Windows 11 24H2 Raised Desktop places WorkerW as a direct child of Progman
        if self.is_raised_desktop or not self.workerw:
            child_workerw = u32.FindWindowExW(self.progman, 0, "WorkerW", None)
            if child_workerw:
                self.workerw = int(child_workerw)

        return bool(self.workerw or self.progman)

    def attach_window_to_desktop(
        self,
        hwnd: int,
        monitor: Optional[MonitorInfo] = None,
        span_all: bool = False,
    ) -> bool:
        """Attach a borderless rendering window behind desktop icons."""
        if self._user32 is None or not hwnd:
            return False

        if not self.workerw and not self.initialize_workerw():
            return False

        u32 = self._user32
        vx, vy, vw, vh = get_virtual_screen_bounds()

        if span_all or monitor is None:
            rel_x, rel_y, width, height = 0, 0, vw, vh
        else:
            rel_x = monitor.x - vx
            rel_y = monitor.y - vy
            width = monitor.width
            height = monitor.height

        # Hide from taskbar & Alt+Tab
        ex_style = self._get_window_long(hwnd, GWL_EXSTYLE)
        ex_style = (ex_style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
        if self.is_raised_desktop:
            ex_style |= WS_EX_LAYERED
        self._set_window_long(hwnd, GWL_EXSTYLE, ex_style)

        style = self._get_window_long(hwnd, GWL_STYLE)
        style = (style & ~WS_POPUP) | WS_CHILD | WS_VISIBLE
        self._set_window_long(hwnd, GWL_STYLE, style)

        if self.is_raised_desktop and self.shelldll_defview:
            u32.SetLayeredWindowAttributes(hwnd, 0, 255, LWA_ALPHA)
            parent_ok = bool(u32.SetParent(hwnd, self.progman))
            if not parent_ok:
                return False
            # Place directly below SHELLDLL_DefView so desktop icons remain interactive above
            u32.SetWindowPos(
                hwnd,
                self.shelldll_defview,
                rel_x,
                rel_y,
                width,
                height,
                SWP_NOACTIVATE | SWP_FRAMECHANGED | SWP_SHOWWINDOW,
            )
            self.ensure_workerw_zorder()
            return True

        target_parent = self.workerw or self.progman
        if not u32.SetParent(hwnd, target_parent):
            return False

        u32.SetWindowPos(
            hwnd,
            0,
            rel_x,
            rel_y,
            width,
            height,
            SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED | SWP_SHOWWINDOW,
        )
        return True

    def ensure_workerw_zorder(self) -> None:
        """Keep Explorer's static WorkerW strictly at HWND_BOTTOM under Raised Desktop."""
        if self._user32 is None or not self.is_raised_desktop or not self.workerw:
            return
        try:
            self._user32.SetWindowPos(
                self.workerw,
                1,  # HWND_BOTTOM
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
            )
        except Exception:
            pass

    def detach_and_refresh(self, hwnd: int = 0) -> None:
        """Detach wallpaper window cleanly and ask Windows Explorer to repaint static desktop."""
        if self._user32 is None:
            return
        if hwnd:
            try:
                self._user32.SetParent(hwnd, 0)
            except Exception:
                pass
        if not self.is_raised_desktop:
            try:
                self._user32.SystemParametersInfoW(
                    SPI_SETDESKWALLPAPER,
                    0,
                    None,
                    SPIF_UPDATEINIFILE | SPIF_SENDWININICHANGE,
                )
            except Exception:
                pass

    def get_diagnostics(self) -> Dict[str, object]:
        """Return live Win32 handle info for UI status and test verification."""
        return {
            "platform": sys.platform,
            "progman_hwnd": hex(self.progman) if self.progman else None,
            "workerw_hwnd": hex(self.workerw) if self.workerw else None,
            "defview_hwnd": hex(self.shelldll_defview) if self.shelldll_defview else None,
            "is_raised_desktop": self.is_raised_desktop,
            "monitors_count": len(enumerate_monitors()),
        }
