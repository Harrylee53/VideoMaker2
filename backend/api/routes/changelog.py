"""Changelog endpoints."""

from typing import List

from fastapi import APIRouter, HTTPException, Request

from backend.api.models.changelog import ChangelogFile, ChangelogListResponse

router = APIRouter(tags=["changelog"])


@router.get("/changelogs", response_model=ChangelogListResponse)
async def list_changelogs(request: Request):
    """List all changelog markdown files."""
    service = request.app.state.changelog_service
    raw = await service.list_changelogs()

    files: List[ChangelogFile] = []
    for item in raw:
        from datetime import datetime
        modified = datetime.utcfromtimestamp(item.get("modified_date", 0))
        files.append(
            ChangelogFile(
                filename=item.get("filename", ""),
                modified_date=modified.isoformat(),
            )
        )

    return ChangelogListResponse(files=files)


@router.get("/changelogs/{filename}", response_model=dict)
async def get_changelog(filename: str, request: Request):
    """Get the content of a specific changelog file."""
    service = request.app.state.changelog_service
    content = await service.get_changelog_content(filename)
    
    if not content:
        raise HTTPException(status_code=404, detail="Changelog file not found")
    
    return {
        "filename": filename,
        "content": content,
    }
