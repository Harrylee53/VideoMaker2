#!/usr/bin/env python
"""VideoMaker2 - Interface Launcher.

This launcher is the recommended entry point for both development and bundled
(PyInstaller) distributions.

Modes:
- GUI: original tkinter interface (GUInew_optimized.py)
- Web: FastAPI backend serving the bundled React frontend
"""

from __future__ import annotations

import argparse
import os
import runpy
from pathlib import Path
from typing import List, Optional


def _configure_runtime_environment() -> None:
    """Configure paths/env vars for packaged execution (ffmpeg, frontend build)."""

    try:
        from backend.utils.runtime import (
            is_frozen,
            resolve_bundled_ffmpeg,
            resource_path,
        )
    except Exception:
        return

    def _looks_like_frontend_build(path: Path) -> bool:
        if not (path / "index.html").exists():
            return False
        return (path / "static").exists() or (path / "js").exists() or (path / "css").exists()

    if is_frozen():
        frontend_dir = resource_path("frontend_build")
    else:
        frontend_dir = resource_path("frontend", "build")

    if _looks_like_frontend_build(frontend_dir):
        os.environ.setdefault("VIDEOMAKER2_FRONTEND_DIR", str(frontend_dir))
    elif not is_frozen():
        # In source checkouts the build output may not exist. Fall back to a
        # minimal placeholder page instead of serving a broken build.
        print(
            "Warning: React build not found (frontend/build). "
            "Run: cd frontend && npm install && npm run build\n"
            "Or for development: cd frontend && npm start\n"
        )

    ffmpeg_exe = resolve_bundled_ffmpeg()
    if ffmpeg_exe is not None:
        os.environ.setdefault("FFMPEG_BINARY", str(ffmpeg_exe))
        os.environ.setdefault("IMAGEIO_FFMPEG_EXE", str(ffmpeg_exe))

        ffmpeg_dir = str(ffmpeg_exe.parent)
        current_path = os.environ.get("PATH", "")
        if ffmpeg_dir not in current_path.split(os.pathsep):
            os.environ["PATH"] = ffmpeg_dir + os.pathsep + current_path


def _print_menu() -> None:
    print("VideoMaker2 - Choose Interface")
    print("=============================")
    print("1. Launch GUI (tkinter) - Original interface")
    print("2. Launch Web Interface (FastAPI + React)")
    print("3. Exit")
    print()


def _launch_gui() -> int:
    try:
        runpy.run_module("GUInew_optimized", run_name="__main__")
        return 0
    except ModuleNotFoundError:
        print("Error: GUI module GUInew_optimized.py not found in this build")
        return 1


def _launch_web(*, open_browser: bool) -> int:
    try:
        from backend.main import start_server

        start_server(open_browser=open_browser)
        return 0
    except ImportError as exc:
        print(f"Error starting backend (missing dependency?): {exc}")
        print("Install backend dependencies with:")
        print("  pip install -r backend/requirements.txt")
        return 1


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VideoMaker2 Launcher")
    parser.add_argument(
        "--mode",
        choices=("gui", "web"),
        help="Run a specific mode without showing the interactive menu.",
    )
    parser.add_argument(
        "--open-browser",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="When running web mode, automatically open the browser.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    _configure_runtime_environment()

    args = _build_arg_parser().parse_args(argv)

    if args.mode == "gui":
        return _launch_gui()

    if args.mode == "web":
        return _launch_web(open_browser=args.open_browser)

    while True:
        _print_menu()
        try:
            choice = input("Enter choice (1-3): ").strip()
        except (KeyboardInterrupt, EOFError):
            print()
            return 0

        if choice == "1":
            return _launch_gui()
        if choice == "2":
            return _launch_web(open_browser=True)
        if choice == "3":
            return 0

        print("Invalid choice. Please enter 1, 2, or 3.\n")


if __name__ == "__main__":
    raise SystemExit(main())
