"""Entry point for WallMotion Desktop Application (Single-Instance + packaged player)."""

from __future__ import annotations

import atexit
import os
import sys


def main() -> None:
    # Support packaged PyInstaller executable invoking itself as isolated player worker
    if "--player-worker" in sys.argv:
        sys.argv.remove("--player-worker")
        from pathlib import Path
        from core.player_worker import _parse_args, run_player

        args = _parse_args()
        raise SystemExit(
            run_player(
                file_path=Path(args.file),
                monitor_index=args.monitor,
                span_all=args.span,
                target_fps=args.fps,
                scale_mode=args.scale,
                attach_to_desktop=not args.preview,
            )
        )

    from core.single_instance import SingleInstanceGuard
    from core.win32_workerw import enable_dpi_awareness
    from ui.main_window import WallMotionWindow

    guard = SingleInstanceGuard()
    if not guard.acquire():
        # Another WallMotion instance is already running -> bring it to front and exit cleanly
        guard.signal_existing_instance()
        raise SystemExit(0)

    atexit.register(guard.release)
    enable_dpi_awareness()
    app = WallMotionWindow(start_services=True, instance_guard=guard)
    try:
        app.mainloop()
    finally:
        app.quit_application()
        guard.release()
        # Ensure no lingering daemon thread keeps pythonw.exe alive after user confirms Quit
        os._exit(0)


if __name__ == "__main__":
    main()
