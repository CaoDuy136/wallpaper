"""Flagship Studio Dark UI for WallMotion Desktop Application."""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Dict, List, Optional

import customtkinter as ctk
from PIL import Image

from core.config import APP_NAME, APP_VERSION, WallpaperItem
from core.library_manager import LibraryManager
from core.media_engine import apply_rounded_corners
from core.performance_monitor import PerformanceMonitor, TelemetrySnapshot
from core.player_worker import trim_process_memory
from core.single_instance import SingleInstanceGuard
from core.tray_service import SystemTrayService
from core.wallpaper_window import WallpaperRendererWindow
from core.win32_workerw import WorkerWDesktopManager, enumerate_monitors
from ui.icons import (
    make_empty_illustration,
    make_eye_icon,
    make_folder_icon,
    make_grid_icon,
    make_logo_badge,
    make_monitor_icon,
    make_pause_icon,
    make_play_icon,
    make_plus_icon,
    make_power_badge,
    make_power_icon,
    make_refresh_icon,
    make_sliders_icon,
    make_stop_icon,
    make_trash_icon,
    make_tray_min_icon,
)
from ui.theme import COLORS, FONTS, RADIUS


class ExitConfirmDialog(ctk.CTkToplevel):
    """Frameless Obsidian Glass confirmation dialog matching flagship Windows 11 aesthetics."""

    def __init__(self, parent: ctk.CTk, is_wallpaper_running: bool = False) -> None:
        super().__init__(parent)
        self.choice: str = "cancel"  # "quit" | "tray" | "cancel"
        self._drag_x = 0
        self._drag_y = 0

        self.title("Xác nhận thoát WallMotion")
        self.overrideredirect(True)
        self.resizable(False, False)
        self.configure(fg_color=COLORS["bg_sidebar"])
        self.transient(parent)

        # Keep icon references alive for the modal lifetime
        self._dlg_icons = {
            "logo": make_logo_badge(20),
            "power_badge": make_power_badge(56),
            "power": make_power_icon(14),
            "tray": make_tray_min_icon(14),
        }

        w, h = 424, 312
        parent.update_idletasks()
        px = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
        py = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 2)
        self.geometry(f"{w}x{h}+{px}+{py}")

        # Outer elevated Obsidian card with crisp luminous rim
        shell = ctk.CTkFrame(
            self,
            corner_radius=16,
            fg_color=COLORS["bg_card"],
            border_width=1.5,
            border_color=COLORS["border_strong"],
        )
        shell.pack(fill="both", expand=True, padx=2, pady=2)

        # Subtle top header bar (draggable)
        top_bar = ctk.CTkFrame(shell, height=40, fg_color="transparent")
        top_bar.pack(fill="x", padx=14, pady=(10, 0))
        top_bar.bind("<ButtonPress-1>", self._start_drag)
        top_bar.bind("<B1-Motion>", self._on_drag)

        brand_lbl = ctk.CTkLabel(
            top_bar,
            text=f"  {APP_NAME}",
            image=self._dlg_icons["logo"],
            compound="left",
            font=FONTS["small_bold"],
            text_color=COLORS["text_secondary"],
        )
        brand_lbl.pack(side="left", padx=(2, 0))
        brand_lbl.bind("<ButtonPress-1>", self._start_drag)
        brand_lbl.bind("<B1-Motion>", self._on_drag)

        close_x = ctk.CTkButton(
            top_bar,
            text="✕",
            width=28,
            height=28,
            corner_radius=8,
            font=FONTS["small"],
            fg_color="transparent",
            hover_color=COLORS["bg_card_hover"],
            text_color=COLORS["text_muted"],
            command=lambda: self._finish("cancel"),
        )
        close_x.pack(side="right")

        # Hero Power Emblem
        ctk.CTkLabel(
            shell,
            image=self._dlg_icons["power_badge"],
            text="",
        ).pack(pady=(6, 10))

        # Bold Centered Headline
        ctk.CTkLabel(
            shell,
            text="Thoát hoàn toàn WallMotion?",
            font=("Segoe UI", 17, "bold"),
            text_color=COLORS["text_primary"],
        ).pack(padx=24)

        # Contextual Subtitle
        desc = (
            "Hình nền động đang chạy sẽ dừng lại và màn hình Desktop sẽ "
            "tự khôi phục về hình nền tĩnh mặc định của Windows."
            if is_wallpaper_running
            else "Đóng hẳn ứng dụng cùng biểu tượng khay hệ thống và giải phóng toàn bộ tiến trình nền."
        )
        ctk.CTkLabel(
            shell,
            text=desc,
            font=FONTS["small"],
            text_color=COLORS["text_secondary"],
            wraplength=356,
            justify="center",
        ).pack(padx=28, pady=(6, 18))

        # Primary 2-Button Action Row
        action_row = ctk.CTkFrame(shell, fg_color="transparent")
        action_row.pack(fill="x", padx=22, pady=(0, 8))
        action_row.grid_columnconfigure((0, 1), weight=1, uniform="exitbtn")

        ctk.CTkButton(
            action_row,
            text=" Thu xuống khay",
            image=self._dlg_icons["tray"],
            compound="left",
            font=FONTS["small_bold"],
            height=40,
            corner_radius=10,
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["border"],
            command=lambda: self._finish("tray"),
        ).grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            action_row,
            text=" Thoát hoàn toàn",
            image=self._dlg_icons["power"],
            compound="left",
            font=FONTS["small_bold"],
            height=40,
            corner_radius=10,
            fg_color=COLORS["danger"],
            hover_color=COLORS["danger_hover"],
            text_color="#FFFFFF",
            command=lambda: self._finish("quit"),
        ).grid(row=0, column=1, padx=(6, 0), sticky="ew")

        # Subtle Full-Width Cancel Link Button
        ctk.CTkButton(
            shell,
            text="Ở lại ứng dụng  (Esc)",
            font=FONTS["caption"],
            height=32,
            corner_radius=9,
            fg_color="transparent",
            hover_color=COLORS["bg_card_hover"],
            text_color=COLORS["text_muted"],
            command=lambda: self._finish("cancel"),
        ).pack(fill="x", padx=22, pady=(0, 14))

        self.bind("<Escape>", lambda _e: self._finish("cancel"))
        self.bind("<Return>", lambda _e: self._finish("quit"))
        self.protocol("WM_DELETE_WINDOW", lambda: self._finish("cancel"))

        # Apply native Windows 11 rounded corners + DWM shadow on frameless modal
        if sys.platform == "win32":
            try:
                import ctypes
                self.update_idletasks()
                hwnd = ctypes.windll.user32.GetParent(self.winfo_id()) or self.winfo_id()
                pref = ctypes.c_int(2)  # DWMWCP_ROUND
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref)
                )
            except Exception:
                pass

        self.lift()
        self.focus_force()
        self.grab_set()

    def _start_drag(self, event) -> None:
        self._drag_x = event.x
        self._drag_y = event.y

    def _on_drag(self, event) -> None:
        nx = self.winfo_x() + (event.x - self._drag_x)
        ny = self.winfo_y() + (event.y - self._drag_y)
        self.geometry(f"+{nx}+{ny}")

    def _finish(self, choice: str) -> None:
        self.choice = choice
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()


