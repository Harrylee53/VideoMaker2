"""Upload queue models."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class UploadQueueItem(BaseModel):
    """Represents an item in the upload queue."""

    video_id: str = Field(..., description="Associated video/job ID")
    platform: str = Field(..., description="Target platform")
    status: str = Field(..., description="pending, uploading, completed, failed")
    progress: float = Field(default=0.0, ge=0.0, le=100.0, description="Progress percentage")
    status_message: Optional[str] = Field(None, description="Optional status/progress message")
    scheduled_time: Optional[datetime] = Field(None, description="Scheduled upload time")
    retry_count: int = Field(default=0, description="Number of retry attempts")
    last_error: Optional[str] = Field(None, description="Last error message")


class UploadStartRequest(BaseModel):
    """Request to start uploads."""

    video_ids: list[str] = Field(default_factory=list, description="Video/job IDs to start")
    platforms: Optional[list[str]] = Field(None, description="Optional platform list")


class UploadQueueRequest(BaseModel):
    """Request to queue a video for upload with custom metadata."""

    video_id: str = Field(..., min_length=1, max_length=200, description="ID of the video to upload")
    platforms: list[str] = Field(..., description="Target platforms")
    title: Optional[str] = Field(None, description="Custom title")
    description: Optional[str] = Field(None, description="Custom description/caption")
    tags: Optional[list[str]] = Field(None, description="Custom hashtags")
    scheduled_time: Optional[datetime] = Field(None, description="Optional scheduled time")

    @field_validator("platforms")
    @classmethod
    def validate_platforms(cls, value: list[str]) -> list[str]:
        platforms = [p for p in (value or []) if str(p).strip()]
        if not platforms:
            raise ValueError("platforms must be a non-empty list")
        return platforms

    @field_validator("scheduled_time")
    @classmethod
    def validate_scheduled_time(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if value <= datetime.utcnow():
            raise ValueError("scheduled_time must be in the future")
        return value

    @field_validator("video_id")
    @classmethod
    def validate_video_id(cls, value: str) -> str:
        vid = (value or "").strip()
        if not vid:
            raise ValueError("video_id must be non-empty")
        if any(part in vid for part in ("..", "\\", "/")):
            raise ValueError("video_id contains invalid path characters")
        return vid


class UploadActionResponse(BaseModel):
    """Response for upload actions."""
    success: bool
    message: str
