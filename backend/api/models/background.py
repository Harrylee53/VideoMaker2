from datetime import datetime
from typing import Literal, Optional, Union
from pydantic import BaseModel, Field

class Background(BaseModel):
    key: str
    youtube_url: str = Field(..., alias="youtube_url")
    filename: str
    citation: str = ""
    position: Union[int, Literal["center"]] = 0
    downloaded: bool = False
    file_size: Optional[int] = None
    duration: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True

class BackgroundCreate(BaseModel):
    key: str
    youtube_url: str
    filename: Optional[str] = None
    citation: str = ""
    position: int = 0

class BackgroundUpdate(BaseModel):
    youtube_url: Optional[str] = None
    filename: Optional[str] = None
    citation: Optional[str] = None
    position: Optional[int] = None
