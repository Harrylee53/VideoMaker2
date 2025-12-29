"""Runtime helpers for development vs bundled (PyInstaller) execution."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False)) and hasattr(sys, "_MEIPASS")


def app_root() -> Path:
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS")).resolve()

    return Path(__file__).resolve().parents[2]


def resource_path(*parts: str) -> Path:
    return app_root().joinpath(*parts)


def _looks_like_react_build(candidate: Path) -> bool:
    """Heuristic: return True if candidate looks like a CRA/Vite/etc build output.

    We want to avoid selecting a directory that only contains an index.html but
    not the referenced JS/CSS bundles.
    """

    if not (candidate / "index.html").exists():
        return False

    if (candidate / "asset-manifest.json").exists():
        return True

    if (candidate / "static").exists():
        return True

    if (candidate / "js").exists() or (candidate / "css").exists():
        return True

    return False


def resolve_frontend_dir() -> Optional[Path]:
    """Return the directory containing the built React frontend.

    Preferred:
    - A real build output (`frontend/build` or bundled `frontend_build`).

    Fallback:
    - `backend/static` which may contain a minimal placeholder page.

    The launcher/build tooling can override via VIDEOMAKER2_FRONTEND_DIR.
    """

    override = os.getenv("VIDEOMAKER2_FRONTEND_DIR")
    if override:
        candidate = Path(override).expanduser().resolve()
        if _looks_like_react_build(candidate):
            return candidate

    build_candidates = [
        resource_path("frontend_build"),
        resource_path("frontend", "build"),
    ]

    for candidate in build_candidates:
        if _looks_like_react_build(candidate):
            return candidate

    placeholder = resource_path("backend", "static")
    if (placeholder / "index.html").exists():
        return placeholder

    return None


def resolve_backend_static_dir() -> Optional[Path]:
    candidate = resource_path("backend", "static")
    if candidate.exists():
        return candidate
    return None


def resolve_bundled_ffmpeg() -> Optional[Path]:
    """Return bundled ffmpeg executable if present.

    Build tooling may place it in vendor/ffmpeg/<platform>/ffmpeg(.exe) or
    vendor/ffmpeg/ffmpeg(.exe).
    """

    names = ["ffmpeg.exe", "ffmpeg"]
    candidates = [
        resource_path("vendor", "ffmpeg"),
        resource_path("vendor", "ffmpeg", sys.platform),
    ]

    for base in candidates:
        for name in names:
            exe = base / name
            if exe.exists():
                return exe

    return None
