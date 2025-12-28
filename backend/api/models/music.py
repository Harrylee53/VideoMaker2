from typing import Optional, List
from pydantic import BaseModel

class MusicTrack(BaseModel):
    id: str
    name: str
    duration: Optional[float] = None
    source: str = "youtube"
    url: Optional[str] = None
    filename: Optional[str] = None
    citation: Optional[str] = None

class AudioConfig(BaseModel):
    background_audio: str = "lofi"
    background_audio_volume: float = 0.5
