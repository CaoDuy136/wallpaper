"""Wallpaper library management with automatic wallpapers/ folder scanning."""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from core.config import (
    AppSettings,
    SettingsStore,
    WallpaperItem,
    get_thumbnails_dir,
    get_wallpapers_dir,
)
from core.media_engine import (
    extract_thumbnail,
    is_supported_media,
    probe_media,
)


class LibraryManager:
    """Manages user-supplied animated wallpapers and high-DPI thumbnails."""

    def __init__(
        self,
        store: Optional[SettingsStore] = None,
        thumbnails_dir: Optional[Path] = None,
        wallpapers_dir: Optional[Path] = None,
    ) -> None:
        self.store = store or SettingsStore()
        self.thumbnails_dir = thumbnails_dir or get_thumbnails_dir()
        self.wallpapers_dir = wallpapers_dir or get_wallpapers_dir()
        self.wallpapers_dir.mkdir(parents=True, exist_ok=True)
        self.settings: AppSettings = self.store.load()

    def sync_wallpapers_folder(self) -> List[WallpaperItem]:
        """Prune deleted entries and auto-import any supported media dropped into wallpapers/."""
        kept: List[WallpaperItem] = []
        changed = False
        for item in self.settings.wallpapers:
            if Path(item.file_path).exists():
                kept.append(item)
            else:
                changed = True
                if item.thumbnail_path:
                    try:
                        Path(item.thumbnail_path).unlink(missing_ok=True)
                    except OSError:
                        pass
                if self.settings.active_wallpaper_id == item.id:
                    self.settings.active_wallpaper_id = None

        self.settings.wallpapers = kept

        if self.wallpapers_dir.exists():
            candidates = sorted(
                (p for p in self.wallpapers_dir.iterdir() if p.is_file() and is_supported_media(p)),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            for media_file in candidates:
                try:
                    before = len(self.settings.wallpapers)
                    self.add_wallpaper(media_file)
                    if len(self.settings.wallpapers) != before:
                        changed = True
                except Exception:
                    continue

        if changed:
            self.store.save(self.settings)

        return list(self.settings.wallpapers)

    def list_wallpapers(self) -> List[WallpaperItem]:
        return list(self.settings.wallpapers)

    def get_by_id(self, wallpaper_id: Optional[str]) -> Optional[WallpaperItem]:
        if not wallpaper_id:
            return None
        for item in self.settings.wallpapers:
            if item.id == wallpaper_id:
                return item
        return None

    def add_wallpaper(
        self,
        file_path: str | Path,
        title: Optional[str] = None,
    ) -> WallpaperItem:
        """Import a validated MP4/WebM/GIF file into the library."""
        path = Path(file_path).resolve()
        if not path.exists():
            raise FileNotFoundError(f"Không tìm thấy tệp: {path}")
        if not is_supported_media(path):
            raise ValueError(
                f"Định dạng '{path.suffix}' chưa được hỗ trợ. Vui lòng chọn MP4, WebM hoặc GIF."
            )

        for existing in self.settings.wallpapers:
            if Path(existing.file_path).resolve() == path:
                return existing

        meta = probe_media(path)
        item_id = uuid.uuid4().hex[:10]
        thumb_path = self.thumbnails_dir / f"{item_id}.jpg"
        try:
            extract_thumbnail(path, thumb_path)
            thumb_str = str(thumb_path)
        except Exception:
            thumb_str = ""

        item = WallpaperItem(
            id=item_id,
            title=title or path.stem.replace("_", " ").replace("-", " ").title(),
            file_path=str(path),
            media_type=meta.media_type,
            resolution=meta.resolution,
            fps=meta.fps,
            duration_sec=meta.duration_sec,
            thumbnail_path=thumb_str,
            added_at=datetime.now().strftime("%d/%m/%Y %H:%M"),
        )
        self.settings.wallpapers.insert(0, item)
        self.store.save(self.settings)
        return item

    def remove_wallpaper(self, wallpaper_id: str) -> bool:
        target = self.get_by_id(wallpaper_id)
        if target is None:
            return False

        self.settings.wallpapers = [
            item for item in self.settings.wallpapers if item.id != wallpaper_id
        ]
        if self.settings.active_wallpaper_id == wallpaper_id:
            self.settings.active_wallpaper_id = None

        if target.thumbnail_path:
            try:
                Path(target.thumbnail_path).unlink(missing_ok=True)
            except OSError:
                pass

        self.store.save(self.settings)
        return True

    def get_next_wallpaper(self, current_id: Optional[str]) -> Optional[WallpaperItem]:
        items = self.settings.wallpapers
        if not items:
            return None
        if not current_id:
            return items[0]
        for idx, item in enumerate(items):
            if item.id == current_id:
                return items[(idx + 1) % len(items)]
        return items[0]

    def save_settings(self) -> None:
        self.store.save(self.settings)
