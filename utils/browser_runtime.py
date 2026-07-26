"""Locate and launch a Chromium browser for Reddit screenshot capture.

Playwright's downloaded Chromium is preferred, but Windows installations do
not need a separate browser download when Microsoft Edge or Google Chrome is
already available.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

from playwright.sync_api import Error as PlaywrightError


def _windows_browser_candidates() -> Iterable[Tuple[str, Path]]:
    """Yield supported system browser channels and their usual locations."""

    program_files = os.getenv("ProgramFiles", r"C:\Program Files")
    program_files_x86 = os.getenv("ProgramFiles(x86)", r"C:\Program Files (x86)")
    local_app_data = os.getenv("LOCALAPPDATA", "")
    candidates = (
        ("msedge", Path(program_files_x86) / "Microsoft/Edge/Application/msedge.exe"),
        ("msedge", Path(program_files) / "Microsoft/Edge/Application/msedge.exe"),
        ("chrome", Path(program_files) / "Google/Chrome/Application/chrome.exe"),
        ("chrome", Path(program_files_x86) / "Google/Chrome/Application/chrome.exe"),
        ("chrome", Path(local_app_data) / "Google/Chrome/Application/chrome.exe"),
    )
    yield from candidates


def browser_capture_status() -> Dict[str, Any]:
    """Return non-secret browser readiness without starting a browser process."""

    for channel, path in _windows_browser_candidates():
        if path.is_file():
            return {"ready": True, "provider": channel, "path": str(path)}

    browsers_path = os.getenv("PLAYWRIGHT_BROWSERS_PATH")
    cache_roots = [
        Path(browsers_path) if browsers_path else None,
        Path(os.getenv("LOCALAPPDATA", "")) / "ms-playwright",
        Path.home() / ".cache/ms-playwright",
    ]
    for cache_root in (path for path in cache_roots if path is not None):
        try:
            if cache_root.is_dir() and any(cache_root.glob("chromium-*")):
                return {"ready": True, "provider": "playwright", "path": str(cache_root)}
        except OSError:
            continue

    return {"ready": False, "provider": None, "path": None}


def launch_compatible_chromium(browser_type: Any, **launch_options: Any) -> Any:
    """Launch bundled Chromium, then fall back to installed Edge or Chrome."""

    failures = []
    try:
        return browser_type.launch(**launch_options)
    except PlaywrightError as exc:
        failures.append(exc)

    attempted_channels = set()
    for channel, path in _windows_browser_candidates():
        if channel in attempted_channels or not path.is_file():
            continue
        attempted_channels.add(channel)
        try:
            return browser_type.launch(channel=channel, **launch_options)
        except PlaywrightError as exc:
            failures.append(exc)

    detail = str(failures[-1]) if failures else "No compatible browser was found."
    raise RuntimeError(
        "Video capture needs Chromium, Microsoft Edge, or Google Chrome. "
        f"Install Edge/Chrome or run 'playwright install chromium'. Last error: {detail}"
    )
