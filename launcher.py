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
import logging
import os
import runpy
import sys
from pathlib import Path
from typing import List, Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)


def _enforce_release_policy() -> None:
    """Refuse packaged builds from the protected stale release line."""

    from backend.utils.build_info import get_build_info
    from backend.utils.release_guard import assert_release_allowed

    build = get_build_info()
    assert_release_allowed(build)
    logger.info("Running %s [%s]", build["display"], build["release_status"])


def _configure_runtime_environment() -> None:
    """Configure paths/env vars for packaged execution (ffmpeg, frontend build)."""

    try:
        from backend.utils.runtime import (
            is_frozen,
            resolve_bundled_ffmpeg,
            resource_path,
        )
        from backend.utils.user_data import configure_user_environment
    except Exception:
        logger.debug("Optional runtime utils not available, skipping runtime config")
        return

    legacy_root = Path.cwd().resolve()
    if not any((legacy_root / name).exists() for name in ("config.toml", "data", "secrets")):
        legacy_root = (
            Path(sys.executable).resolve().parent
            if is_frozen()
            else Path(__file__).resolve().parent
        )
    user_paths = configure_user_environment(legacy_root)
    logger.info("User settings: %s", user_paths.config_path)
    logger.info("User data: %s", user_paths.data_dir)

    # Persisted jobs remain visible after restart, but starting upload workers
    # must be an explicit user choice. Headless deployments may opt in by
    # setting VIDEOMAKER2_RESUME_UPLOADS=1 before launching.
    os.environ.setdefault("VIDEOMAKER2_RESUME_UPLOADS", "0")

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
        logger.warning(
            "React build not found (frontend/build). "
            "Run: cd frontend && npm install && npm run build, "
            "or for development: cd frontend && npm start"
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
    logger.info("VideoMaker2 - Choose Interface")
    logger.info("=============================")
    logger.info("1. Launch GUI (tkinter) - Original interface")
    logger.info("2. Launch Web Interface (FastAPI + React)")
    logger.info("3. Exit")
    logger.info("")


def _launch_gui() -> int:
    try:
        runpy.run_module("GUInew_optimized", run_name="__main__")
        return 0
    except ModuleNotFoundError:
        logger.error(
            "GUI module 'GUInew_optimized' not found. "
            "Ensure GUInew_optimized.py exists in the project root directory."
        )
        return 1


def _launch_web(*, open_browser: bool) -> int:
    try:
        from backend.main import start_server

        start_server(open_browser=open_browser)
        return 0
    except ImportError as exc:
        logger.error(
            f"Failed to import backend module: {exc}. "
            "Ensure backend dependencies are installed: pip install -r backend/requirements.txt"
        )
        return 1


def _launch_generation(arguments: List[str]) -> int:
    """Run the CLI pipeline inside a frozen executable."""

    original_argv = sys.argv[:]
    try:
        sys.argv = ["main.py", *arguments]
        runpy.run_module("main", run_name="__main__")
        return 0
    except SystemExit as exc:
        return int(exc.code or 0)
    finally:
        sys.argv = original_argv


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VideoMaker2 Launcher")
    parser.add_argument(
        "--mode",
        choices=("gui", "web", "generate"),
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
    try:
        _enforce_release_policy()
    except RuntimeError as exc:
        logger.error("Release blocked: %s", exc)
        logger.error("Use Start VideoMaker2.cmd to select the latest known-good release.")
        return 2

    parser = _build_arg_parser()
    args, remaining = parser.parse_known_args(argv)

    if args.mode != "generate" and remaining:
        parser.error(f"unrecognized arguments: {' '.join(remaining)}")

    if args.mode == "gui":
        return _launch_gui()

    if args.mode == "web":
        return _launch_web(open_browser=args.open_browser)

    if args.mode == "generate":
        return _launch_generation(remaining)

    while True:
        _print_menu()
        try:
            choice = input("Enter choice (1-3): ").strip()
        except (KeyboardInterrupt, EOFError):
            logger.info("")
            return 0

        if choice == "1":
            return _launch_gui()
        if choice == "2":
            return _launch_web(open_browser=True)
        if choice == "3":
            return 0

        logger.warning("Invalid choice. Please enter 1, 2, or 3.")


if __name__ == "__main__":
    raise SystemExit(main())
