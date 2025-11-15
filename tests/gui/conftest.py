"""Fixtures for GUI tests."""

import os
import subprocess
import pytest
import sys


def pytest_configure(config):
    """Configure pytest for GUI tests with optional virtual display."""
    # Check if DISPLAY is already set (e.g., in CI/CD)
    if os.environ.get("DISPLAY"):
        return
    
    # Try to start Xvfb for headless testing
    try:
        result = subprocess.run(["which", "Xvfb"], capture_output=True, check=False)
        if result.returncode == 0:
            # Xvfb is available, start it
            proc = subprocess.Popen(
                ["Xvfb", ":99", "-screen", "0", "1920x1080x24"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            os.environ["DISPLAY"] = ":99"
            # Store process for cleanup
            config._xvfb_proc = proc
    except Exception:
        # Xvfb not available or failed to start
        pass


def pytest_unconfigure(config):
    """Clean up after tests."""
    if hasattr(config, "_xvfb_proc"):
        try:
            config._xvfb_proc.terminate()
            config._xvfb_proc.wait(timeout=5)
        except Exception:
            pass
