"""Windows System Tray integration using pystray."""

from __future__ import annotations

import threading
from typing import Callable, Optional

from PIL import Image, ImageDraw
import pystray


def create_tray_icon_image(size: int = 64) -> Image.Image:
    """Draw WallMotion geometric W monogram icon in memory."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded dark obsidian background tile
    draw.rounded_rectangle(
        (2, 2, size - 3, size - 3),
        radius=16,
        fill=(13, 19, 34, 255),
        outline=(99, 102, 241, 220),
        width=2,
    )

    # Stylized electric blue -> neon violet W mark
    pts = [
        (size * 0.20, size * 0.68),
        (size * 0.34, size * 0.34),
        (size * 0.50, size * 0.58),
        (size * 0.66, size * 0.34),
        (size * 0.80, size * 0.68),
    ]
    draw.line(pts[:3], fill=(56, 189, 248, 255), width=5, joint="curve")
    draw.line(pts[2:], fill=(168, 85, 247, 255), width=5, joint="curve")
    # Center cyan pulse dot
    r = max(3, size // 16)
    draw.ellipse((size * 0.5 - r, size * 0.22 - r, size * 0.5 + r, size * 0.22 + r), fill=(56, 189, 248, 255))
    return img


class SystemTrayService:
    """Background system tray icon with quick playback controls."""

    def __init__(
        self,
        on_show: Callable[[], None],
        on_toggle_pause: Callable[[], None],
        on_next_wallpaper: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self._on_show = on_show
        self._on_toggle_pause = on_toggle_pause
        self._on_next_wallpaper = on_next_wallpaper
        self._on_quit = on_quit
        self._icon: Optional[pystray.Icon] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._icon is not None:
            return

        menu = pystray.Menu(
            pystray.MenuItem("Mở WallMotion", lambda _i, _m: self._on_show(), default=True),
            pystray.MenuItem("Tạm dừng / Tiếp tục", lambda _i, _m: self._on_toggle_pause()),
            pystray.MenuItem("Đổi hình nền tiếp theo", lambda _i, _m: self._on_next_wallpaper()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Thoát hoàn toàn", lambda _i, _m: self._on_quit()),
        )

        self._icon = pystray.Icon(
            "WallMotion",
            create_tray_icon_image(64),
            "WallMotion — Hình nền động Windows",
            menu,
        )
        self._thread = threading.Thread(
            target=self._icon.run, name="WallMotionTrayThread", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        icon = self._icon
        self._icon = None
        if icon is not None:
            try:
                # Hide first so Windows removes the tray icon immediately without leaving a ghost icon
                icon.visible = False
            except Exception:
                pass
            try:
                icon.stop()
            except Exception:
                pass
        if self._thread is not None and self._thread.is_alive():
            try:
                self._thread.join(timeout=1.0)
            except Exception:
                pass
        self._thread = None
