"""Video data models."""

from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class UploadStatus(str, Enum):
    """Upload status for videos."""
    NEVER_UPLOADED = "never_uploaded"
    UPLOADED = "uploaded"
    PARTIALLY_UPLOADED = "partially_uploaded"
    FAILED = "failed"


class UploadHistoryEntry(BaseModel):
    """Single upload attempt record."""
    platform: str = Field(..., description="Platform name (e.g., 'youtube', 'tiktok')")
    uploaded_at: datetime = Field(..., description="When the upload was attempted")
    status: str = Field(..., description="Upload status: 'success', 'failed', 'pending'")
    error_message: Optional[str] = Field(None, description="Error message if upload failed")


class VideoExplorerMetadata(BaseModel):
    """Extended metadata for explorer view."""
    id: str = Field(..., description="Unique video identifier")
    filename: str = Field(..., description="Video filename")
    file_size_bytes: int = Field(..., description="File size in bytes")
    file_size_formatted: str = Field(..., description="Human-readable file size")
    duration_seconds: Optional[float] = Field(None, description="Video duration in seconds")
    duration_formatted: Optional[str] = Field(None, description="Human-readable duration (MM:SS)")
    source_folder: str = Field(..., description="Source folder (subreddit name)")
    created_at: datetime = Field(..., description="File creation timestamp")
    modified_at: datetime = Field(..., description="File modification timestamp")
    upload_status: UploadStatus = Field(default=UploadStatus.NEVER_UPLOADED, description="Upload status")
    upload_history: List[UploadHistoryEntry] = Field(default_factory=list, description="Upload history")
    thumbnail_url: Optional[str] = Field(None, description="URL to video thumbnail")


class VideoFolder(BaseModel):
    """Folder with video statistics."""
    name: str = Field(..., description="Folder name (subreddit)")
    path: str = Field(..., description="Full folder path")
    video_count: int = Field(default=0, description="Number of videos in folder")
    total_size_bytes: int = Field(default=0, description="Total size in bytes")
    total_size_formatted: str = Field(default="0 B", description="Human-readable total size")
    last_modified: Optional[datetime] = Field(None, description="Most recent file modification")


class UploadMetadata(BaseModel):
    """Optional metadata for batch uploads."""
    title: Optional[str] = Field(None, description="Custom title for upload")
    description: Optional[str] = Field(None, description="Custom description")
    tags: Optional[List[str]] = Field(None, description="Tags/hashtags")
    scheduled_time: Optional[datetime] = Field(None, description="Scheduled upload time")


class BatchUploadItem(BaseModel):
    """Single item in a batch upload request."""
    video_id: str = Field(..., description="Video ID to upload")
    platforms: List[str] = Field(..., description="Target platforms for this video")
    metadata: Optional[UploadMetadata] = Field(None, description="Optional upload metadata")


class BatchUploadRequest(BaseModel):
    """Request to upload multiple videos."""
    videos: List[BatchUploadItem] = Field(..., description="Videos to upload")
    default_platforms: Optional[List[str]] = Field(None, description="Default platforms if not specified per video")
    default_metadata: Optional[UploadMetadata] = Field(None, description="Default metadata for all videos")


class BatchUploadResponse(BaseModel):
    """Response for batch upload request."""
    success: bool = Field(..., description="Whether the batch was queued successfully")
    queued_count: int = Field(..., description="Number of videos queued")
    job_ids: List[str] = Field(..., description="Job IDs for tracking uploads")
    message: str = Field(default="", description="Status message")


class VideoExplorerListResponse(BaseModel):
    """Response for video explorer list endpoint."""
    videos: List[VideoExplorerMetadata] = Field(default_factory=list, description="List of videos")
    pagination: dict = Field(default_factory=dict, description="Pagination info")
    folders: List[VideoFolder] = Field(default_factory=list, description="Available folders")
    total_count: int = Field(default=0, description="Total number of videos")
    filtered_count: int = Field(default=0, description="Number of videos after filtering")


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
