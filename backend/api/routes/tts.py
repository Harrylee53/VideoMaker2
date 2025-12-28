from typing import List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from backend.api.models.tts import Voice, VoiceProgress
from backend.services.tts_service import TTSService

router = APIRouter(prefix="/tts", tags=["tts"])
service = TTSService()

@router.get("/voices", response_model=List[Voice])
async def list_voices(
    language: str = Query("", description="Filter by language"),
    quality: str = Query("", description="Filter by quality")
):
    return await service.list_voices(language, quality)

@router.get("/voices/installed", response_model=List[Voice])
async def list_installed_voices():
    return await service.get_installed_voices()

@router.get("/voices/{voice_id}", response_model=Voice)
async def get_voice_details(voice_id: str):
    voice = await service.get_voice_details(voice_id)
    if not voice:
        raise HTTPException(status_code=404, detail="Voice not found")
    return voice

@router.post("/voices/{voice_id}/download")
async def download_voice(voice_id: str, background_tasks: BackgroundTasks):
    voice = await service.get_voice_details(voice_id)
    if not voice:
        raise HTTPException(status_code=404, detail="Voice not found")
    
    background_tasks.add_task(service.download_voice, voice_id)
    return {"message": f"Download started for {voice_id}"}

@router.delete("/voices/{voice_id}")
async def delete_voice(voice_id: str):
    success = await service.delete_voice(voice_id)
    if not success:
        raise HTTPException(status_code=404, detail="Voice not found")
    return {"success": True}

@router.post("/voices/{voice_id}/preview")
async def preview_voice(voice_id: str, text: str):
    preview_url = await service.preview_voice(voice_id, text)
    if not preview_url:
        raise HTTPException(status_code=400, detail="Failed to generate preview")
    return {"preview_url": preview_url}

@router.get("/manifest/refresh")
async def refresh_manifest():
    success = await service.refresh_manifest()
    if not success:
        raise HTTPException(status_code=500, detail="Failed to refresh manifest")
    return {"success": True}

@router.get("/status")
async def get_tts_status():
    installed = await service.get_installed_voices()
    return {
        "installed_count": len(installed),
        "last_manifest_update": service.voice_manager.voices_manifest.get("last_updated")
    }
