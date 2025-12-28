from typing import List
from fastapi import APIRouter
from backend.api.models.music import MusicTrack, AudioConfig
from backend.services.music_service import MusicService

router = APIRouter(prefix="/music", tags=["music"])
service = MusicService()

@router.get("/available", response_model=List[MusicTrack])
async def list_available_music():
    return await service.list_available_music()

@router.get("/config", response_model=AudioConfig)
async def get_audio_config():
    return await service.get_audio_config()

@router.post("/config")
async def update_audio_config(config: AudioConfig):
    return await service.update_audio_config(config)

@router.get("/sources", response_model=List[str])
async def list_music_sources():
    return await service.list_music_sources()
