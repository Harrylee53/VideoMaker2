from typing import Optional, List
from pydantic import BaseModel

class Voice(BaseModel):
    id: str
    display_name: str
    language: str
    quality: str
    installed: bool
    size_mb: Optional[float] = None
    file_path: Optional[str] = None
    dataset: Optional[str] = None
    license: Optional[str] = None

class VoiceProgress(BaseModel):
    voice_id: str
    status: str                 # "downloading", "completed", "failed"
    progress: float             # 0-100
    current_bytes: int
    total_bytes: int
    speed_mbps: Optional[float] = None
    eta_seconds: Optional[int] = None