class WallMotionWindow(ctk.CTk):
    """Modern Obsidian Dark Windows 11 Studio dashboard for WallMotion."""

    def __init__(
        self,
        start_services: bool = True,
        instance_guard: Optional[SingleInstanceGuard] = None,
    ) -> None:
        super().__init__()

        self._instance_guard = instance_guard
        self.library = LibraryManager()
        self.settings = self.library.settings
        self.desktop_manager = WorkerWDesktopManager()
        self.renderer = WallpaperRendererWindow(self, self.desktop_manager)

        ctk.set_appearance_mode(self.settings.theme_mode)
        ctk.set_default_color_theme("blue")

        self.title(f"{APP_NAME} — Hình Nền Động Windows")
        self.geometry("1160x740")
        self.minsize(960, 620)
        self.configure(fg_color=COLORS["bg_root"])

        # Preload crisp supersampled vector icons
        self._icons = {
            "logo": make_logo_badge(34),
            "empty": make_empty_illustration(62),
            "grid": make_grid_icon(17),
            "sliders": make_sliders_icon(17),
            "monitor": make_monitor_icon(17),
            "plus": make_plus_icon(15),
            "folder": make_folder_icon(15),
            "refresh": make_refresh_icon(15),
            "play": make_play_icon(13),
            "pause": make_pause_icon(13),
            "stop": make_stop_icon(12),
            "eye": make_eye_icon(14),
            "trash": make_trash_icon(14),
        }

        self._thumb_refs: List[ctk.CTkImage] = []
        self._banner_thumb_ref: Optional[ctk.CTkImage] = None
        self._active_tab = "library"
        self._nav_buttons: Dict[str, ctk.CTkButton] = {}
        self._kpi_labels: Dict[str, ctk.CTkLabel] = {}
        self._manual_paused = False
        self._auto_paused = False
        self._is_quitting = False

        self._perf_monitor = PerformanceMonitor(
            on_snapshot=lambda snap: self.after(0, lambda s=snap: self._handle_telemetry(s))
        )
        self._sync_monitor_policy()

        self._tray = SystemTrayService(
            on_show=lambda: self.after(0, self._restore_from_tray),
            on_toggle_pause=lambda: self.after(0, self.toggle_manual_pause),
            on_next_wallpaper=lambda: self.after(0, self.apply_next_wallpaper),
            on_quit=lambda: self.after(0, self.quit_application),
        )

        self._build_layout()
        self.protocol("WM_DELETE_WINDOW", self._on_window_close)

        if start_services:
            self.desktop_manager.initialize_workerw()
            self._perf_monitor.start()
            try:
                self._tray.start()
            except Exception:
                pass
            self._sync_library_async()
            if self._instance_guard is not None:
                self.after(600, self._poll_wake_signal)

    # ------------------------------------------------------------------
    # Layout Construction
    # ------------------------------------------------------------------
    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()

        # Right Main Stage
        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.grid(row=0, column=1, sticky="nsew", padx=24, pady=20)
        self.main_area.grid_rowconfigure(1, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        # Page Header
        header = ctk.CTkFrame(self.main_area, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        header.grid_columnconfigure(0, weight=1)

        self.lbl_page_title = ctk.CTkLabel(
            header,
            text="Thư viện Hình Nền Động",
            font=FONTS["h1"],
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_page_title.grid(row=0, column=0, sticky="w")

        self.lbl_page_sub = ctk.CTkLabel(
            header,
            text="Phát siêu mượt trên tiến trình Win32 riêng biệt — hỗ trợ MP4, WebM và GIF",
            font=FONTS["small"],
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self.lbl_page_sub.grid(row=1, column=0, sticky="w", pady=(3, 0))

        # Header Right Quick Utility Buttons
        hdr_actions = ctk.CTkFrame(header, fg_color="transparent")
        hdr_actions.grid(row=0, column=1, rowspan=2, sticky="e")

        self.btn_hdr_scan = ctk.CTkButton(
            hdr_actions,
            text="Quét thư mục",
            image=self._icons["refresh"],
            compound="left",
            font=FONTS["small_bold"],
            height=36,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["border"],
            command=self._sync_library_async,
        )
        self.btn_hdr_scan.pack(side="left", padx=(0, 8))

        self.btn_hdr_folder = ctk.CTkButton(
            hdr_actions,
            text="Thư mục wallpapers/",
            image=self._icons["folder"],
            compound="left",
            font=FONTS["small_bold"],
            height=36,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["border"],
            command=self.open_wallpapers_folder,
        )
        self.btn_hdr_folder.pack(side="left")

        # Pages Container
        self.pages: Dict[str, ctk.CTkFrame] = {
            "library": self._build_library_page(self.main_area),
            "settings": self._build_settings_page(self.main_area),
            "diagnostics": self._build_diagnostics_page(self.main_area),
        }
        self.switch_tab("library")

    def _build_sidebar(self) -> None:
        self.sidebar = ctk.CTkFrame(
            self,
            width=264,
            corner_radius=0,
            fg_color=COLORS["bg_sidebar"],
            border_width=1,
            border_color=COLORS["border"],
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(4, weight=1)

        # Brand Logo Row
        brand_row = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_row.grid(row=0, column=0, padx=18, pady=(22, 18), sticky="ew")

        ctk.CTkLabel(brand_row, image=self._icons["logo"], text="").pack(side="left")
        ctk.CTkLabel(
            brand_row,
            text=APP_NAME,
            font=FONTS["brand"],
            text_color=COLORS["text_primary"],
        ).pack(side="left", padx=(10, 6))

        ctk.CTkLabel(
            brand_row,
            text=f"v{APP_VERSION}",
            font=FONTS["mono_small"],
            text_color=COLORS["accent_text"],
            fg_color=COLORS["accent_soft"],
            corner_radius=6,
            padx=7,
            pady=2,
        ).pack(side="left")

        # Primary Import CTA Button
        self.btn_import = ctk.CTkButton(
            self.sidebar,
            text="Thêm Video / GIF",
            image=self._icons["plus"],
            compound="left",
            font=FONTS["body_bold"],
            height=42,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color="#FFFFFF",
            command=self.import_media_dialog,
        )
        self.btn_import.grid(row=1, column=0, padx=16, pady=(0, 16), sticky="ew")

        # Section Label
        ctk.CTkLabel(
            self.sidebar,
            text="ĐIỀU HƯỚNG",
            font=FONTS["caption"],
            text_color=COLORS["text_muted"],
            anchor="w",
        ).grid(row=2, column=0, padx=20, pady=(2, 4), sticky="ew")

        # Navigation Menu
        nav_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        nav_box.grid(row=3, column=0, padx=14, pady=2, sticky="ew")

        nav_defs = [
            ("library", "Thư viện hình nền", self._icons["grid"]),
            ("settings", "Hiệu năng & Cài đặt", self._icons["sliders"]),
            ("diagnostics", "Kiến trúc WorkerW", self._icons["monitor"]),
        ]
        for key, label, icon in nav_defs:
            btn = ctk.CTkButton(
                nav_box,
                text=f"  {label}",
                image=icon,
                compound="left",
                font=FONTS["body"],
                anchor="w",
                height=40,
                corner_radius=RADIUS["button"],
                fg_color="transparent",
                hover_color=COLORS["bg_card_hover"],
                text_color=COLORS["text_secondary"],
                command=lambda k=key: self.switch_tab(k),
            )
            btn.pack(fill="x", pady=3)
            self._nav_buttons[key] = btn

        # Bottom Live Telemetry Card
        tele_card = ctk.CTkFrame(
            self.sidebar,
            corner_radius=RADIUS["card"],
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
        )
        tele_card.grid(row=5, column=0, padx=14, pady=(12, 16), sticky="ew")

        ctk.CTkLabel(
            tele_card,
            text="TRẠNG THÁI HỆ THỐNG",
            font=FONTS["caption"],
            text_color=COLORS["text_muted"],
            anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 4))

        self.lbl_status_badge = ctk.CTkLabel(
            tele_card,
            text="● Sẵn sàng",
            font=FONTS["small_bold"],
            text_color=COLORS["accent_text"],
            anchor="w",
            wraplength=200,
        )
        self.lbl_status_badge.pack(fill="x", padx=14, pady=(0, 10))

        # 2-Column Live CPU / RAM Mini Chips
        chips = ctk.CTkFrame(tele_card, fg_color="transparent")
        chips.pack(fill="x", padx=12, pady=(0, 12))
        chips.grid_columnconfigure((0, 1), weight=1)

        cpu_box = ctk.CTkFrame(chips, corner_radius=RADIUS["pill"], fg_color=COLORS["bg_inset"])
        cpu_box.grid(row=0, column=0, padx=(0, 4), sticky="ew")
        ctk.CTkLabel(
            cpu_box, text="CPU tổng", font=FONTS["caption"], text_color=COLORS["text_muted"]
        ).pack(anchor="w", padx=10, pady=(6, 0))
        self.lbl_cpu_val = ctk.CTkLabel(
            cpu_box, text="0.0%", font=FONTS["kpi"], text_color=COLORS["success"]
        )
        self.lbl_cpu_val.pack(anchor="w", padx=10, pady=(0, 6))

        ram_box = ctk.CTkFrame(chips, corner_radius=RADIUS["pill"], fg_color=COLORS["bg_inset"])
        ram_box.grid(row=0, column=1, padx=(4, 0), sticky="ew")
        ctk.CTkLabel(
            ram_box, text="RAM", font=FONTS["caption"], text_color=COLORS["text_muted"]
        ).pack(anchor="w", padx=10, pady=(6, 0))
        self.lbl_ram_val = ctk.CTkLabel(
            ram_box, text="-- MB", font=FONTS["kpi"], text_color=COLORS["text_primary"]
        )
        self.lbl_ram_val.pack(anchor="w", padx=10, pady=(0, 6))

    # ------------------------------------------------------------------
    # Tab 1: Library Page (Now Playing Banner + 2-Col Modern Gallery)
    # ------------------------------------------------------------------
    def _build_library_page(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        page = ctk.CTkFrame(parent, fg_color="transparent")
        page.grid_rowconfigure(1, weight=1)
        page.grid_columnconfigure(0, weight=1)

        # Compact "Now Playing" Glass Bar
        self.now_playing_card = ctk.CTkFrame(
            page,
            corner_radius=RADIUS["card"],
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
        )
        self.now_playing_card.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self.now_playing_card.grid_columnconfigure(1, weight=1)

        self.banner_thumb_box = ctk.CTkFrame(
            self.now_playing_card,
            width=124,
            height=70,
            corner_radius=10,
            fg_color=COLORS["bg_inset"],
        )
        self.banner_thumb_box.grid(row=0, column=0, padx=14, pady=12)
        self.banner_thumb_box.grid_propagate(False)
        self.lbl_banner_thumb = ctk.CTkLabel(
            self.banner_thumb_box,
            text="IDLE",
            font=FONTS["mono_small"],
            text_color=COLORS["text_muted"],
        )
        self.lbl_banner_thumb.pack(fill="both", expand=True)

        info_col = ctk.CTkFrame(self.now_playing_card, fg_color="transparent")
        info_col.grid(row=0, column=1, sticky="ew", padx=(2, 12), pady=12)

        ctk.CTkLabel(
            info_col,
            text="HÌNH NỀN ĐANG CHẠY",
            font=FONTS["caption"],
            text_color=COLORS["text_muted"],
            anchor="w",
        ).pack(anchor="w")

        self.lbl_active_wp = ctk.CTkLabel(
            info_col,
            text="Chưa áp dụng hình nền nào",
            font=FONTS["h2"],
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_active_wp.pack(anchor="w", pady=(1, 2))

        self.lbl_active_meta = ctk.CTkLabel(
            info_col,
            text="Chọn một tệp MP4, WebM hoặc GIF bên dưới để chạy trên tiến trình Win32 độc lập",
            font=FONTS["caption"],
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self.lbl_active_meta.pack(anchor="w")

        # Playback Action Buttons
        ctrl_col = ctk.CTkFrame(self.now_playing_card, fg_color="transparent")
        ctrl_col.grid(row=0, column=2, padx=14, pady=12)

        self.btn_pause = ctk.CTkButton(
            ctrl_col,
            text="Tạm dừng",
            image=self._icons["pause"],
            compound="left",
            font=FONTS["small_bold"],
            height=36,
            width=114,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["border"],
            command=self.toggle_manual_pause,
        )
        self.btn_pause.pack(side="left", padx=(0, 8))

        self.btn_stop = ctk.CTkButton(
            ctrl_col,
            text="Dừng hẳn",
            image=self._icons["stop"],
            compound="left",
            font=FONTS["small_bold"],
            height=36,
            width=106,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["danger_soft"],
            hover_color=COLORS["danger"],
            text_color=COLORS["danger"],
            border_width=1,
            border_color=COLORS["border"],
            command=self.stop_wallpaper,
        )
        self.btn_stop.pack(side="left")

        # Scrollable 2-Column Wallpaper Gallery
        self.library_scroll = ctk.CTkScrollableFrame(
            page,
            corner_radius=RADIUS["card"],
            fg_color="transparent",
        )
        self.library_scroll.grid(row=1, column=0, sticky="nsew")
        self.library_scroll.grid_columnconfigure((0, 1), weight=1, uniform="gallery")
        return page

    # ------------------------------------------------------------------
    # Tab 2: Performance & Settings Page (2-Column Studio Cards)
    # ------------------------------------------------------------------
    def _build_settings_page(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        page = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        page.grid_columnconfigure((0, 1), weight=1, uniform="setcol")

        # Left Card: Performance & Auto-Pause
        perf_card = ctk.CTkFrame(
            page,
            corner_radius=RADIUS["card"],
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
        )
        perf_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 14))

        ctk.CTkLabel(
            perf_card,
            text="Hiệu năng & Tự động tạm dừng",
            font=FONTS["h2"],
            text_color=COLORS["text_primary"],
        ).pack(anchor="w", padx=20, pady=(18, 4))

        ctk.CTkLabel(
            perf_card,
            text="Bộ phát chạy trên tiến trình Win32 riêng với mức ưu tiên thấp, tự ngủ về 0% CPU khi tạm dừng.",
            font=FONTS["caption"],
            text_color=COLORS["text_secondary"],
            wraplength=360,
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 14))

        self.var_auto_game = ctk.BooleanVar(value=self.settings.auto_pause_fullscreen)
        ctk.CTkSwitch(
            perf_card,
            text="Tự tạm dừng khi chơi game / toàn màn hình",
            font=FONTS["body"],
            variable=self.var_auto_game,
            progress_color=COLORS["accent"],
            command=self._on_settings_changed,
        ).pack(anchor="w", padx=20, pady=8)

        self.var_auto_battery = ctk.BooleanVar(value=self.settings.auto_pause_battery)
        ctk.CTkSwitch(
            perf_card,
            text="Tự tạm dừng khi laptop chạy pin",
            font=FONTS["body"],
            variable=self.var_auto_battery,
            progress_color=COLORS["accent"],
            command=self._on_settings_changed,
        ).pack(anchor="w", padx=20, pady=8)

        self.var_tray = ctk.BooleanVar(value=self.settings.minimize_to_tray)
        ctk.CTkSwitch(
            perf_card,
            text="Thu nhỏ xuống System Tray không hỏi khi đóng cửa sổ",
            font=FONTS["body"],
            variable=self.var_tray,
            progress_color=COLORS["accent"],
            command=self._on_settings_changed,
        ).pack(anchor="w", padx=20, pady=(8, 16))

        # FPS Preset Selector
        ctk.CTkLabel(
            perf_card,
            text="Giới hạn FPS mục tiêu",
            font=FONTS["body_bold"],
            text_color=COLORS["text_primary"],
        ).pack(anchor="w", padx=20, pady=(4, 6))

        self.seg_fps = ctk.CTkSegmentedButton(
            perf_card,
            values=["15 FPS", "24 FPS", "30 FPS", "60 FPS"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            command=self._on_fps_preset,
        )
        nearest_fps = min((15, 24, 30, 60), key=lambda v: abs(v - self.settings.target_fps))
        self.seg_fps.set(f"{nearest_fps} FPS")
        self.seg_fps.pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkLabel(
            perf_card,
            text="Khuyên dùng 24–30 FPS để hình nền mượt mắt mà CPU luôn ở mức 1–2%.",
            font=FONTS["caption"],
            text_color=COLORS["text_muted"],
            wraplength=360,
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 18))

        # Right Card: Display, Scaling & Theme
        disp_card = ctk.CTkFrame(
            page,
            corner_radius=RADIUS["card"],
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
        )
        disp_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 14))

        ctk.CTkLabel(
            disp_card,
            text="Màn hình & Hiển thị",
            font=FONTS["h2"],
            text_color=COLORS["text_primary"],
        ).pack(anchor="w", padx=20, pady=(18, 14))

        self._monitors = enumerate_monitors()
        monitor_labels = [m.label for m in self._monitors]
        current_mon = (
            monitor_labels[self.settings.selected_monitor_index]
            if self.settings.selected_monitor_index < len(monitor_labels)
            else monitor_labels[0]
        )

        ctk.CTkLabel(
            disp_card, text="Màn hình hiển thị", font=FONTS["small_bold"], text_color=COLORS["text_secondary"]
        ).pack(anchor="w", padx=20, pady=(0, 5))

        self.opt_monitor = ctk.CTkOptionMenu(
            disp_card,
            values=monitor_labels,
            command=self._on_monitor_selected,
            corner_radius=RADIUS["pill"],
            fg_color=COLORS["btn_secondary"],
            button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_hover"],
        )
        self.opt_monitor.set(current_mon)
        self.opt_monitor.pack(fill="x", padx=20, pady=(0, 12))

        self.var_span = ctk.BooleanVar(value=self.settings.span_all_monitors)
        ctk.CTkSwitch(
            disp_card,
            text="Kéo dài hình nền qua toàn bộ màn hình (Span)",
            font=FONTS["body"],
            variable=self.var_span,
            progress_color=COLORS["accent"],
            command=self._on_settings_changed,
        ).pack(anchor="w", padx=20, pady=(0, 14))

        ctk.CTkLabel(
            disp_card, text="Tỉ lệ khung hình (Scale Mode)", font=FONTS["small_bold"], text_color=COLORS["text_secondary"]
        ).pack(anchor="w", padx=20, pady=(0, 6))

        self.seg_scale = ctk.CTkSegmentedButton(
            disp_card,
            values=["fill", "fit", "stretch"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            command=self._on_scale_changed,
        )
        self.seg_scale.set(self.settings.scale_mode)
        self.seg_scale.pack(fill="x", padx=20, pady=(0, 14))

        ctk.CTkLabel(
            disp_card, text="Chủ đề giao diện", font=FONTS["small_bold"], text_color=COLORS["text_secondary"]
        ).pack(anchor="w", padx=20, pady=(0, 6))

        self.seg_theme = ctk.CTkSegmentedButton(
            disp_card,
            values=["dark", "light"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            command=self._on_theme_changed,
        )
        self.seg_theme.set(self.settings.theme_mode)
        self.seg_theme.pack(fill="x", padx=20, pady=(0, 16))

        # Dedicated Drop-in Folder Path Strip
        folder_strip = ctk.CTkFrame(
            disp_card, corner_radius=RADIUS["pill"], fg_color=COLORS["bg_inset"]
        )
        folder_strip.pack(fill="x", padx=20, pady=(0, 18))
        ctk.CTkLabel(
            folder_strip,
            text=f"Thư mục hình nền: {self.library.wallpapers_dir}",
            font=FONTS["mono_small"],
            text_color=COLORS["accent_text"],
            anchor="w",
        ).pack(fill="x", padx=12, pady=10)

        return page

    # ------------------------------------------------------------------
    # Tab 3: WorkerW Architecture & Diagnostics Page
    # ------------------------------------------------------------------
    def _build_diagnostics_page(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        page = ctk.CTkFrame(parent, fg_color="transparent")
        page.grid_columnconfigure(0, weight=1)

        # 4 KPI Cards Row
        kpi_row = ctk.CTkFrame(page, fg_color="transparent")
        kpi_row.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        kpi_row.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="kpi")

        kpi_defs = [
            ("progman", "Progman HWND"),
            ("workerw", "WorkerW HWND"),
            ("mode", "Kiến trúc Desktop"),
            ("pid", "Player Process PID"),
        ]
        for idx, (key, title) in enumerate(kpi_defs):
            box = ctk.CTkFrame(
                kpi_row,
                corner_radius=RADIUS["card"],
                fg_color=COLORS["bg_card"],
                border_width=1,
                border_color=COLORS["border"],
            )
            box.grid(row=0, column=idx, padx=(0 if idx == 0 else 6, 0 if idx == 3 else 6), sticky="ew")
            ctk.CTkLabel(
                box, text=title, font=FONTS["caption"], text_color=COLORS["text_muted"]
            ).pack(anchor="w", padx=14, pady=(12, 2))
            val_lbl = ctk.CTkLabel(
                box, text="--", font=FONTS["kpi"], text_color=COLORS["accent_text"]
            )
            val_lbl.pack(anchor="w", padx=14, pady=(0, 12))
            self._kpi_labels[key] = val_lbl

        card = ctk.CTkFrame(
            page,
            corner_radius=RADIUS["card"],
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=1, column=0, sticky="ew")

        ctk.CTkLabel(
            card,
            text="Chi tiết lớp cửa sổ Win32 & Màn hình kết nối",
            font=FONTS["h2"],
            text_color=COLORS["text_primary"],
        ).pack(anchor="w", padx=20, pady=(16, 10))

        self.txt_diag = ctk.CTkTextbox(
            card,
            height=210,
            font=FONTS["mono"],
            corner_radius=RADIUS["pill"],
            fg_color=COLORS["bg_inset"],
            border_width=1,
            border_color=COLORS["border"],
        )
        self.txt_diag.pack(fill="x", padx=20, pady=(0, 14))

        action_row = ctk.CTkFrame(card, fg_color="transparent")
        action_row.pack(anchor="w", padx=20, pady=(0, 18))

        ctk.CTkButton(
            action_row,
            text="Quét lại Handle WorkerW",
            image=self._icons["refresh"],
            compound="left",
            font=FONTS["small_bold"],
            height=36,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self.refresh_diagnostics,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            action_row,
            text="Khôi phục Desktop tĩnh",
            image=self._icons["stop"],
            compound="left",
            font=FONTS["small_bold"],
            height=36,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["border"],
            command=self.stop_wallpaper,
        ).pack(side="left")

        return page

    # ------------------------------------------------------------------
    # Navigation & Library Rendering
    # ------------------------------------------------------------------
    def switch_tab(self, tab_key: str) -> None:
        self._active_tab = tab_key
        titles = {
            "library": (
                "Thư viện Hình Nền Động",
                "Chép tệp MP4/WebM/GIF vào thư mục wallpapers/ hoặc nhấn 'Thêm Video / GIF'",
            ),
            "settings": (
                "Hiệu năng & Cài đặt",
                "Tối ưu FPS, Auto-Pause khi chơi game/dùng pin, chọn màn hình và chủ đề giao diện",
            ),
            "diagnostics": (
                "Kiến trúc & Chẩn đoán WorkerW",
                "Theo dõi Win32 HWND và tiến trình kết xuất độc lập theo thời gian thực",
            ),
        }
        title, sub = titles.get(tab_key, titles["library"])
        self.lbl_page_title.configure(text=title)
        self.lbl_page_sub.configure(text=sub)

        for key, btn in self._nav_buttons.items():
            is_active = key == tab_key
            btn.configure(
                fg_color=COLORS["accent_soft"] if is_active else "transparent",
                text_color=COLORS["accent_text"] if is_active else COLORS["text_secondary"],
                font=FONTS["body_bold"] if is_active else FONTS["body"],
            )

        for key, frame in self.pages.items():
            if key == tab_key:
                frame.grid(row=1, column=0, sticky="nsew")
            else:
                frame.grid_forget()

        if tab_key == "diagnostics":
            self.refresh_diagnostics()

    def _sync_library_async(self) -> None:
        self.btn_hdr_scan.configure(state="disabled", text="Đang quét...")

        def _worker() -> None:
            self.library.sync_wallpapers_folder()

            def _done() -> None:
                self.btn_hdr_scan.configure(state="normal", text="Quét thư mục")
                self.render_library_cards()

            self.after(0, _done)

        threading.Thread(target=_worker, name="WallMotionFolderSync", daemon=True).start()

    def open_wallpapers_folder(self) -> None:
        folder = self.library.wallpapers_dir
        folder.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(str(folder))
        except Exception:
            messagebox.showinfo(APP_NAME, f"Thư mục hình nền:\n{folder}")

    def render_library_cards(self) -> None:
        for child in self.library_scroll.winfo_children():
            child.destroy()
        self._thumb_refs.clear()

        items = self.library.list_wallpapers()
        if not items:
            self._render_empty_state()
            return

        for idx, item in enumerate(items):
            self._create_wallpaper_card(item, row=idx // 2, col=idx % 2)

    def _render_empty_state(self) -> None:
        empty_card = ctk.CTkFrame(
            self.library_scroll,
            corner_radius=RADIUS["card"],
            fg_color=COLORS["bg_card"],
            border_width=1,
            border_color=COLORS["border"],
        )
        empty_card.grid(row=0, column=0, columnspan=2, padx=10, pady=24, sticky="ew")

        inner = ctk.CTkFrame(empty_card, fg_color="transparent")
        inner.pack(padx=32, pady=42)

        ctk.CTkLabel(inner, image=self._icons["empty"], text="").pack(pady=(0, 14))

        ctk.CTkLabel(
            inner,
            text="Thư viện hình nền đang trống",
            font=FONTS["h2"],
            text_color=COLORS["text_primary"],
        ).pack()

        ctk.CTkLabel(
            inner,
            text=(
                "Chép trực tiếp tệp video (.mp4, .webm) hoặc ảnh động (.gif) của bạn vào thư mục:\n"
                f"{self.library.wallpapers_dir}\n"
                "hoặc chọn tệp bất kỳ từ máy tính."
            ),
            font=FONTS["small"],
            text_color=COLORS["text_secondary"],
            justify="center",
        ).pack(pady=(8, 20))

        btn_row = ctk.CTkFrame(inner, fg_color="transparent")
        btn_row.pack()

        ctk.CTkButton(
            btn_row,
            text="Chọn tệp Video / GIF",
            image=self._icons["plus"],
            compound="left",
            font=FONTS["body_bold"],
            height=40,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self.import_media_dialog,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Mở thư mục wallpapers/",
            image=self._icons["folder"],
            compound="left",
            font=FONTS["body_bold"],
            height=40,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["border"],
            command=self.open_wallpapers_folder,
        ).pack(side="left")

    def _create_wallpaper_card(self, item: WallpaperItem, row: int, col: int) -> None:
        is_active = self.settings.active_wallpaper_id == item.id and self.renderer.is_running
        card = ctk.CTkFrame(
            self.library_scroll,
            corner_radius=RADIUS["card"],
            fg_color=COLORS["bg_card"],
            border_width=2 if is_active else 1,
            border_color=COLORS["border_active"] if is_active else COLORS["border"],
        )
        card.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")

        # 16:9 Rounded High-DPI Thumbnail
        thumb_holder = ctk.CTkFrame(
            card,
            height=196,
            corner_radius=12,
            fg_color=COLORS["bg_inset"],
        )
        thumb_holder.pack(fill="x", padx=12, pady=(12, 10))
        thumb_holder.pack_propagate(False)

        if item.thumbnail_path and Path(item.thumbnail_path).exists():
            try:
                pil_img = apply_rounded_corners(Image.open(item.thumbnail_path), radius=14)
                ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(348, 196))
                self._thumb_refs.append(ctk_img)
                ctk.CTkLabel(thumb_holder, image=ctk_img, text="").pack(fill="both", expand=True)
            except Exception:
                ctk.CTkLabel(thumb_holder, text=item.media_type, font=FONTS["h2"]).pack(expand=True)
        else:
            ctk.CTkLabel(
                thumb_holder,
                text=item.media_type,
                font=FONTS["h2"],
                text_color=COLORS["accent_text"],
            ).pack(expand=True)

        # Title & Format Badge Row
        info_row = ctk.CTkFrame(card, fg_color="transparent")
        info_row.pack(fill="x", padx=14)

        ctk.CTkLabel(
            info_row,
            text=item.title,
            font=FONTS["h3"],
            text_color=COLORS["text_primary"],
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            info_row,
            text=item.media_type,
            font=FONTS["mono_small"],
            text_color=COLORS["accent_text"],
            fg_color=COLORS["accent_soft"],
            corner_radius=6,
            padx=8,
            pady=2,
        ).pack(side="right")

        meta_str = f"{item.resolution}  •  {item.fps:.0f} FPS"
        if is_active:
            meta_str += "  •  Đang hoạt động"
        ctk.CTkLabel(
            card,
            text=meta_str,
            font=FONTS["caption"],
            text_color=COLORS["success"] if is_active else COLORS["text_secondary"],
            anchor="w",
        ).pack(fill="x", padx=14, pady=(2, 12))

        # Action Buttons Row
        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.pack(fill="x", padx=12, pady=(0, 14))
        actions.grid_columnconfigure(0, weight=3)
        actions.grid_columnconfigure(1, weight=1)
        actions.grid_columnconfigure(2, weight=0)

        ctk.CTkButton(
            actions,
            text="Đang dùng trên Desktop" if is_active else "Đặt làm hình nền",
            image=self._icons["play"],
            compound="left",
            font=FONTS["small_bold"],
            height=36,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["success"] if is_active else COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color="#FFFFFF",
            command=lambda i=item: self.apply_wallpaper(i, attach_to_desktop=True),
        ).grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            actions,
            text="Xem thử",
            image=self._icons["eye"],
            compound="left",
            font=FONTS["small_bold"],
            height=36,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["border"],
            command=lambda i=item: self.apply_wallpaper(i, attach_to_desktop=False),
        ).grid(row=0, column=1, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            actions,
            text="",
            image=self._icons["trash"],
            width=36,
            height=36,
            corner_radius=RADIUS["button"],
            fg_color=COLORS["danger_soft"],
            hover_color=COLORS["danger"],
            border_width=1,
            border_color=COLORS["border"],
            command=lambda wid=item.id: self.delete_wallpaper(wid),
        ).grid(row=0, column=2)

    def _update_now_playing_banner(self, item: Optional[WallpaperItem], preview_mode: bool = False) -> None:
        if item is None:
            self._banner_thumb_ref = None
            self.lbl_banner_thumb.configure(image=None, text="IDLE")
            self.lbl_active_wp.configure(text="Chưa áp dụng hình nền nào")
            self.lbl_active_meta.configure(
                text="Chọn tệp MP4, WebM hoặc GIF bên dưới để chạy mượt trên tiến trình Win32 riêng"
            )
            return

        if item.thumbnail_path and Path(item.thumbnail_path).exists():
            try:
                pil_img = apply_rounded_corners(Image.open(item.thumbnail_path), radius=10)
                self._banner_thumb_ref = ctk.CTkImage(
                    light_image=pil_img, dark_image=pil_img, size=(124, 70)
                )
                self.lbl_banner_thumb.configure(image=self._banner_thumb_ref, text="")
            except Exception:
                self.lbl_banner_thumb.configure(image=None, text=item.media_type)

        mode_label = "Cửa sổ xem thử" if preview_mode else "Desktop WorkerW"
        self.lbl_active_wp.configure(text=item.title)
        self.lbl_active_meta.configure(
            text=f"{item.media_type}  •  {item.resolution}  •  Giới hạn {self.settings.target_fps} FPS  •  {mode_label}"
        )

    # ------------------------------------------------------------------
    # Wallpaper Actions & Playback Control
    # ------------------------------------------------------------------
    def import_media_dialog(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Chọn tệp Video / GIF làm hình nền động",
            filetypes=[
                ("Tệp hình nền động", "*.mp4 *.webm *.gif *.mov *.avi *.mkv"),
                ("Video MP4 / WebM", "*.mp4 *.webm"),
                ("Ảnh động GIF", "*.gif"),
            ],
        )
        if not paths:
            return

        self.btn_import.configure(state="disabled", text="Đang nhập...")

        def _worker() -> None:
            errors: List[str] = []
            for p in paths:
                try:
                    self.library.add_wallpaper(p)
                except Exception as exc:
                    errors.append(f"{Path(p).name}: {exc}")

            def _done() -> None:
                self.btn_import.configure(state="normal", text="Thêm Video / GIF")
                self.render_library_cards()
                if errors:
                    messagebox.showwarning(
                        APP_NAME, "Một số tệp không thể thêm:\n" + "\n".join(errors)
                    )

            self.after(0, _done)

        threading.Thread(target=_worker, name="WallMotionImport", daemon=True).start()

    def apply_wallpaper(self, item: WallpaperItem, attach_to_desktop: bool = True) -> None:
        ok = self.renderer.start(
            file_path=item.file_path,
            monitor_index=self.settings.selected_monitor_index,
            span_all=self.settings.span_all_monitors,
            target_fps=self.settings.target_fps,
            scale_mode=self.settings.scale_mode,
            attach_to_desktop=attach_to_desktop,
        )
        if not ok:
            messagebox.showerror(
                APP_NAME,
                f"Không thể phát tệp hình nền:\n{item.file_path}",
            )
            return

        self.settings.active_wallpaper_id = item.id
        self.library.save_settings()
        self._manual_paused = False
        self._perf_monitor.manual_paused = False
        self._perf_monitor.has_active_wallpaper = True
        self._perf_monitor.set_player_pid(self.renderer.root_pid)

        self._update_now_playing_banner(item, preview_mode=not attach_to_desktop)
        self.btn_pause.configure(text="Tạm dừng", image=self._icons["pause"])
        self.render_library_cards()

    def apply_next_wallpaper(self) -> None:
        nxt = self.library.get_next_wallpaper(self.settings.active_wallpaper_id)
        if nxt is not None:
            self.apply_wallpaper(nxt, attach_to_desktop=True)

    def toggle_manual_pause(self) -> None:
        if not self.renderer.is_running:
            return
        self._manual_paused = not self._manual_paused
        self._perf_monitor.manual_paused = self._manual_paused
        if self._manual_paused:
            self.renderer.pause()
            self.btn_pause.configure(text="Tiếp tục", image=self._icons["play"])
        else:
            if not self._auto_paused:
                self.renderer.resume()
            self.btn_pause.configure(text="Tạm dừng", image=self._icons["pause"])

    def stop_wallpaper(self) -> None:
        self.renderer.stop(refresh_desktop=True)
        self.settings.active_wallpaper_id = None
        self.library.save_settings()
        self._manual_paused = False
        self._auto_paused = False
        self._perf_monitor.manual_paused = False
        self._perf_monitor.has_active_wallpaper = False
        self._perf_monitor.set_player_pid(None)
        self._update_now_playing_banner(None)
        self.btn_pause.configure(text="Tạm dừng", image=self._icons["pause"])
        self.render_library_cards()

    def delete_wallpaper(self, wallpaper_id: str) -> None:
        if self.settings.active_wallpaper_id == wallpaper_id:
            self.stop_wallpaper()
        self.library.remove_wallpaper(wallpaper_id)
        self.render_library_cards()

    # ------------------------------------------------------------------
    # Telemetry, Settings & Diagnostics Handlers
    # ------------------------------------------------------------------
    def _sync_monitor_policy(self) -> None:
        self._perf_monitor.auto_pause_fullscreen = self.settings.auto_pause_fullscreen
        self._perf_monitor.auto_pause_battery = self.settings.auto_pause_battery

    def _handle_telemetry(self, snap: TelemetrySnapshot) -> None:
        if self._is_quitting:
            return

        # Sync if external preview window was closed by user
        if self._perf_monitor.has_active_wallpaper and not self.renderer.is_running:
            self._perf_monitor.has_active_wallpaper = False
            self._perf_monitor.set_player_pid(None)
            self._update_now_playing_banner(None)
            self.render_library_cards()
            return

        if snap.state in ("PAUSED_GAME", "PAUSED_BATTERY"):
            self._auto_paused = True
            if self.renderer.is_running and not self.renderer.is_paused:
                self.renderer.pause()
        elif snap.state == "PLAYING":
            self._auto_paused = False
            if self.renderer.is_running and self.renderer.is_paused and not self._manual_paused:
                self.renderer.resume()

        color_map = {
            "PLAYING": COLORS["success"],
            "PAUSED_GAME": COLORS["warning"],
            "PAUSED_BATTERY": COLORS["warning"],
            "PAUSED_MANUAL": COLORS["text_secondary"],
            "IDLE": COLORS["accent_text"],
        }
        self.lbl_status_badge.configure(
            text=f"● {snap.reason}",
            text_color=color_map.get(snap.state, COLORS["accent_text"]),
        )
        self.lbl_cpu_val.configure(
            text=f"{snap.cpu_percent:.1f}%",
            text_color=COLORS["success"] if snap.cpu_percent < 5.0 else COLORS["warning"],
        )
        self.lbl_ram_val.configure(text=f"{snap.ram_mb:.0f} MB")

    def _on_settings_changed(self) -> None:
        self.settings.auto_pause_fullscreen = self.var_auto_game.get()
        self.settings.auto_pause_battery = self.var_auto_battery.get()
        self.settings.minimize_to_tray = self.var_tray.get()
        self.settings.span_all_monitors = self.var_span.get()
        self._sync_monitor_policy()
        self.library.save_settings()

    def _on_fps_preset(self, label: str) -> None:
        try:
            fps = int(label.split()[0])
        except ValueError:
            fps = 30
        self.settings.target_fps = max(15, min(60, fps))
        self.renderer.update_playback_settings(target_fps=self.settings.target_fps)
        self.library.save_settings()
        active = self.library.get_by_id(self.settings.active_wallpaper_id)
        if active and self.renderer.is_running:
            self._update_now_playing_banner(active)

    def _on_monitor_selected(self, selected_label: str) -> None:
        for m in self._monitors:
            if m.label == selected_label:
                self.settings.selected_monitor_index = m.index
                break
        self.library.save_settings()

    def _on_scale_changed(self, value: str) -> None:
        self.settings.scale_mode = value
        self.renderer.update_playback_settings(scale_mode=value)
        self.library.save_settings()

    def _on_theme_changed(self, value: str) -> None:
        self.settings.theme_mode = value
        ctk.set_appearance_mode(value)
        self.library.save_settings()

    def refresh_diagnostics(self) -> None:
        self.desktop_manager.initialize_workerw()
        diag = self.desktop_manager.get_diagnostics()
        monitors = enumerate_monitors()
        pid = self.renderer.player_pid

        self._kpi_labels["progman"].configure(text=str(diag["progman_hwnd"] or "N/A"))
        self._kpi_labels["workerw"].configure(text=str(diag["workerw_hwnd"] or "Auto"))
        self._kpi_labels["mode"].configure(
            text="Win11 24H2" if diag["is_raised_desktop"] else "Classic WorkerW"
        )
        self._kpi_labels["pid"].configure(text=str(pid) if pid else "Idle")

        lines = [
            f"Ứng dụng           : {APP_NAME} v{APP_VERSION} (Core-Separation Process)",
            f"Thư mục hình nền   : {self.library.wallpapers_dir}",
            f"Progman HWND       : {diag['progman_hwnd']}",
            f"SHELLDLL_DefView   : {diag['defview_hwnd']}",
            f"WorkerW HWND       : {diag['workerw_hwnd']}",
            f"Win11 24H2 Raised  : {'Có' if diag['is_raised_desktop'] else 'Không (Classic WorkerW)'}",
            f"Tiến trình Player  : {'PID ' + str(pid) if pid else 'Chưa chạy'}",
            "",
            "Danh sách màn hình kết nối:",
        ]
        for m in monitors:
            lines.append(
                f"  • [{m.index}] {m.device_name} | {m.width}x{m.height} @ ({m.x}, {m.y})"
                + (" [Màn hình chính]" if m.is_primary else "")
            )

        self.txt_diag.configure(state="normal")
        self.txt_diag.delete("1.0", "end")
        self.txt_diag.insert("1.0", "\n".join(lines))
        self.txt_diag.configure(state="disabled")

    # ------------------------------------------------------------------
    # Lifecycle, Exit Confirmation & System Tray
    # ------------------------------------------------------------------
    def _poll_wake_signal(self) -> None:
        if self._is_quitting:
            return
        if self._instance_guard is not None and self._instance_guard.consume_wake_signal():
            self._restore_from_tray()
        self.after(600, self._poll_wake_signal)

    def _on_window_close(self) -> None:
        if self.settings.minimize_to_tray and self._tray is not None:
            self.withdraw()
            trim_process_memory()
            return

        dialog = ExitConfirmDialog(self, is_wallpaper_running=self.renderer.is_running)
        self.wait_window(dialog)

        if dialog.choice == "quit":
            self.quit_application()
        elif dialog.choice == "tray":
            self.withdraw()
            trim_process_memory()

    def _restore_from_tray(self) -> None:
        self.deiconify()
        self.state("normal")
        self.lift()
        self.focus_force()

    def quit_application(self) -> None:
        if self._is_quitting:
            return
        self._is_quitting = True
        try:
            self._perf_monitor.stop()
        except Exception:
            pass
        try:
            self.renderer.stop(refresh_desktop=True)
        except Exception:
            pass
        try:
            self._tray.stop()
        except Exception:
            pass
        if self._instance_guard is not None:
            self._instance_guard.release()
        try:
            self.quit()
            self.destroy()
        except Exception:
            pass
