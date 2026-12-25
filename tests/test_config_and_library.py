"""Unit & integration tests for SettingsStore and LibraryManager folder auto-sync."""

from __future__ import annotations

from pathlib import Path

import av
import pytest
from PIL import Image

from core.config import AppSettings, SettingsStore
from core.library_manager import LibraryManager


def _make_temp_gif(dest: Path) -> Path:
    frames = [Image.new("RGB", (160, 90), (20 + i * 30, 60, 180)) for i in range(4)]
    frames[0].save(dest, save_all=True, append_images=frames[1:], duration=50, loop=0)
    return dest


def _make_temp_mp4(dest: Path) -> Path:
    with av.open(str(dest), mode="w") as container:
        stream = container.add_stream("mpeg4", rate=24)
        stream.codec_context.width = 160
        stream.codec_context.height = 90
        stream.codec_context.pix_fmt = "yuv420p"
        for i in range(12):
            img = Image.new("RGB", (160, 90), (20, 40 + i * 10, 140))
            vf = av.VideoFrame.from_image(img)
            for packet in stream.encode(vf):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)
    return dest


def test_settings_store_roundtrip_and_clamping(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    initial = store.load()
    assert initial.target_fps == 30
    assert initial.auto_pause_fullscreen is True

    custom = AppSettings(
        target_fps=60,
        scale_mode="fit",
        auto_pause_fullscreen=False,
        auto_pause_battery=True,
        theme_mode="light",
    )
    store.save(custom)

    loaded = store.load()
    assert loaded.target_fps == 60
    assert loaded.scale_mode == "fit"
    assert loaded.auto_pause_fullscreen is False
    assert loaded.theme_mode == "light"


def test_settings_store_handles_corrupt_json(tmp_path: Path) -> None:
    bad_file = tmp_path / "settings.json"
    bad_file.write_text("{corrupt json", encoding="utf-8")
    store = SettingsStore(bad_file)
    recovered = store.load()
    assert isinstance(recovered, AppSettings)
    assert recovered.target_fps == 30


def test_library_stays_empty_by_default_and_syncs_user_wallpapers_folder(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    thumbs = tmp_path / "thumbs"
    wallpapers_dir = tmp_path / "wallpapers"
    mgr = LibraryManager(store=store, thumbnails_dir=thumbs, wallpapers_dir=wallpapers_dir)

    assert mgr.sync_wallpapers_folder() == []

    gif_file = _make_temp_gif(wallpapers_dir / "my_anime.gif")
    mp4_file = _make_temp_mp4(wallpapers_dir / "my_city.mp4")

    synced = mgr.sync_wallpapers_folder()
    assert len(synced) == 2
    assert {w.media_type for w in synced} == {"GIF", "MP4"}

    for item in synced:
        assert item.thumbnail_path
        assert Path(item.thumbnail_path).exists()

    first = synced[0]
    again = mgr.add_wallpaper(first.file_path)
    assert again.id == first.id
    assert len(mgr.list_wallpapers()) == 2

    nxt = mgr.get_next_wallpaper(first.id)
    assert nxt is not None and nxt.id != first.id

    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("not a video", encoding="utf-8")
    with pytest.raises(ValueError):
        mgr.add_wallpaper(txt_file)

    gif_file.unlink()
    remaining = mgr.sync_wallpapers_folder()
    assert len(remaining) == 1
    assert Path(remaining[0].file_path).resolve() == mp4_file.resolve()
