#!/usr/bin/env python
"""Reddit Video Maker Bot - Interface Launcher.

This launcher lets users choose between:
1) The original tkinter GUI (GUInew_optimized.py)
2) The FastAPI backend (web interface)

This file is purely additive and does not modify existing code.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def _print_menu() -> None:
    print("Reddit Video Maker Bot - Choose Interface")
    print("=========================================")
    print("1. Launch GUI (tkinter) - Original interface")
    print("2. Launch Web Interface (FastAPI backend)")
    print("3. Exit")
    print()


def _launch_gui() -> int:
    gui_path = Path(__file__).parent / "GUInew_optimized.py"
    if not gui_path.exists():
        print(f"Error: GUI file not found at {gui_path}")
        return 1

    return subprocess.call([sys.executable, str(gui_path)])


def _launch_web() -> int:
    try:
        from backend.main import start_server

        start_server()
        return 0
    except ImportError as exc:
        print(f"Error starting backend (missing dependency?): {exc}")
        print("Install backend dependencies with:")
        print("  pip install -r backend/requirements.txt")
        return 1


def main() -> None:
    while True:
        _print_menu()
        try:
            choice = input("Enter choice (1-2): ").strip()
        except (KeyboardInterrupt, EOFError):
            print()
            return

        if choice == "1":
            _launch_gui()
            return
        if choice == "2":
            _launch_web()
            return
        if choice == "3":
            return

        print("Invalid choice. Please enter 1, 2, or 3.\n")


if __name__ == "__main__":
    main()
