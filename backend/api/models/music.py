"""Music/Background Audio API models."""

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field

class BackgroundAudio(BaseModel):
    """Background audio track model."""
    key: str
    youtube_url: str = Field(...)
    filename: str
    credit: str = ""
    downloaded: bool = False
    file_size: Optional[int] = None
    duration: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Config:
        populate_by_name = True

class BackgroundAudioCreate(BaseModel):
    """Create new background audio track."""
    key: str
    youtube_url: str
    filename: Optional[str] = None
    credit: str = ""

class BackgroundAudioUpdate(BaseModel):
    """Update existing background audio track."""
    youtube_url: Optional[str] = None
    filename: Optional[str] = None
    credit: Optional[str] = None

class AudioDownloadedCheckRequest(BaseModel):
    """Request to check download status of audio files."""
    keys: list[str]

class AudioDownloadedCheckResponse(BaseModel):
    """Response with download status of audio files."""
    results: dict[str, bool]

class BackgroundOption(BaseModel):
    """Background option for dropdowns."""
    key: str
    label: str
    filename: str
    credit: str
    downloaded: bool
    duration: Optional[str] = None
