"""Video data models."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class VideoMetadata(BaseModel):
    """Metadata for a video file."""
    id: str = Field(..., description="Unique video identifier")
    filename: str = Field(..., description="Video filename")
    platforms: List[str] = Field(default_factory=list, description="Target platforms")
    caption_mode: str = Field(default="", description="Caption generation mode")
    scheduled_time: Optional[datetime] = Field(None, description="Scheduled upload time")
    upload_status: str = Field(default="pending", description="Upload status")
    source_folder: str = Field(default="", description="Source folder path")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")


class GenerationVideoMetadata(BaseModel):
    """Metadata for a generated video in generation history."""
    id: str = Field(..., description="Unique video ID")
    percentage: int = Field(default=0, description="Completion percentage")
    status: str = Field(default="waiting", description="Video status")
    message: str = Field(default="", description="Progress message")
    filename: Optional[str] = Field(None, description="Generated filename")
    file_size_mb: Optional[float] = Field(None, description="File size in MB")
    duration_seconds: Optional[float] = Field(None, description="Video duration in seconds")
    path: Optional[str] = Field(None, description="Full file path")


class VideoCreateRequest(BaseModel):
    """Request to create/generate a new video."""
    subreddit: Optional[str] = Field(None, description="Subreddit to fetch posts from")
    post_id: Optional[str] = Field(None, description="Specific Reddit post ID")
    platforms: List[str] = Field(default_factory=list, description="Target platforms")
    filename: Optional[str] = Field(None, description="Uploaded filename")
    caption_mode: Optional[str] = Field(None, description="Caption mode")
    scheduled_time: Optional[datetime] = Field(None, description="Scheduled upload time")
    source_folder: Optional[str] = Field(None, description="Source folder")
    title: Optional[str] = Field(None, description="Custom title")
    description: Optional[str] = Field(None, description="Custom description")
    tags: Optional[List[str]] = Field(None, description="Custom hashtags")


class VideoUpdateRequest(BaseModel):
    """Request to update video metadata."""
    platforms: Optional[List[str]] = Field(None, description="Update target platforms")
    caption_mode: Optional[str] = Field(None, description="Update caption mode")
    scheduled_time: Optional[datetime] = Field(None, description="Update scheduled time")


class VideoGenerateRequest(BaseModel):
    """Request to trigger video generation."""
    force_rerender: bool = Field(default=False, description="Force re-render existing video")
    subreddit: Optional[str] = None
    post_id: Optional[str] = None
    times_to_run: int = 1


class VideoGenerationJob(BaseModel):
    job_id: str
    status: str
    progress: float
    current: int
    total: int
    message: str
    error: Optional[str] = None
