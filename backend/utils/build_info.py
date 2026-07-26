"""Read the version and release identity for source and PyInstaller runs."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any, Dict

from backend.utils.release_guard import evaluate_release
from backend.utils.runtime import is_frozen, resource_path


def _app_version() -> str:
    version_file = resource_path("VERSION")
    try:
        return version_file.read_text(encoding="utf-8").strip() or "unknown"
    except OSError:
        return "unknown"


@lru_cache(maxsize=1)
def get_build_info() -> Dict[str, Any]:
    """Return build metadata plus known-good/candidate/blocked release state."""

    fallback = {
        "version": _app_version(),
        "build_id": "source",
        "built_at": None,
        "packaged": False,
        "display": f"v{_app_version()} (source)",
    }
    if not is_frozen():
        return {**fallback, **evaluate_release(fallback)}

    try:
        payload = json.loads(resource_path("build_info.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        result = {
            **fallback,
            "build_id": "unknown",
            "packaged": True,
            "display": f"v{fallback['version']} (build unknown)",
        }
        return {**result, **evaluate_release(result)}

    version = str(payload.get("version") or fallback["version"])
    build_id = str(payload.get("build_id") or "unknown")
    result = {
        "version": version,
        "build_id": build_id,
        "built_at": payload.get("built_at"),
        "packaged": True,
        "display": f"v{version} \u00b7 build {build_id}",
    }
    return {**result, **evaluate_release(result)}
