"""Tests for Win32 WorkerW discovery, monitor enumeration, Auto-Pause state machine, and tray icon."""

from __future__ import annotations

import sys

from core.performance_monitor import PerformanceMonitor
from core.single_instance import SingleInstanceGuard
from core.tray_service import create_tray_icon_image
from core.win32_workerw import (
    WorkerWDesktopManager,
    enumerate_monitors,
    get_virtual_screen_bounds,
)


def test_monitor_enumeration_and_virtual_bounds() -> None:
    monitors = enumerate_monitors()
    assert len(monitors) >= 1
    primary = monitors[0]
    assert primary.width > 0 and primary.height > 0

    _vx, _vy, vw, vh = get_virtual_screen_bounds()
    assert vw >= primary.width
    assert vh >= primary.height


def test_workerw_initialization_diagnostics() -> None:
    mgr = WorkerWDesktopManager()
    if sys.platform == "win32":
        ok = mgr.initialize_workerw()
        assert ok is True
        diag = mgr.get_diagnostics()
        assert diag["progman_hwnd"] is not None
        assert diag["monitors_count"] >= 1


def test_performance_monitor_auto_pause_state_machine() -> None:
    sim_fullscreen = {"active": False}
    sim_battery = {"active": False}

    mon = PerformanceMonitor(
        on_snapshot=lambda _s: None,
        fullscreen_detector=lambda: sim_fullscreen["active"],
        battery_detector=lambda: sim_battery["active"],
    )

    # 1. Idle when no wallpaper active
    snap_idle = mon.evaluate_once()
    assert snap_idle.state == "IDLE"
    assert snap_idle.ram_mb > 0

    # 2. Playing when wallpaper active and no fullscreen/battery trigger
    mon.has_active_wallpaper = True
    assert mon.evaluate_once().state == "PLAYING"

    # 3. Auto-pause when fullscreen game detected
    sim_fullscreen["active"] = True
    snap_game = mon.evaluate_once()
    assert snap_game.state == "PAUSED_GAME"
    assert snap_game.fullscreen_app_detected is True

    # 4. Auto-pause on battery when not in fullscreen
    sim_fullscreen["active"] = False
    sim_battery["active"] = True
    snap_batt = mon.evaluate_once()
    assert snap_batt.state == "PAUSED_BATTERY"
    assert snap_batt.on_battery is True

    # 5. Manual pause overrides automatic playback
    sim_battery["active"] = False
    mon.manual_paused = True
    assert mon.evaluate_once().state == "PAUSED_MANUAL"


def test_tray_icon_generation() -> None:
    icon = create_tray_icon_image(64)
    assert icon.size == (64, 64)
    assert icon.mode == "RGBA"


def test_single_instance_mutex_blocks_duplicate_and_wakes(tmp_path) -> None:
    mutex = "Local\\WallMotionTestUniqueMutex_948271"
    wake = tmp_path / "wake.signal"
    first = SingleInstanceGuard(mutex_name=mutex, wake_file=wake)
    second = SingleInstanceGuard(mutex_name=mutex, wake_file=wake)

    try:
        assert first.acquire() is True
        # Second instance must be blocked from cloning
        assert second.acquire() is False
        second.signal_existing_instance(window_title="__nonexistent_window__")
        assert first.consume_wake_signal() is True
        assert first.consume_wake_signal() is False
    finally:
        first.release()

    # Once first exits cleanly, a fresh launch can acquire again
    third = SingleInstanceGuard(mutex_name=mutex, wake_file=wake)
    try:
        assert third.acquire() is True
    finally:
        third.release()
