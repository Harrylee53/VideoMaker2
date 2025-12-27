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
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional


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
    except Exception as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
