"""Configuration & JSON persistence layer for WallMotion."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional


APP_NAME = "WallMotion"
APP_VERSION = "1.0.0"


def get_app_root() -> Path:
    """Return base project/executable directory."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_data_dir() -> Path:
    """Return writable directory for settings, library metadata, and thumbnails."""
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / APP_NAME
    else:
        base = get_app_root() / "data"
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_thumbnails_dir() -> Path:
    thumbs = get_data_dir() / "thumbnails"
    thumbs.mkdir(parents=True, exist_ok=True)
    return thumbs


def get_wallpapers_dir() -> Path:
    """Return dedicated drop-in folder where users can place MP4/WebM/GIF files."""
    folder = get_app_root() / "wallpapers"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


@dataclass
class WallpaperItem:
    """Represents a single animated wallpaper entry in the user's library."""

    id: str
    title: str
    file_path: str
    media_type: str  # "MP4" | "WEBM" | "GIF"
    resolution: str = "1920x1080"
    fps: float = 30.0
    duration_sec: float = 0.0
    thumbnail_path: str = ""
    added_at: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "WallpaperItem":
        return cls(
            id=str(data.get("id", "")),
            title=str(data.get("title", "Untitled Wallpaper")),
            file_path=str(data.get("file_path", "")),
            media_type=str(data.get("media_type", "MP4")).upper(),
            resolution=str(data.get("resolution", "1920x1080")),
            fps=float(data.get("fps", 30.0)),
            duration_sec=float(data.get("duration_sec", 0.0)),
            thumbnail_path=str(data.get("thumbnail_path", "")),
            added_at=str(data.get("added_at", "")),
        )


@dataclass
class AppSettings:
    """Persistent user preferences for WallMotion."""

    active_wallpaper_id: Optional[str] = None
    target_fps: int = 30
    scale_mode: str = "fill"  # "fill" | "fit" | "stretch"
    auto_pause_fullscreen: bool = True
    auto_pause_battery: bool = True
    minimize_to_tray: bool = False
    selected_monitor_index: int = 0
    span_all_monitors: bool = False
    theme_mode: str = "dark"  # "dark" | "light"
    wallpapers: List[WallpaperItem] = field(default_factory=list)

    def to_dict(self) -> dict:
        raw = asdict(self)
        raw["wallpapers"] = [asdict(w) for w in self.wallpapers]
        return raw

    @classmethod
    def from_dict(cls, data: dict) -> "AppSettings":
        items = [
            WallpaperItem.from_dict(item)
            for item in data.get("wallpapers", [])
            if isinstance(item, dict)
        ]
        return cls(
            active_wallpaper_id=data.get("active_wallpaper_id"),
            target_fps=max(10, min(60, int(data.get("target_fps", 30)))),
            scale_mode=data.get("scale_mode", "fill")
            if data.get("scale_mode") in ("fill", "fit", "stretch")
            else "fill",
            auto_pause_fullscreen=bool(data.get("auto_pause_fullscreen", True)),
            auto_pause_battery=bool(data.get("auto_pause_battery", True)),
            minimize_to_tray=bool(data.get("minimize_to_tray", False)),
            selected_monitor_index=max(0, int(data.get("selected_monitor_index", 0))),
            span_all_monitors=bool(data.get("span_all_monitors", False)),
            theme_mode=data.get("theme_mode", "dark")
            if data.get("theme_mode") in ("dark", "light")
            else "dark",
            wallpapers=items,
        )


class SettingsStore:
    """Thread-safe JSON persistence store for AppSettings."""

    def __init__(self, settings_path: Optional[Path] = None) -> None:
        self.path = settings_path or (get_data_dir() / "settings.json")

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings()
        try:
            with self.path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return AppSettings.from_dict(data)
        except (OSError, json.JSONDecodeError, ValueError):
            pass
        return AppSettings()

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(".tmp")
        with tmp_path.open("w", encoding="utf-8") as f:
            json.dump(settings.to_dict(), f, ensure_ascii=False, indent=2)
        tmp_path.replace(self.path)
