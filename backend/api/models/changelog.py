"""Changelog data models."""

from typing import List
from pydantic import BaseModel, Field


class ChangelogFile(BaseModel):
    """Represents a changelog file."""
    filename: str = Field(..., description="Changelog filename")
    modified_date: str = Field(..., description="Last modified date")


class ChangelogListResponse(BaseModel):
    """Response for changelog file list."""
    files: List[ChangelogFile] = Field(default_factory=list, description="List of changelog files")
