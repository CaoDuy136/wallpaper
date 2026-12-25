"""Low-RAM media probing, rounded thumbnails, and PyAV decoder (lazy-loaded)."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageSequence


SUPPORTED_VIDEO_EXTS = {".mp4", ".webm", ".mov", ".avi", ".mkv"}
SUPPORTED_GIF_EXTS = {".gif"}
SUPPORTED_EXTS = SUPPORTED_VIDEO_EXTS | SUPPORTED_GIF_EXTS


@dataclass(frozen=True)
class MediaMetadata:
    media_type: str
    width: int
    height: int
    fps: float
    duration_sec: float

    @property
    def resolution(self) -> str:
        return f"{self.width}x{self.height}"


def is_supported_media(path: str | Path) -> bool:
    return Path(path).suffix.lower() in SUPPORTED_EXTS


def probe_media(file_path: str | Path) -> MediaMetadata:
    """Inspect video or GIF metadata using lazy-loaded PyAV (zero OpenCV overhead)."""
    path = Path(file_path)
    ext = path.suffix.lower()
    if ext in SUPPORTED_GIF_EXTS:
        with Image.open(path) as img:
            w, h = img.size
            durations: List[int] = []
            for frame in ImageSequence.Iterator(img):
                durations.append(max(20, int(frame.info.get("duration", 50))))
            total_ms = sum(durations) or 1000
            frame_count = max(1, len(durations))
            avg_fps = round(frame_count / (total_ms / 1000.0), 1)
            return MediaMetadata(
                media_type="GIF",
                width=w,
                height=h,
                fps=max(1.0, min(60.0, avg_fps)),
                duration_sec=round(total_ms / 1000.0, 2),
            )

    import av

    try:
        container = av.open(str(path))
    except Exception as exc:
        raise ValueError(f"Không thể mở tệp video: {path}") from exc

    try:
        if not container.streams.video:
            raise ValueError(f"Tệp không chứa luồng video: {path}")
        stream = container.streams.video[0]
        cctx = stream.codec_context
        w = max(1, int(cctx.width or 1280))
        h = max(1, int(cctx.height or 720))
        fps = float(stream.average_rate or stream.guessed_rate or 30.0)
        if fps <= 0:
            fps = 30.0
        duration = (
            round(float(container.duration) / 1_000_000.0, 2)
            if container.duration
            else 0.0
        )
        media_type = "WEBM" if ext == ".webm" else "MP4"
        return MediaMetadata(
            media_type=media_type,
            width=w,
            height=h,
            fps=round(fps, 1),
            duration_sec=duration,
        )
    finally:
        container.close()


def resize_frame_pil(
    image: Image.Image,
    target_w: int,
    target_h: int,
    scale_mode: str = "fill",
) -> Image.Image:
    """Resize a PIL RGB image to (target_w, target_h) using fill, fit, or stretch."""
    target_w = max(16, int(target_w))
    target_h = max(16, int(target_h))
    src_w, src_h = image.size
    if src_w == target_w and src_h == target_h:
        return image

    if scale_mode == "stretch":
        return image.resize((target_w, target_h), Image.Resampling.BILINEAR)

    if scale_mode == "fit":
        scale = min(target_w / src_w, target_h / src_h)
        new_w = max(1, int(round(src_w * scale)))
        new_h = max(1, int(round(src_h * scale)))
        resized = image.resize((new_w, new_h), Image.Resampling.BILINEAR)
        canvas = Image.new("RGB", (target_w, target_h), (9, 13, 22))
        canvas.paste(resized, ((target_w - new_w) // 2, (target_h - new_h) // 2))
        return canvas

    scale = max(target_w / src_w, target_h / src_h)
    new_w = max(target_w, int(round(src_w * scale)))
    new_h = max(target_h, int(round(src_h * scale)))
    resized = image.resize((new_w, new_h), Image.Resampling.BILINEAR)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def apply_rounded_corners(image: Image.Image, radius: int = 16) -> Image.Image:
    """Return RGBA image with smooth anti-aliased rounded corners for modern cards."""
    rgba = image.convert("RGBA")
    w, h = rgba.size
    mask = Image.new("L", (w * 2, h * 2), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=radius * 2, fill=255)
    mask = mask.resize((w, h), Image.Resampling.LANCZOS)
    rgba.putalpha(mask)
    return rgba


def extract_thumbnail(
    file_path: str | Path,
    output_path: str | Path,
    size: Tuple[int, int] = (480, 270),
) -> Path:
    """Extract a sharp 16:9 thumbnail image from a video or GIF file."""
    path = Path(file_path)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    if path.suffix.lower() in SUPPORTED_GIF_EXTS:
        with Image.open(path) as img:
            frame = img.convert("RGB")
            thumb = resize_frame_pil(frame, size[0], size[1], scale_mode="fill")
            thumb.save(out, format="JPEG", quality=90)
            return out

    import av

    container = av.open(str(path))
    try:
        stream = container.streams.video[0]
        stream.codec_context.thread_type = "SLICE"
        stream.codec_context.thread_count = 1
        # Seek slightly into video for a representative non-black frame when possible
        if container.duration and container.duration > 2_000_000:
            try:
                container.seek(min(container.duration // 4, 2_000_000))
            except Exception:
                pass
        pil_img = None
        for frame in container.decode(video=0):
            pil_img = frame.to_image()
            break
        if pil_img is None:
            container.seek(0)
            for frame in container.decode(video=0):
                pil_img = frame.to_image()
                break
        if pil_img is None:
            raise ValueError(f"Không đọc được khung hình từ video: {path}")

        thumb = resize_frame_pil(pil_img.convert("RGB"), size[0], size[1], scale_mode="fill")
        thumb.save(out, format="JPEG", quality=90)
        return out
    finally:
        container.close()


class MediaDecoderWorker:
    """Lightweight single-thread PyAV/Pillow BGRA decoder (for tests & offline utilities)."""

    def __init__(
        self,
        file_path: str | Path,
        target_size: Tuple[int, int],
        on_frame: Callable[[Tuple[int, int, int]], None],
        target_fps: int = 30,
        scale_mode: str = "fill",
    ) -> None:
        self.file_path = Path(file_path)
        self.target_size = (max(64, target_size[0]), max(64, target_size[1]))
        self.on_frame = on_frame
        self.target_fps = max(10, min(60, int(target_fps)))
        self.scale_mode = scale_mode

        self._stop_event = threading.Event()
        self._play_event = threading.Event()
        self._play_event.set()
        self._thread: Optional[threading.Thread] = None
        self.decoded_frames: int = 0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._play_event.set()
        self._thread = threading.Thread(
            target=self._run, name="WallMotionMediaDecoder", daemon=True
        )
        self._thread.start()

    def pause(self) -> None:
        self._play_event.clear()

    def resume(self) -> None:
        self._play_event.set()

    def is_paused(self) -> bool:
        return not self._play_event.is_set()

    def stop(self) -> None:
        self._stop_event.set()
        self._play_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _run(self) -> None:
        if self.file_path.suffix.lower() in SUPPORTED_GIF_EXTS:
            self._decode_gif_loop()
        else:
            self._decode_video_loop()

    def _decode_gif_loop(self) -> None:
        try:
            with Image.open(self.file_path) as img:
                raw_frames: List[Tuple[int, int, float]] = []
                for frame in ImageSequence.Iterator(img):
                    if self._stop_event.is_set():
                        return
                    dur = max(0.025, float(frame.info.get("duration", 50)) / 1000.0)
                    w, h = frame.size
                    raw_frames.append((h, w, dur))
        except Exception:
            return

        if not raw_frames:
            return

        idx = 0
        while not self._stop_event.is_set():
            self._play_event.wait()
            if self._stop_event.is_set():
                break
            t0 = time.perf_counter()
            fh, fw, frame_dur = raw_frames[idx]
            idx = (idx + 1) % len(raw_frames)
            self.decoded_frames += 1
            try:
                self.on_frame((fh, fw, 4))
            except Exception:
                pass
            min_interval = 1.0 / max(10, self.target_fps)
            sleep_sec = max(frame_dur, min_interval) - (time.perf_counter() - t0)
            if sleep_sec > 0:
                self._stop_event.wait(sleep_sec)

    def _decode_video_loop(self) -> None:
        import av

        try:
            container = av.open(str(self.file_path))
        except Exception:
            return

        try:
            stream = container.streams.video[0]
            cctx = stream.codec_context
            cctx.thread_type = "SLICE"
            cctx.thread_count = 1
            native_fps = float(stream.average_rate or stream.guessed_rate or 30.0)
            if native_fps <= 1.0:
                native_fps = 30.0

            ow = max(16, (min(cctx.width, self.target_size[0]) // 8) * 8)
            oh = max(16, int(round(cctx.height * (ow / float(max(1, cctx.width))))))

            while not self._stop_event.is_set():
                for frame in container.decode(video=0):
                    self._play_event.wait()
                    if self._stop_event.is_set():
                        break
                    t0 = time.perf_counter()
                    bgra = frame.reformat(width=ow, height=oh, format="bgra")
                    self.decoded_frames += 1
                    try:
                        self.on_frame((bgra.height, bgra.width, 4))
                    except Exception:
                        pass
                    effective_fps = min(native_fps, float(self.target_fps))
                    frame_interval = 1.0 / max(10.0, effective_fps)
                    sleep_sec = frame_interval - (time.perf_counter() - t0)
                    if sleep_sec > 0:
                        self._stop_event.wait(sleep_sec)
                if not self._stop_event.is_set():
                    container.seek(0)
        finally:
            container.close()
