"""Upload queue models."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class UploadQueueItem(BaseModel):
    """Represents an item in the upload queue."""
    video_id: str = Field(..., description="Associated video ID")
    platform: str = Field(..., description="Target platform")
    status: str = Field(..., description="pending, uploading, completed, failed")
    scheduled_time: Optional[datetime] = Field(None, description="Scheduled upload time")
    retry_count: int = Field(default=0, description="Number of retry attempts")
    last_error: Optional[str] = Field(None, description="Last error message")


class UploadStartRequest(BaseModel):
    """Request to start uploads."""
    video_id: Optional[str] = Field(None, description="Optional specific video ID")
    platforms: Optional[list[str]] = Field(None, description="Optional platform list")


class UploadActionResponse(BaseModel):
    """Response for upload actions."""
    success: bool
    message: str
