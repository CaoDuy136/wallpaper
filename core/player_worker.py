"""Ultra-low-RAM isolated Win32 wallpaper player powered by PyAV + direct StretchDIBits.

Memory & Performance Architecture:
- Runs in an isolated OS process at BELOW_NORMAL_PRIORITY_CLASS.
- Zero OpenCV, zero NumPy, zero Tkinter: video decoding uses PyAV (FFmpeg) with
  codec_context.thread_type='SLICE' and thread_count=1 so even 2560x1440 2K video
  stays around ~65-75 MB RSS instead of 280+ MB with multi-frame decoder pools.
- Zero-copy BGRA32 presentation: frame.reformat(..., format='bgra') plane buffer
  is passed straight by C pointer to Win32 StretchDIBits inside WM_PAINT.
- Lazy-imports Pillow only when playing animated GIFs.
- Trims working set via EmptyWorkingSet when paused to return unused RAM to Windows.
- Full support for Windows 11 24H2/25H2 Raised Desktop (direct WS_EX_LAYERED child
  of Progman below SHELLDLL_DefView) and Classic Windows 10/11 WorkerW.
"""

from __future__ import annotations

import argparse
import ctypes
import gc
import json
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path
from typing import List, Optional, Tuple

_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from core.win32_workerw import (
    LWA_ALPHA,
    SWP_FRAMECHANGED,
    SWP_NOACTIVATE,
    SWP_NOZORDER,
    SWP_SHOWWINDOW,
    WorkerWDesktopManager,
    enable_dpi_awareness,
    enumerate_monitors,
    get_virtual_screen_bounds,
)


# Win32 Constants
WS_CHILD = 0x40000000
WS_CLIPSIBLINGS = 0x04000000
WS_VISIBLE = 0x10000000
WS_OVERLAPPEDWINDOW = 0x00CF0000
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

WM_DESTROY = 0x0002
WM_SIZE = 0x0005
WM_PAINT = 0x000F
WM_CLOSE = 0x0010
WM_QUIT = 0x0012
WM_ERASEBKGND = 0x0014
PM_REMOVE = 0x0001

CS_HREDRAW = 0x0002
CS_VREDRAW = 0x0001

DIB_RGB_COLORS = 0
SRCCOPY = 0x00CC0020
COLORONCOLOR = 3
BI_RGB = 0

BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


class PAINTSTRUCT(ctypes.Structure):
    _fields_ = [
        ("hdc", wintypes.HDC),
        ("fErase", wintypes.BOOL),
        ("rcPaint", wintypes.RECT),
        ("fRestore", wintypes.BOOL),
        ("fIncUpdate", wintypes.BOOL),
        ("rgbReserved", ctypes.c_byte * 32),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [
        ("bmiHeader", BITMAPINFOHEADER),
        ("bmiColors", wintypes.DWORD * 3),
    ]


WNDPROC = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t,
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", wintypes.HICON),
    ]


def compute_blit_rect(
    src_w: int,
    src_h: int,
    dst_w: int,
    dst_h: int,
    scale_mode: str = "fill",
) -> Tuple[int, int, int, int, int, int, int, int]:
    """Compute (dx, dy, dw, dh, sx, sy, sw, sh) for StretchDIBits without copying pixels."""
    src_w = max(1, src_w)
    src_h = max(1, src_h)
    dst_w = max(1, dst_w)
    dst_h = max(1, dst_h)

    if scale_mode == "stretch":
        return (0, 0, dst_w, dst_h, 0, 0, src_w, src_h)

    src_ratio = src_w / float(src_h)
    dst_ratio = dst_w / float(dst_h)

    if scale_mode == "fit":
        if src_ratio > dst_ratio:
            dw = dst_w
            dh = max(1, int(round(dst_w / src_ratio)))
            dx, dy = 0, (dst_h - dh) // 2
        else:
            dh = dst_h
            dw = max(1, int(round(dst_h * src_ratio)))
            dx, dy = (dst_w - dw) // 2, 0
        return (dx, dy, dw, dh, 0, 0, src_w, src_h)

    if src_ratio > dst_ratio:
        sw = max(1, int(round(src_h * dst_ratio)))
        sx = (src_w - sw) // 2
        return (0, 0, dst_w, dst_h, sx, 0, sw, src_h)

    sh = max(1, int(round(src_w / dst_ratio)))
    sy = (src_h - sh) // 2
    return (0, 0, dst_w, dst_h, 0, sy, src_w, sh)


def _lower_process_priority() -> None:
    if sys.platform != "win32":
        return
    try:
        k32 = ctypes.windll.kernel32
        k32.SetPriorityClass(k32.GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS)
    except Exception:
        pass


