"""Changelog service - reads changelog files from changelogs directory."""

import logging
from pathlib import Path
from typing import Any, Dict, List

from backend.utils.runtime import app_root

project_root = app_root()
logger = logging.getLogger("backend.changelog_service")


class ChangelogService:
    """Service for changelog operations."""

    def __init__(self):
        self.changelogs_dir = project_root / "changelogs"

    async def list_changelogs(self) -> List[Dict[str, Any]]:
        """List all markdown files in the changelogs directory."""
        files: List[Dict[str, Any]] = []

        if not self.changelogs_dir.exists():
            return files

        try:
            for file_path in sorted(self.changelogs_dir.glob("*.md"), key=lambda x: x.stat().st_mtime, reverse=True):
                stat = file_path.stat()
                files.append({
                    "filename": file_path.name,
                    "modified_date": stat.st_mtime,
                })
        except Exception as exc:
            logger.error("Error listing changelogs: %s", exc)

        return files

    async def get_changelog_content(self, filename: str) -> str:
        """Get the content of a specific changelog file."""
        try:
            file_path = self.changelogs_dir / filename
            
            if not file_path.exists():
                return ""
            
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as exc:
            logger.error("Error reading changelog %s: %s", filename, exc)
            return ""
