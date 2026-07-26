#!/usr/bin/env python
"""Build a standalone VideoMaker2 executable using PyInstaller.

This script is meant to be run on the target OS (Windows/macOS/Linux) because
PyInstaller is not a cross-compiler.

Typical usage:
  python build_executable.py --frontend

Notes:
- The PyInstaller configuration lives in `pyinstaller_config.spec`.
- The React frontend build output (CRA) is expected at `frontend/build/`.
- Optional: place ffmpeg in `vendor/ffmpeg/<platform>/ffmpeg(.exe)` to bundle it.
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def _run(cmd: List[str], *, cwd: Optional[Path] = None) -> None:
    subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=True)


def _build_frontend(frontend_dir: Path) -> None:
    if not (frontend_dir / "package.json").exists():
        raise RuntimeError(f"frontend directory not found: {frontend_dir}")

    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm not found. Install Node.js (includes npm) to build the frontend.")

    lockfile = frontend_dir / "package-lock.json"
    if lockfile.exists():
        _run([npm, "ci"], cwd=frontend_dir)
    else:
        _run([npm, "install"], cwd=frontend_dir)

    _run([npm, "run", "build"], cwd=frontend_dir)


def _verify_executable(root: Path, exe_name: str = "VideoMaker2") -> Path:
    exe_filename = f"{exe_name}.exe" if sys.platform == "win32" else exe_name
    dist_dir = root / "dist"
    exe_path = dist_dir / exe_name / exe_filename

    if not exe_path.exists():
        raise RuntimeError(f"Build verification failed: executable not found at {exe_path}")

    file_size = exe_path.stat().st_size
    if file_size == 0:
        raise RuntimeError(f"Build verification failed: executable has 0 bytes at {exe_path}")

    min_reasonable_size = 1024 * 1024
    if file_size < min_reasonable_size:
        logger.warning(
            f"Executable size ({file_size:,} bytes) is smaller than expected. "
            f"This may indicate an incomplete build."
        )

    build_info_path = exe_path.parent / "_internal" / "build_info.json"
    if not build_info_path.is_file():
        raise RuntimeError(f"Build verification failed: metadata not found at {build_info_path}")
    build_info = json.loads(build_info_path.read_text(encoding="utf-8"))
    from backend.utils.release_guard import assert_release_allowed, load_release_policy

    assert_release_allowed(
        build_info,
        policy=load_release_policy(root / "release_policy.json"),
    )

    logger.info(f"Build verification successful: {exe_path}")
    logger.info(
        "Release guard passed: v%s build %s",
        build_info.get("version"),
        build_info.get("build_id"),
    )
    logger.info(f"Executable size: {file_size:,} bytes ({file_size / (1024 * 1024):.2f} MB)")
    return exe_path


def build(*, rebuild_frontend: bool, clean: bool) -> None:
    root = Path(__file__).resolve().parent

    if rebuild_frontend:
        _build_frontend(root / "frontend")

    try:
        import PyInstaller.__main__  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "PyInstaller is not installed. Install build dependencies with:\n"
            "  pip install -r requirements-build.txt\n"
        ) from exc

    spec_file = root / "pyinstaller_config.spec"
    if not spec_file.exists():
        raise RuntimeError(f"Missing spec file: {spec_file}")

    args = [str(spec_file), "--noconfirm"]
    if clean:
        args.append("--clean")

    import PyInstaller.__main__

    PyInstaller.__main__.run(args)

    _verify_executable(root)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build VideoMaker2 standalone executable")
    parser.add_argument(
        "--frontend",
        action="store_true",
        help="Build the React frontend before running PyInstaller.",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Clean PyInstaller cache before building.",
    )

    args = parser.parse_args(argv)

    try:
        build(rebuild_frontend=args.frontend, clean=args.clean)
        logger.info("Build completed successfully!")
    except Exception as exc:
        logger.error(f"Build failed: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
