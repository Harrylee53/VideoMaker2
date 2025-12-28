from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel

class CompilationConfig(BaseModel):
    pause_seconds: float = 0.2
    max_clips: int = 0
    respect_chronological: bool = True
    intro_custom_path: Optional[str] = None
    target_fps: int = 30
    encoder_preset: str = "fast"
    video_codec: str = "libx264"
    width: int = 1080
    height: int = 1920

class CompilationJob(BaseModel):
    job_id: str
    status: str                 # "pending", "running", "completed", "failed"
    video_paths: List[str]
    progress: float = 0
    eta_seconds: Optional[int] = None
    output_path: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    error: Optional[str] = None

class CompilationProgress(BaseModel):
    job_id: str
    status: str
    progress: float
    current_clip: int
    total_clips: int
    message: str
    eta: Optional[str] = None