def trim_process_memory() -> None:
    """Ask Windows to trim unused working-set pages from the current process (64-bit safe)."""
    if sys.platform != "win32":
        return
    try:
        gc.collect()
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi = ctypes.windll.psapi
        psapi.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
        psapi.EmptyWorkingSet.restype = wintypes.BOOL
        psapi.EmptyWorkingSet(k32.GetCurrentProcess())
    except Exception:
        pass


class NativeWin32Surface:
    """Pure Win32 child window parented directly to Progman/WorkerW with WM_PAINT StretchDIBits."""

    def __init__(
        self,
        monitor_index: int,
        span_all: bool,
        attach_to_desktop: bool,
    ) -> None:
        self._u32 = ctypes.windll.user32
        self._g32 = ctypes.windll.gdi32
        self._k32 = ctypes.windll.kernel32
        self._configure_api()

        self.closed = False
        self.attach_to_desktop = attach_to_desktop
        self.desktop_manager = WorkerWDesktopManager()

        # Frame state held alive across WM_PAINT
        self._frame_owner: object = None
        self._frame_ptr: int = 0
        self._frame_w: int = 0
        self._frame_h: int = 0
        self._current_scale_mode: str = "fill"

        self._bmi = BITMAPINFO()
        self._bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        self._bmi.bmiHeader.biPlanes = 1
        self._bmi.bmiHeader.biBitCount = 32
        self._bmi.bmiHeader.biCompression = BI_RGB

        monitors = enumerate_monitors()
        mon = (
            monitors[monitor_index]
            if 0 <= monitor_index < len(monitors)
            else monitors[0]
        )
        vx, vy, vw, vh = get_virtual_screen_bounds()

        if span_all:
            rel_x, rel_y, win_w, win_h = 0, 0, vw, vh
        else:
            rel_x = mon.x - vx
            rel_y = mon.y - vy
            win_w, win_h = mon.width, mon.height

        if not attach_to_desktop:
            win_w, win_h = min(960, win_w), min(540, win_h)
            rel_x, rel_y = 140, 90

        self.width = max(64, win_w)
        self.height = max(64, win_h)

        self._hinstance = self._k32.GetModuleHandleW(None)
        self._class_name = f"WallMotionNativeSurface_{id(self)}"
        self._wndproc = WNDPROC(self._handle_message)
        self._bg_brush = self._g32.CreateSolidBrush(0x00160D09)

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.style = CS_HREDRAW | CS_VREDRAW
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = self._hinstance
        wc.hbrBackground = self._bg_brush
        wc.lpszClassName = self._class_name
        self._u32.RegisterClassExW(ctypes.byref(wc))

        parent_hwnd = 0
        if attach_to_desktop:
            self.desktop_manager.initialize_workerw()
            if self.desktop_manager.is_raised_desktop and self.desktop_manager.progman:
                parent_hwnd = self.desktop_manager.progman
                style = WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS
                ex_style = WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
            else:
                parent_hwnd = self.desktop_manager.workerw or self.desktop_manager.progman
                style = WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS
                ex_style = WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        else:
            style = WS_OVERLAPPEDWINDOW | WS_VISIBLE
            ex_style = 0

        self.hwnd = int(
            self._u32.CreateWindowExW(
                ex_style,
                self._class_name,
                "WallMotion — Xem thử hình nền động",
                style,
                rel_x,
                rel_y,
                self.width,
                self.height,
                parent_hwnd,
                0,
                self._hinstance,
                None,
            )
            or 0
        )
        if not self.hwnd:
            raise RuntimeError("Không thể tạo cửa sổ Win32 phát hình nền.")

        if attach_to_desktop:
            if self.desktop_manager.is_raised_desktop:
                self._u32.SetLayeredWindowAttributes(self.hwnd, 0, 255, LWA_ALPHA)
                insert_after = self.desktop_manager.shelldll_defview or 0
                self._u32.SetWindowPos(
                    self.hwnd,
                    insert_after,
                    rel_x,
                    rel_y,
                    self.width,
                    self.height,
                    SWP_NOACTIVATE | SWP_FRAMECHANGED | SWP_SHOWWINDOW,
                )
                self.desktop_manager.ensure_workerw_zorder()
            else:
                self._u32.SetWindowPos(
                    self.hwnd,
                    0,
                    rel_x,
                    rel_y,
                    self.width,
                    self.height,
                    SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED | SWP_SHOWWINDOW,
                )

    def _configure_api(self) -> None:
        u32, g32, k32 = self._u32, self._g32, self._k32
        k32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        k32.GetModuleHandleW.restype = wintypes.HINSTANCE

        u32.DefWindowProcW.argtypes = [
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]
        u32.DefWindowProcW.restype = ctypes.c_ssize_t

        u32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
        u32.RegisterClassExW.restype = wintypes.ATOM

        u32.CreateWindowExW.argtypes = [
            wintypes.DWORD,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            wintypes.DWORD,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.HWND,
            wintypes.HMENU,
            wintypes.HINSTANCE,
            wintypes.LPVOID,
        ]
        u32.CreateWindowExW.restype = wintypes.HWND

        u32.SetLayeredWindowAttributes.argtypes = [
            wintypes.HWND,
            wintypes.COLORREF,
            ctypes.c_ubyte,
            wintypes.DWORD,
        ]
        u32.SetLayeredWindowAttributes.restype = wintypes.BOOL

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

        u32.BeginPaint.argtypes = [wintypes.HWND, ctypes.POINTER(PAINTSTRUCT)]
        u32.BeginPaint.restype = wintypes.HDC
        u32.EndPaint.argtypes = [wintypes.HWND, ctypes.POINTER(PAINTSTRUCT)]
        u32.EndPaint.restype = wintypes.BOOL

        u32.InvalidateRect.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(wintypes.RECT),
            wintypes.BOOL,
        ]
        u32.InvalidateRect.restype = wintypes.BOOL
        u32.UpdateWindow.argtypes = [wintypes.HWND]
        u32.UpdateWindow.restype = wintypes.BOOL

        u32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u32.GetClientRect.restype = wintypes.BOOL
        u32.FillRect.argtypes = [
            wintypes.HDC,
            ctypes.POINTER(wintypes.RECT),
            wintypes.HBRUSH,
        ]
        u32.FillRect.restype = ctypes.c_int

        u32.PeekMessageW.argtypes = [
            ctypes.POINTER(wintypes.MSG),
            wintypes.HWND,
            wintypes.UINT,
            wintypes.UINT,
            wintypes.UINT,
        ]
        u32.PeekMessageW.restype = wintypes.BOOL
        u32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
        u32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
        u32.DestroyWindow.argtypes = [wintypes.HWND]

        g32.CreateSolidBrush.argtypes = [wintypes.COLORREF]
        g32.CreateSolidBrush.restype = wintypes.HBRUSH
        g32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        g32.SetStretchBltMode.argtypes = [wintypes.HDC, ctypes.c_int]
        g32.SetStretchBltMode.restype = ctypes.c_int

        g32.StretchDIBits.argtypes = [
            wintypes.HDC,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.POINTER(BITMAPINFO),
            wintypes.UINT,
            wintypes.DWORD,
        ]
        g32.StretchDIBits.restype = ctypes.c_int

    def _paint_frame_to_hdc(self, hdc: int) -> None:
        if not self._frame_ptr or self._frame_w <= 0 or self._frame_h <= 0:
            rect = wintypes.RECT(0, 0, self.width, self.height)
            self._u32.FillRect(hdc, ctypes.byref(rect), self._bg_brush)
            return

        if self._current_scale_mode == "fit":
            rect = wintypes.RECT(0, 0, self.width, self.height)
            self._u32.FillRect(hdc, ctypes.byref(rect), self._bg_brush)

        dx, dy, dw, dh, sx, sy, sw, sh = compute_blit_rect(
            self._frame_w, self._frame_h, self.width, self.height, self._current_scale_mode
        )
        self._bmi.bmiHeader.biWidth = self._frame_w
        self._bmi.bmiHeader.biHeight = -self._frame_h
        self._g32.SetStretchBltMode(hdc, COLORONCOLOR)
        self._g32.StretchDIBits(
            hdc,
            dx,
            dy,
            dw,
            dh,
            sx,
            sy,
            sw,
            sh,
            ctypes.c_void_p(self._frame_ptr),
            ctypes.byref(self._bmi),
            DIB_RGB_COLORS,
            SRCCOPY,
        )

    def _handle_message(self, hwnd, msg, wparam, lparam):
        if msg == WM_ERASEBKGND:
            return 1
        if msg == WM_PAINT:
            ps = PAINTSTRUCT()
            hdc = self._u32.BeginPaint(hwnd, ctypes.byref(ps))
            if hdc:
                self._paint_frame_to_hdc(hdc)
                self._u32.EndPaint(hwnd, ctypes.byref(ps))
            return 0
        if msg == WM_SIZE:
            rect = wintypes.RECT()
            if self._u32.GetClientRect(hwnd, ctypes.byref(rect)):
                self.width = max(16, rect.right - rect.left)
                self.height = max(16, rect.bottom - rect.top)
            return 0
        if msg in (WM_CLOSE, WM_DESTROY):
            self.closed = True
            return 0
        return self._u32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def pump_messages(self) -> bool:
        msg = wintypes.MSG()
        while self._u32.PeekMessageW(ctypes.byref(msg), 0, 0, 0, PM_REMOVE):
            if msg.message == WM_QUIT:
                self.closed = True
                return False
            self._u32.TranslateMessage(ctypes.byref(msg))
            self._u32.DispatchMessageW(ctypes.byref(msg))
        return not self.closed

    def present_bgra_ptr(
        self,
        owner: object,
        ptr: int,
        width: int,
        height: int,
        scale_mode: str = "fill",
    ) -> None:
        """Present a top-down contiguous BGRA32 memory buffer directly via WM_PAINT."""
        if self.closed or not self.hwnd:
            return
        self._frame_owner = owner
        self._frame_ptr = ptr
        self._frame_w = width
        self._frame_h = height
        self._current_scale_mode = scale_mode
        self._u32.InvalidateRect(self.hwnd, None, False)
        self._u32.UpdateWindow(self.hwnd)

    def close(self) -> None:
        self.closed = True
        self._frame_owner = None
        self._frame_ptr = 0
        hwnd = self.hwnd
        self.hwnd = 0
        if hwnd:
            try:
                self._u32.DestroyWindow(hwnd)
            except Exception:
                pass
            if self.attach_to_desktop and not self.desktop_manager.is_raised_desktop:
                self.desktop_manager.detach_and_refresh(0)

        if self._bg_brush:
            try:
                self._g32.DeleteObject(self._bg_brush)
            except Exception:
                pass
            self._bg_brush = 0


