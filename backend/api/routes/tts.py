from typing import List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Query, Request
from pydantic import BaseModel, Field

from backend.api.models.tts import Voice, VoiceProgress
from backend.services.tts_service import TTSService
from TTS.edge_tts import EdgeTTS, EDGE_VOICES, ENGLISH_VOICES

router = APIRouter(prefix="/tts", tags=["tts"])


def get_service(request: Request) -> TTSService:
    """Use the application-owned TTS service instance."""
    return request.app.state.tts_service


# Edge TTS Models
class EdgeVoiceResponse(BaseModel):
    id: str
    name: str
    language: str
    is_free: bool = True


class EdgeTTSPreviewRequest(BaseModel):
    text: str = Field(default="Hello, this is a test of the Edge TTS system.")
    voice_id: str = Field(default="en-US-JennyNeural")


@router.get("/voices", response_model=List[Voice])
async def list_voices(
    language: str = Query("", description="Filter by language"),
    quality: str = Query("", description="Filter by quality"),
    service: TTSService = Depends(get_service),
):
    return await service.list_voices(language, quality)


@router.get("/voices/installed", response_model=List[Voice])
async def list_installed_voices(service: TTSService = Depends(get_service)):
    return await service.get_installed_voices()


@router.get("/voices/{voice_id}", response_model=Voice)
async def get_voice_details(voice_id: str, service: TTSService = Depends(get_service)):
    voice = await service.get_voice_details(voice_id)
    if not voice:
        raise HTTPException(status_code=404, detail="Voice not found")
    return voice


@router.post("/voices/{voice_id}/download")
async def download_voice(
    voice_id: str,
    background_tasks: BackgroundTasks,
    service: TTSService = Depends(get_service),
):
    voice = await service.get_voice_details(voice_id)
    if not voice:
        raise HTTPException(status_code=404, detail="Voice not found")
    
    background_tasks.add_task(service.download_voice, voice_id)
    return {"message": f"Download started for {voice_id}"}


@router.delete("/voices/{voice_id}")
async def delete_voice(voice_id: str, service: TTSService = Depends(get_service)):
    success = await service.delete_voice(voice_id)
    if not success:
        raise HTTPException(status_code=404, detail="Voice not found")
    return {"success": True}


@router.post("/voices/{voice_id}/preview")
async def preview_voice(
    voice_id: str, text: str, service: TTSService = Depends(get_service)
):
    preview_url = await service.preview_voice(voice_id, text)
    if not preview_url:
        raise HTTPException(status_code=400, detail="Failed to generate preview")
    return {"preview_url": preview_url}


@router.get("/manifest/refresh")
async def refresh_manifest(service: TTSService = Depends(get_service)):
    success = await service.refresh_manifest()
    if not success:
        raise HTTPException(status_code=500, detail="Failed to refresh manifest")
    return {"success": True}


@router.get("/status")
async def get_tts_status(service: TTSService = Depends(get_service)):
    installed = await service.get_installed_voices()
    
    # Check Edge TTS availability
    edge_available = EdgeTTS.check_availability()
    
    return {
        "installed_count": len(installed),
        "last_manifest_update": service.voice_manager.voices_manifest.get("last_updated"),
        "edge_tts": {
            "available": edge_available,
            "voice_count": len(EDGE_VOICES) if edge_available else 0,
            "type": "free_online"
        }
    }


# Edge TTS Endpoints
@router.get("/edge/voices", response_model=List[EdgeVoiceResponse])
async def list_edge_voices(
    language: Optional[str] = Query(None, description="Filter by language code (e.g., 'en', 'es')")
):
    """List all available Edge TTS voices (100% FREE)."""
    if not EdgeTTS.check_availability():
        raise HTTPException(status_code=503, detail="Edge TTS library not installed. Run: pip install edge-tts")
    
    voices = EdgeTTS.get_available_voices(language)
    
    return [
        EdgeVoiceResponse(
            id=voice_id,
            name=name,
            language=voice_id.split("-")[0] if "-" in voice_id else "unknown",
            is_free=True
        )
        for voice_id, name in voices.items()
    ]


@router.post("/edge/preview")
async def preview_edge_voice(request: EdgeTTSPreviewRequest):
    """Generate a preview using Edge TTS."""
    if not EdgeTTS.check_availability():
        raise HTTPException(status_code=503, detail="Edge TTS library not installed")
    
    if request.voice_id not in EDGE_VOICES:
        raise HTTPException(status_code=400, detail=f"Unknown voice: {request.voice_id}")
    
    try:
        import tempfile
        import os
        from backend.utils.runtime import app_root
        
        # Create preview directory
        output_dir = app_root() / "backend" / "static" / "previews"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate unique filename
        import hashlib
        text_hash = hashlib.md5(request.text.encode()).hexdigest()[:8]
        output_file = output_dir / f"edge_preview_{request.voice_id}_{text_hash}.mp3"
        
        # Generate TTS
        tts = EdgeTTS()
        duration = tts.run(
            text=request.text,
            filepath=str(output_file),
            random_voice=False
        )
        
        return {
            "preview_url": f"/static/previews/{output_file.name}",
            "voice": EDGE_VOICES[request.voice_id],
            "voice_id": request.voice_id,
            "duration_seconds": duration,
            "type": "edge_tts",
            "cost": "free"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Edge TTS generation failed: {str(e)}")


@router.get("/edge/status")
async def get_edge_tts_status():
    """Get Edge TTS service status."""
    available = EdgeTTS.check_availability()
    
    return {
        "available": available,
        "voice_count": len(EDGE_VOICES) if available else 0,
        "english_voices": len(ENGLISH_VOICES) if available else 0,
        "total_languages": len(set(v.split("-")[0] for v in EDGE_VOICES.keys())) if available else 0,
        "cost": "100% FREE - no API key required",
        "installation": "pip install edge-tts" if not available else "installed"
    }
