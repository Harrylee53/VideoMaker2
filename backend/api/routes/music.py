from typing import List
from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from backend.api.models.music import (
    BackgroundAudio, 
    BackgroundAudioCreate, 
    BackgroundAudioUpdate,
    AudioDownloadedCheckRequest,
    AudioDownloadedCheckResponse
)
from backend.services.music_service import MusicService

router = APIRouter(prefix="/background-audio", tags=["background-audio"])

def get_service() -> MusicService:
    if not hasattr(get_service, "_instance"):
        get_service._instance = MusicService()
    return get_service._instance

@router.get("/list", response_model=List[BackgroundAudio])
async def list_background_audio(service: MusicService = Depends(get_service)):
    """List all available background audio tracks."""
    return await service.list_background_audios()

@router.get("/{audio_key}/details", response_model=BackgroundAudio)
async def get_audio_details(audio_key: str, service: MusicService = Depends(get_service)):
    """Get detailed information about a specific audio track."""
    audio = await service.get_audio_details(audio_key)
    if not audio:
        raise HTTPException(status_code=404, detail="Background audio not found")
    return audio

@router.post("/check-downloaded", response_model=AudioDownloadedCheckResponse)
async def check_downloaded(request: AudioDownloadedCheckRequest, service: MusicService = Depends(get_service)):
    """Check if specific audio files are downloaded locally."""
    results = await service.check_downloaded(request.keys)
    return AudioDownloadedCheckResponse(results=results)

@router.post("/{audio_key}/download")
async def download_audio(audio_key: str, background_tasks: BackgroundTasks, service: MusicService = Depends(get_service)):
    """Start downloading a background audio track."""
    audio = await service.get_audio_details(audio_key)
    if not audio:
        raise HTTPException(status_code=404, detail="Background audio not found")
    
    background_tasks.add_task(service.download_audio, audio_key)
    return {"message": f"Download started for {audio_key}"}

@router.post("", response_model=BackgroundAudio)
async def create_background_audio(audio: BackgroundAudioCreate, service: MusicService = Depends(get_service)):
    """Create a new background audio entry."""
    return await service.create_audio(audio)

@router.put("/{audio_key}", response_model=BackgroundAudio)
async def update_background_audio(audio_key: str, audio: BackgroundAudioUpdate, service: MusicService = Depends(get_service)):
    """Update an existing background audio entry."""
    updated = await service.update_audio(audio_key, audio)
    if not updated:
        raise HTTPException(status_code=404, detail="Background audio not found")
    return updated

@router.delete("/{audio_key}")
async def delete_background_audio(audio_key: str, service: MusicService = Depends(get_service)):
    """Delete a background audio entry."""
    success = await service.delete_audio(audio_key)
    if not success:
        raise HTTPException(status_code=404, detail="Background audio not found")
    return {"success": True}
