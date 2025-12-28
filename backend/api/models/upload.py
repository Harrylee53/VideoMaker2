"""Upload queue models."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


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
    video_id: str = Field(..., description="ID of the video to upload")
    platforms: list[str] = Field(..., description="Target platforms")
    title: Optional[str] = Field(None, description="Custom title")
    description: Optional[str] = Field(None, description="Custom description/caption")
    tags: Optional[list[str]] = Field(None, description="Custom hashtags")
    scheduled_time: Optional[datetime] = Field(None, description="Optional scheduled time")


class UploadActionResponse(BaseModel):
    """Response for upload actions."""
    success: bool
    message: str
