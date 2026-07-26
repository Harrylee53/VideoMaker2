from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class CompilationConfig(BaseModel):
    pause_seconds: float = Field(default=0.2, description="Pause duration between clips in seconds")
    max_clips: int = Field(default=0, description="Maximum number of clips to include (0 for unlimited)")
    respect_chronological: bool = Field(default=True, description="Whether to maintain chronological order of clips")
    intro_custom_path: Optional[str] = Field(default=None, description="Custom path to intro video file")
    target_fps: int = Field(default=30, description="Target frames per second for output video")
    encoder_preset: str = Field(default="fast", description="FFmpeg encoder preset (e.g., fast, medium, slow)")
    video_codec: str = Field(default="libx264", description="Video codec to use for encoding")
    width: int = Field(default=1080, description="Output video width in pixels")
    height: int = Field(default=1920, description="Output video height in pixels")


class CompilationJob(BaseModel):
    job_id: str = Field(..., description="Unique identifier for the compilation job")
    status: str = Field(..., description="Current status of the job (pending, running, completed, failed)")
    video_paths: List[str] = Field(..., description="List of video file paths to compile")
    progress: float = Field(default=0, description="Progress percentage (0-100)")
    eta_seconds: Optional[int] = Field(default=None, description="Estimated time remaining in seconds")
    output_path: Optional[str] = Field(default=None, description="Path to the output compiled video")
    created_at: datetime = Field(..., description="Timestamp when the job was created")
    completed_at: Optional[datetime] = Field(default=None, description="Timestamp when the job completed")
    error: Optional[str] = Field(default=None, description="Error message if job failed")
    generation_job_id: Optional[str] = Field(
        default=None, description="Upstream generation job for a full compilation"
    )
    stage: str = Field(default="compiling", description="Current workflow stage")
    message: Optional[str] = Field(default=None, description="Human-readable progress message")


class GeneratedCompilationRequest(BaseModel):
    """Options for generating fresh clips and compiling them in one job."""

    video_count: int = Field(default=10, ge=2, le=50)
    max_parallel: int = Field(default=1, ge=1, le=10)


class CompilationProgress(BaseModel):
    job_id: str = Field(..., description="Unique identifier for the compilation job")
    status: str = Field(..., description="Current status of the compilation")
    progress: float = Field(..., description="Progress percentage (0-100)")
    current_clip: int = Field(..., description="Index of the current clip being processed")
    total_clips: int = Field(..., description="Total number of clips to process")
    message: str = Field(..., description="Status message describing current operation")
    eta: Optional[str] = Field(default=None, description="Estimated time remaining as human-readable string")
