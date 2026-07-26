"""Release policy checks shared by launch, build verification, and the UI."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Tuple

from backend.utils.runtime import resource_path


def _version_tuple(value: object) -> Tuple[int, ...]:
    parts = str(value or "").strip().split(".")
    try:
        return tuple(int(part) for part in parts)
    except ValueError:
        return ()


def _timestamp(value: object) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def load_release_policy(path: Path | None = None) -> Dict[str, Any]:
    """Load the bundled policy. Missing policy is a release-safety failure."""

    target = path or resource_path("release_policy.json")
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {
            "schema_version": 0,
            "minimum_release_version": "unknown",
            "blocked_before": None,
            "known_good_releases": [],
            "policy_error": "Release policy is missing or invalid",
        }
    return payload if isinstance(payload, dict) else {}


def _known_good_releases(policy: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    releases = policy.get("known_good_releases", [])
    if not isinstance(releases, list):
        return ()
    return tuple(item for item in releases if isinstance(item, dict))


def evaluate_release(
    build_info: Dict[str, Any],
    policy: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Return non-secret release status and stale-build reasons."""

    policy = policy or load_release_policy()
    reasons = []
    minimum = _version_tuple(policy.get("minimum_release_version"))
    actual = _version_tuple(build_info.get("version"))
    if not actual or (minimum and actual < minimum):
        reasons.append(
            f"Version {build_info.get('version', 'unknown')} is below the supported release floor"
        )

    blocked_before = _timestamp(policy.get("blocked_before"))
    built_at = _timestamp(build_info.get("built_at"))
    if build_info.get("packaged") and (
        built_at is None or (blocked_before is not None and built_at < blocked_before)
    ):
        reasons.append("Build predates the protected canonical release line")

    if policy.get("policy_error"):
        reasons.append(str(policy["policy_error"]))

    known_good = any(
        str(item.get("version")) == str(build_info.get("version"))
        and str(item.get("build_id")) == str(build_info.get("build_id"))
        for item in _known_good_releases(policy)
    )
    return {
        "release_status": "blocked" if reasons else ("known-good" if known_good else "candidate"),
        "known_good": known_good,
        "stale": bool(reasons),
        "release_block_reason": "; ".join(reasons) if reasons else None,
        "minimum_release_version": policy.get("minimum_release_version"),
    }


def assert_release_allowed(
    build_info: Dict[str, Any],
    *,
    require_known_good: bool = False,
    policy: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Raise when a stale or unapproved build would cross a release boundary."""

    status = evaluate_release(build_info, policy)
    if status["stale"]:
        raise RuntimeError(str(status["release_block_reason"]))
    if require_known_good and not status["known_good"]:
        raise RuntimeError("Build is not listed as a known-good release")
    return status
