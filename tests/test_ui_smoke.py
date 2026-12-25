"""UI smoke test verifying redesigned CustomTkinter Studio UI, icons, empty state, and tabs."""

from __future__ import annotations

import tkinter as tk

import pytest

from ui.main_window import ExitConfirmDialog, WallMotionWindow


def test_main_window_instantiates_empty_state_and_switches_tabs() -> None:
    try:
        app = WallMotionWindow(start_services=False)
    except tk.TclError as exc:
        pytest.skip(f"Headless Tk display unavailable: {exc}")

    try:
        app.withdraw()
        app.update_idletasks()
        app.render_library_cards()
        for tab in ("library", "settings", "diagnostics", "library"):
            app.switch_tab(tab)
            assert app._active_tab == tab
        assert "WallMotion" in app.title()
        assert len(app._icons) >= 12
        # Verify ExitConfirmDialog constructs & closes cleanly
        dlg = ExitConfirmDialog(app)
        dlg.update_idletasks()
        dlg._finish("cancel")
        assert dlg.choice == "cancel"
    finally:
        app.destroy()