def _load_gif_bgra_buffers(
    file_path: Path, max_dim: int = 960
) -> List[Tuple[bytes, int, int, float]]:
    """Lazy-import Pillow and load GIF frames as compact raw BGRA bytes."""
    from PIL import Image, ImageSequence

    frames: List[Tuple[bytes, int, int, float]] = []
    with Image.open(file_path) as img:
        for frame in ImageSequence.Iterator(img):
            dur = max(0.025, float(frame.info.get("duration", 50)) / 1000.0)
            rgba = frame.convert("RGBA")
            w, h = rgba.size
            if max(w, h) > max_dim:
                scale = max_dim / float(max(w, h))
                w = max(16, int(w * scale))
                h = max(16, int(h * scale))
                rgba = rgba.resize((w, h), Image.Resampling.BILINEAR)
            raw_bgra = rgba.tobytes("raw", "BGRA")
            frames.append((raw_bgra, w, h, dur))
    return frames


def run_player(
    file_path: Path,
    monitor_index: int = 0,
    span_all: bool = False,
    target_fps: int = 30,
    scale_mode: str = "fill",
    attach_to_desktop: bool = True,
) -> int:
    enable_dpi_awareness()
    _lower_process_priority()

    state = {
        "paused": False,
        "quit": False,
        "target_fps": max(10, min(60, int(target_fps))),
        "scale_mode": scale_mode,
    }
    play_event = threading.Event()
    play_event.set()

    def _stdin_reader() -> None:
        try:
            for raw_line in sys.stdin:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                cmd = msg.get("cmd")
                if cmd == "pause":
                    state["paused"] = True
                    play_event.clear()
                elif cmd == "resume":
                    state["paused"] = False
                    play_event.set()
                elif cmd == "config":
                    if "target_fps" in msg:
                        state["target_fps"] = max(10, min(60, int(msg["target_fps"])))
                    if "scale_mode" in msg and msg["scale_mode"] in ("fill", "fit", "stretch"):
                        state["scale_mode"] = msg["scale_mode"]
                elif cmd == "quit":
                    state["quit"] = True
                    play_event.set()
                    break
        except Exception:
            pass
        finally:
            state["quit"] = True
            play_event.set()

    threading.Thread(target=_stdin_reader, name="PlayerIPC", daemon=True).start()

    surface = NativeWin32Surface(
        monitor_index=monitor_index,
        span_all=span_all,
        attach_to_desktop=attach_to_desktop,
    )

    is_gif = file_path.suffix.lower() == ".gif"
    container = None

    try:
        if is_gif:
            gif_frames = _load_gif_bgra_buffers(file_path)
            if not gif_frames:
                return 1
            gif_idx = 0
            trimmed_on_pause = False
            while not state["quit"] and surface.pump_messages():
                if state["paused"]:
                    if not trimmed_on_pause:
                        trim_process_memory()
                        trimmed_on_pause = True
                    play_event.wait(timeout=0.15)
                    continue
                trimmed_on_pause = False

                t0 = time.perf_counter()
                raw_bgra, fw, fh, dur = gif_frames[gif_idx]
                gif_idx = (gif_idx + 1) % len(gif_frames)
                c_buf = ctypes.c_char_p(raw_bgra)
                ptr = ctypes.cast(c_buf, ctypes.c_void_p).value or 0
                surface.present_bgra_ptr(raw_bgra, ptr, fw, fh, state["scale_mode"])

                min_interval = 1.0 / max(10, state["target_fps"])
                sleep_sec = max(dur, min_interval) - (time.perf_counter() - t0)
                if sleep_sec > 0.002:
                    time.sleep(sleep_sec)
        else:
            import av

            container = av.open(str(file_path))
            stream = container.streams.video[0]
            cctx = stream.codec_context
            # Single-slice decoding cuts FFmpeg reference-buffer RAM by 3-4x vs multi-frame threading
            cctx.thread_type = "SLICE"
            cctx.thread_count = 1

            native_fps = float(stream.average_rate or stream.guessed_rate or 30.0)
            if native_fps <= 1.0:
                native_fps = 30.0

            src_w = max(16, int(cctx.width or surface.width))
            src_h = max(16, int(cctx.height or surface.height))
            # Cap output width at screen width (and align to multiple of 8 for zero-padding line_size)
            max_w = max(640, min(surface.width, 1920))
            out_w = min(src_w, max_w)
            out_w = max(16, (out_w // 8) * 8)
            out_h = max(16, int(round(src_h * (out_w / float(src_w)))))

            trimmed_on_pause = False
            while not state["quit"] and surface.pump_messages():
                try:
                    for frame in container.decode(video=0):
                        if state["quit"] or not surface.pump_messages():
                            break

                        while state["paused"] and not state["quit"] and surface.pump_messages():
                            if not trimmed_on_pause:
                                trim_process_memory()
                                trimmed_on_pause = True
                            play_event.wait(timeout=0.15)
                        trimmed_on_pause = False
                        if state["quit"] or surface.closed:
                            break

                        t0 = time.perf_counter()
                        bgra_frame = frame.reformat(
                            width=out_w,
                            height=out_h,
                            format="bgra",
                        )
                        plane = bgra_frame.planes[0]
                        if plane.line_size == out_w * 4:
                            c_view = (ctypes.c_char * plane.buffer_size).from_buffer(plane)
                            ptr = ctypes.addressof(c_view)
                            surface.present_bgra_ptr(
                                (bgra_frame, c_view), ptr, out_w, out_h, state["scale_mode"]
                            )
                        else:
                            # Fallback strip row padding cleanly
                            raw_bytes = bytes(plane)
                            row_bytes = out_w * 4
                            packed = b"".join(
                                raw_bytes[r * plane.line_size : r * plane.line_size + row_bytes]
                                for r in range(out_h)
                            )
                            c_buf = ctypes.c_char_p(packed)
                            ptr = ctypes.cast(c_buf, ctypes.c_void_p).value or 0
                            surface.present_bgra_ptr(
                                packed, ptr, out_w, out_h, state["scale_mode"]
                            )

                        effective_fps = min(native_fps, float(state["target_fps"]))
                        frame_interval = 1.0 / max(10.0, effective_fps)
                        sleep_sec = frame_interval - (time.perf_counter() - t0)
                        if sleep_sec > 0.002:
                            time.sleep(sleep_sec)

                    # Seamless loop back to start without reopening container
                    if not state["quit"] and not surface.closed:
                        container.seek(0)
                except Exception:
                    if state["quit"] or surface.closed:
                        break
                    try:
                        container.seek(0)
                    except Exception:
                        break
    finally:
        if container is not None:
            try:
                container.close()
            except Exception:
                pass
        surface.close()

    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="WallMotion Low-RAM Win32 Wallpaper Player")
    parser.add_argument("--file", required=True, help="Path to MP4/WebM/GIF wallpaper")
    parser.add_argument("--monitor", type=int, default=0)
    parser.add_argument("--span", action="store_true")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--scale", default="fill", choices=("fill", "fit", "stretch"))
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Open standalone preview window instead of Desktop WorkerW",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    sys.exit(
        run_player(
            file_path=Path(args.file),
            monitor_index=args.monitor,
            span_all=args.span,
            target_fps=args.fps,
            scale_mode=args.scale,
            attach_to_desktop=not args.preview,
        )
    )
