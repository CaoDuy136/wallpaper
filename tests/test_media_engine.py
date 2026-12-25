"""Tests for PyAV probing, BGRA decoding, rounded thumbnails, and Win32 StretchDIBits rect math."""

from __future__ import annotations

import time
from pathlib import Path

import av
from PIL import Image

from core.media_engine import (
    MediaDecoderWorker,
    apply_rounded_corners,
    probe_media,
    resize_frame_pil,
)
from core.player_worker import compute_blit_rect


def _create_fixtures(tmp_path: Path) -> list[Path]:
    gif_path = tmp_path / "clip.gif"
    frames = [Image.new("RGB", (320, 180), (30, 80 + i * 25, 200)) for i in range(6)]
    frames[0].save(gif_path, save_all=True, append_images=frames[1:], duration=40, loop=0)

    mp4_path = tmp_path / "clip.mp4"
    with av.open(str(mp4_path), mode="w") as container:
        stream = container.add_stream("mpeg4", rate=24)
        stream.codec_context.width = 320
        stream.codec_context.height = 180
        stream.codec_context.pix_fmt = "yuv420p"
        for i in range(20):
            img = Image.new("RGB", (320, 180), (30, 60 + i * 5, 180))
            vf = av.VideoFrame.from_image(img)
            for packet in stream.encode(vf):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)
    return [gif_path, mp4_path]


def test_resize_modes_and_rounded_corners() -> None:
    src = Image.new("RGB", (640, 360), (20, 40, 90))
    for mode in ("fill", "fit", "stretch"):
        out = resize_frame_pil(src, 300, 300, scale_mode=mode)
        assert out.size == (300, 300)
        assert out.mode == "RGB"

    rounded = apply_rounded_corners(src, radius=16)
    assert rounded.mode == "RGBA"
    assert rounded.size == (640, 360)
    assert rounded.getpixel((0, 0))[3] == 0


def test_compute_blit_rect_modes() -> None:
    dx, dy, dw, dh, sx, sy, sw, sh = compute_blit_rect(1920, 1080, 1600, 1200, "fill")
    assert (dx, dy, dw, dh) == (0, 0, 1600, 1200)
    assert sx > 0 and sw < 1920 and sh == 1080

    dx, dy, dw, dh, sx, sy, sw, sh = compute_blit_rect(1920, 1080, 1600, 1200, "fit")
    assert dx == 0 and dy > 0 and dw == 1600 and dh < 1200
    assert (sx, sy, sw, sh) == (0, 0, 1920, 1080)

    assert compute_blit_rect(1920, 1080, 1600, 1200, "stretch") == (
        0,
        0,
        1600,
        1200,
        0,
        0,
        1920,
        1080,
    )


def test_probe_and_decode_bgra_gif_and_mp4_with_pause_resume(tmp_path: Path) -> None:
    for path in _create_fixtures(tmp_path):
        meta = probe_media(path)
        assert meta.width == 320 and meta.height == 180
        assert meta.fps > 0

        received = []
        worker = MediaDecoderWorker(
            file_path=path,
            target_size=(320, 180),
            on_frame=lambda shape: received.append(shape),
            target_fps=30,
        )
        worker.start()
        time.sleep(0.32)
        assert len(received) >= 2
        assert received[-1] == (180, 320, 4)

        worker.pause()
        assert worker.is_paused() is True
        time.sleep(0.1)
        count_while_paused = len(received)
        time.sleep(0.25)
        assert len(received) == count_while_paused

        worker.resume()
        time.sleep(0.28)
        assert len(received) > count_while_paused
        worker.stop()
