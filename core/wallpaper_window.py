"""Subprocess controller for the isolated PyAV + Win32 wallpaper player.

Handles full process-tree cleanup (including Windows .venv pythonw launcher children)
so no orphaned processes remain and RAM monitoring matches Task Manager accurately.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

import psutil

from core.win32_workerw import WorkerWDesktopManager


CREATE_NO_WINDOW = 0x08000000


class WallpaperRendererWindow:
    """Manages lifecycle and stdin JSON IPC for core/player_worker.py."""

    def __init__(
        self,
        _master: object,
        desktop_manager: WorkerWDesktopManager,
    ) -> None:
        self._desktop = desktop_manager
        self._proc: Optional[subprocess.Popen] = None
        self._paused: bool = False
        self._attached_to_desktop: bool = False
        self._current_file: Optional[Path] = None

    @property
    def is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def player_pid(self) -> Optional[int]:
        """Return the real worker PID (resolving past the Windows .venv stub if present)."""
        if not self.is_running or self._proc is None:
            return None
        try:
            children = psutil.Process(self._proc.pid).children(recursive=True)
            if children:
                return children[-1].pid
        except Exception:
            pass
        return self._proc.pid

    @property
    def root_pid(self) -> Optional[int]:
        if self.is_running and self._proc is not None:
            return self._proc.pid
        return None

    def _build_launch_cmd(
        self,
        file_path: Path,
        monitor_index: int,
        span_all: bool,
        target_fps: int,
        scale_mode: str,
        attach_to_desktop: bool,
    ) -> List[str]:
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--player-worker"]
        else:
            worker_script = Path(__file__).resolve().parent / "player_worker.py"
            py_exe = Path(sys.executable)
            pyw = py_exe.with_name("pythonw.exe")
            interpreter = str(pyw if pyw.exists() else py_exe)
            cmd = [interpreter, str(worker_script)]

        cmd.extend(
            [
                "--file",
                str(file_path),
                "--monitor",
                str(monitor_index),
                "--fps",
                str(max(10, min(60, int(target_fps)))),
                "--scale",
                scale_mode,
            ]
        )
        if span_all:
            cmd.append("--span")
        if not attach_to_desktop:
            cmd.append("--preview")
        return cmd

    def start(
        self,
        file_path: str | Path,
        monitor_index: int = 0,
        span_all: bool = False,
        target_fps: int = 30,
        scale_mode: str = "fill",
        attach_to_desktop: bool = True,
    ) -> bool:
        self.stop(refresh_desktop=False)

        path = Path(file_path)
        if not path.exists():
            return False

        cmd = self._build_launch_cmd(
            file_path=path,
            monitor_index=monitor_index,
            span_all=span_all,
            target_fps=target_fps,
            scale_mode=scale_mode,
            attach_to_desktop=attach_to_desktop,
        )

        creationflags = CREATE_NO_WINDOW if sys.platform == "win32" else 0
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                creationflags=creationflags,
            )
        except Exception:
            self._proc = None
            return False

        self._paused = False
        self._attached_to_desktop = attach_to_desktop
        self._current_file = path
        return True

    def _send_ipc(self, payload: dict) -> None:
        if not self.is_running or self._proc is None or self._proc.stdin is None:
            return
        try:
            self._proc.stdin.write(json.dumps(payload) + "\n")
            self._proc.stdin.flush()
        except OSError:
            pass

    def pause(self) -> None:
        self._paused = True
        self._send_ipc({"cmd": "pause"})

    def resume(self) -> None:
        self._paused = False
        self._send_ipc({"cmd": "resume"})

    def update_playback_settings(
        self,
        target_fps: Optional[int] = None,
        scale_mode: Optional[str] = None,
    ) -> None:
        payload: dict = {"cmd": "config"}
        if target_fps is not None:
            payload["target_fps"] = max(10, min(60, int(target_fps)))
        if scale_mode is not None:
            payload["scale_mode"] = scale_mode
        if len(payload) > 1:
            self._send_ipc(payload)

    def stop(self, refresh_desktop: bool = True) -> None:
        was_attached = self._attached_to_desktop
        self._paused = False
        self._attached_to_desktop = False

        if self._proc is not None:
            proc = self._proc
            self._proc = None
            children: List[psutil.Process] = []
            try:
                children = psutil.Process(proc.pid).children(recursive=True)
            except Exception:
                children = []

            try:
                if proc.poll() is None and proc.stdin is not None:
                    proc.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
                    proc.stdin.flush()
                    proc.stdin.close()
                proc.wait(timeout=1.5)
            except Exception:
                # Terminate full process tree (stub + real child) to guarantee zero orphan RAM
                for child in children:
                    try:
                        child.terminate()
                    except Exception:
                        pass
                try:
                    proc.terminate()
                    proc.wait(timeout=1.0)
                except Exception:
                    for child in children:
                        try:
                            child.kill()
                        except Exception:
                            pass
                    try:
                        proc.kill()
                    except Exception:
                        pass

        if was_attached and refresh_desktop:
            self._desktop.detach_and_refresh(0)
