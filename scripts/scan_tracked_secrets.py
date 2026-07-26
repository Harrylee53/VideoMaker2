"""Fail safely when likely live secrets appear in Git-tracked text files.

Only file names, line numbers, and key names are reported; values are never
printed. This complements (but does not replace) a history scan such as gitleaks.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SENSITIVE_ASSIGNMENT = re.compile(
    r"(?i)[\"']?(?P<key>client_secret|client_id|password|refresh_token|access_token|"
    r"sessionid|api_key|secret_key)[\"']?\s*[:=]\s*[\"'](?P<value>[^\"']+)[\"']"
)
TOKEN_SIGNATURE = re.compile(r"(?:sk-[A-Za-z0-9_-]{20,}|gh[opusr]_[A-Za-z0-9]{20,})")
PLACEHOLDERS = {
    "changeme",
    "example",
    "none",
    "null",
    "placeholder",
    "replace_me",
    "your_api_key",
    "your_client_id",
    "your_client_secret",
    "your_password",
    "your_token",
}
SKIPPED_PREFIXES = ("tests/", "docs/", "changelogs/", "examples/")


def is_placeholder(value: str) -> bool:
    """Return whether a literal is clearly non-secret sample data."""
    normalized = value.strip().lower()
    return (
        not normalized
        or len(normalized) < 8
        or normalized in PLACEHOLDERS
        or normalized.startswith(("your_", "example_", "test_", "${", "%"))
        or set(normalized) <= {"x", "*", "-", "_"}
    )


def tracked_files() -> list[Path]:
    """Return paths currently present in Git's index."""
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return [ROOT / item.decode("utf-8") for item in result.stdout.split(b"\0") if item]


def main() -> int:
    """Scan tracked text without ever echoing candidate values."""
    findings: list[tuple[str, int, str]] = []
    for path in tracked_files():
        relative = path.relative_to(ROOT).as_posix()
        if relative.startswith(SKIPPED_PREFIXES) or path.suffix.lower() == ".md" or not path.is_file():
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue

        for line_number, line in enumerate(lines, 1):
            for match in SENSITIVE_ASSIGNMENT.finditer(line):
                if not is_placeholder(match.group("value")):
                    findings.append((relative, line_number, match.group("key").lower()))
            if TOKEN_SIGNATURE.search(line):
                findings.append((relative, line_number, "token_signature"))

    for relative, line_number, key in sorted(set(findings)):
        print(f"{relative}:{line_number}: possible {key}")
    print(f"Tracked secret candidates: {len(set(findings))}")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
