"""Programmatically drawn 2x supersampled vector icons for WallMotion Desktop UI."""

from __future__ import annotations

from typing import Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw


def _render_icon(
    draw_fn,
    size: int = 18,
    light_color: Tuple[int, int, int, int] = (51, 65, 85, 255),
    dark_color: Tuple[int, int, int, int] = (226, 232, 240, 255),
) -> ctk.CTkImage:
    """Render an anti-aliased 3x supersampled dual-theme CTkImage icon."""
    scale = 3
    s = size * scale

    light_img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(light_img), s, light_color)
    light_img = light_img.resize((size, size), Image.Resampling.LANCZOS)

    dark_img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(dark_img), s, dark_color)
    dark_img = dark_img.resize((size, size), Image.Resampling.LANCZOS)

    return ctk.CTkImage(light_image=light_img, dark_image=dark_img, size=(size, size))


def make_logo_badge(size: int = 34) -> ctk.CTkImage:
    """Draw the signature WallMotion dark squircle badge with blue->violet W mark."""
    scale = 3
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle(
        (2, 2, s - 3, s - 3),
        radius=int(s * 0.28),
        fill=(15, 23, 42, 255),
        outline=(99, 102, 241, 210),
        width=max(2, s // 22),
    )
    w_pts = [
        (s * 0.21, s * 0.69),
        (s * 0.34, s * 0.34),
        (s * 0.50, s * 0.58),
        (s * 0.66, s * 0.34),
        (s * 0.79, s * 0.69),
    ]
    stroke = max(4, s // 11)
    d.line(w_pts[:3], fill=(56, 189, 248, 255), width=stroke, joint="curve")
    d.line(w_pts[2:], fill=(168, 85, 247, 255), width=stroke, joint="curve")
    r = max(3, s // 16)
    d.ellipse((s * 0.5 - r, s * 0.22 - r, s * 0.5 + r, s * 0.22 + r), fill=(56, 189, 248, 255))

    final = img.resize((size, size), Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=final, dark_image=final, size=(size, size))


def make_empty_illustration(size: int = 60) -> ctk.CTkImage:
    """Draw a sleek media frame illustration for the empty library state."""
    scale = 3
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle(
        (4, 4, s - 5, s - 5),
        radius=int(s * 0.25),
        fill=(23, 32, 54, 255),
        outline=(56, 189, 248, 120),
        width=max(2, s // 30),
    )
    # Play triangle inside film frame
    tri = [
        (s * 0.41, s * 0.33),
        (s * 0.41, s * 0.67),
        (s * 0.68, s * 0.50),
    ]
    d.polygon(tri, fill=(99, 102, 241, 255))
    d.line(tri + [tri[0]], fill=(56, 189, 248, 230), width=max(2, s // 34))

    final = img.resize((size, size), Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=final, dark_image=final, size=(size, size))


def make_grid_icon(size: int = 17) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        w = max(2, s // 11)
        pad = int(s * 0.14)
        mid = s // 2
        gap = max(2, s // 14)
        r = max(2, s // 10)
        d.rounded_rectangle((pad, pad, mid - gap, mid - gap), radius=r, outline=c, width=w)
        d.rounded_rectangle((mid + gap, pad, s - pad, mid - gap), radius=r, outline=c, width=w)
        d.rounded_rectangle((pad, mid + gap, mid - gap, s - pad), radius=r, outline=c, width=w)
        d.rounded_rectangle((mid + gap, mid + gap, s - pad, s - pad), radius=r, outline=c, width=w)

    return _render_icon(_draw, size)


def make_sliders_icon(size: int = 17) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        w = max(2, s // 11)
        for y_frac, x_knob in ((0.26, 0.35), (0.50, 0.68), (0.74, 0.42)):
            y = int(s * y_frac)
            d.line((int(s * 0.14), y, int(s * 0.86), y), fill=c, width=w)
            kx = int(s * x_knob)
            kr = max(3, s // 10)
            d.ellipse((kx - kr, y - kr, kx + kr, y + kr), fill=c)

    return _render_icon(_draw, size)


def make_monitor_icon(size: int = 17) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        w = max(2, s // 11)
        d.rounded_rectangle(
            (int(s * 0.12), int(s * 0.16), int(s * 0.88), int(s * 0.68)),
            radius=max(3, s // 10),
            outline=c,
            width=w,
        )
        d.line((s // 2, int(s * 0.68), s // 2, int(s * 0.84)), fill=c, width=w)
        d.line((int(s * 0.32), int(s * 0.84), int(s * 0.68), int(s * 0.84)), fill=c, width=w)

    return _render_icon(_draw, size)


def make_plus_icon(size: int = 16) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        w = max(3, s // 9)
        d.line((s // 2, int(s * 0.18), s // 2, int(s * 0.82)), fill=c, width=w)
        d.line((int(s * 0.18), s // 2, int(s * 0.82), s // 2), fill=c, width=w)

    return _render_icon(_draw, size, light_color=(255, 255, 255, 255), dark_color=(255, 255, 255, 255))


def make_folder_icon(size: int = 16) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        w = max(2, s // 11)
        pts = [
            (s * 0.12, s * 0.24),
            (s * 0.40, s * 0.24),
            (s * 0.48, s * 0.34),
            (s * 0.88, s * 0.34),
            (s * 0.88, s * 0.78),
            (s * 0.12, s * 0.78),
            (s * 0.12, s * 0.24),
        ]
        d.line(pts, fill=c, width=w, joint="curve")

    return _render_icon(_draw, size)


def make_refresh_icon(size: int = 15) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        w = max(2, s // 10)
        pad = int(s * 0.18)
        d.arc((pad, pad, s - pad, s - pad), start=35, end=315, fill=c, width=w)
        # Arrow tip near top-right
        d.polygon(
            [(s * 0.78, s * 0.18), (s * 0.84, s * 0.39), (s * 0.62, s * 0.34)],
            fill=c,
        )

    return _render_icon(_draw, size)


def make_play_icon(size: int = 14) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        d.polygon([(s * 0.26, s * 0.18), (s * 0.26, s * 0.82), (s * 0.82, s * 0.50)], fill=c)

    return _render_icon(_draw, size, light_color=(255, 255, 255, 255), dark_color=(255, 255, 255, 255))


def make_pause_icon(size: int = 14) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        d.rounded_rectangle((s * 0.22, s * 0.18, s * 0.42, s * 0.82), radius=2, fill=c)
        d.rounded_rectangle((s * 0.58, s * 0.18, s * 0.78, s * 0.82), radius=2, fill=c)

    return _render_icon(_draw, size)


def make_stop_icon(size: int = 13) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        d.rounded_rectangle((s * 0.22, s * 0.22, s * 0.78, s * 0.78), radius=3, fill=c)

    return _render_icon(_draw, size)


def make_eye_icon(size: int = 15) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        w = max(2, s // 11)
        d.arc((s * 0.10, s * 0.24, s * 0.90, s * 0.76), start=180, end=360, fill=c, width=w)
        d.arc((s * 0.10, s * 0.24, s * 0.90, s * 0.76), start=0, end=180, fill=c, width=w)
        r = max(3, s // 8)
        d.ellipse((s * 0.5 - r, s * 0.5 - r, s * 0.5 + r, s * 0.5 + r), fill=c)

    return _render_icon(_draw, size)


def make_trash_icon(size: int = 15) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        w = max(2, s // 11)
        d.line((s * 0.18, s * 0.26, s * 0.82, s * 0.26), fill=c, width=w)
        d.line((s * 0.36, s * 0.16, s * 0.64, s * 0.16), fill=c, width=w)
        d.rounded_rectangle((s * 0.26, s * 0.28, s * 0.74, s * 0.84), radius=3, outline=c, width=w)
        d.line((s * 0.42, s * 0.42, s * 0.42, s * 0.70), fill=c, width=w)
        d.line((s * 0.58, s * 0.42, s * 0.58, s * 0.70), fill=c, width=w)

    return _render_icon(_draw, size, light_color=(225, 29, 72, 255), dark_color=(251, 113, 133, 255))


def make_power_badge(size: int = 56) -> ctk.CTkImage:
    """Draw a glowing circular rose-crimson emblem with a crisp power icon for exit dialog."""
    scale = 3
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Outer soft glow ring
    d.ellipse((3, 3, s - 4, s - 4), fill=(52, 16, 30, 220), outline=(244, 63, 94, 115), width=max(3, s // 28))
    # Inner elevated circle
    inset = int(s * 0.12)
    d.ellipse((inset, inset, s - inset - 1, s - inset - 1), fill=(76, 18, 38, 255))

    # Crisp power arc + vertical stem
    arc_pad = int(s * 0.30)
    stroke = max(6, s // 14)
    d.arc((arc_pad, arc_pad, s - arc_pad, s - arc_pad), start=-52, end=232, fill=(253, 164, 175, 255), width=stroke)
    d.line((s // 2, int(s * 0.23), s // 2, int(s * 0.48)), fill=(255, 241, 242, 255), width=stroke)

    final = img.resize((size, size), Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=final, dark_image=final, size=(size, size))


def make_power_icon(size: int = 14) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        w = max(2, s // 10)
        pad = int(s * 0.18)
        d.arc((pad, pad, s - pad, s - pad), start=-50, end=230, fill=c, width=w)
        d.line((s // 2, int(s * 0.12), s // 2, int(s * 0.46)), fill=c, width=w)

    return _render_icon(_draw, size, light_color=(255, 255, 255, 255), dark_color=(255, 255, 255, 255))


def make_tray_min_icon(size: int = 14) -> ctk.CTkImage:
    def _draw(d: ImageDraw.ImageDraw, s: int, c) -> None:
        w = max(2, s // 10)
        d.rounded_rectangle(
            (int(s * 0.14), int(s * 0.16), int(s * 0.86), int(s * 0.84)),
            radius=max(3, s // 10),
            outline=c,
            width=w,
        )
        d.line((int(s * 0.32), int(s * 0.64), int(s * 0.68), int(s * 0.64)), fill=c, width=w)

    return _render_icon(_draw, size)
