"""Enhanced Background Video Management API Routes."""

from typing import List
from fastapi import APIRouter, HTTPException, BackgroundTasks
from backend.api.models.background import Background, BackgroundCreate, BackgroundUpdate
from backend.services.background_service import BackgroundService
from backend.utils.audio_utils import get_video_duration, format_duration

router = APIRouter(prefix="/background-video", tags=["background-video"])
service = BackgroundService()

@router.get("/list", response_model=List[Background])
async def list_background_videos():
    """List all available background videos with duration information."""
    videos = await service.list_backgrounds()
    # Enhance with duration information
    for video in videos:
        if video.downloaded and video.filename:
            file_path = service.assets_dir / video.filename
            duration_seconds = get_video_duration(str(file_path))
            video.duration = format_duration(duration_seconds)
    return videos

@router.get("/{video_key}/details", response_model=Background)
async def get_video_details(video_key: str):
    """Get detailed information about a specific background video."""
    videos = await service.list_backgrounds()
    video = next((v for v in videos if v.key == video_key), None)
    if not video:
        raise HTTPException(status_code=404, detail="Background video not found")
    
    # Add duration if downloaded
    if video.downloaded and video.filename:
        file_path = service.assets_dir / video.filename
        duration_seconds = get_video_duration(str(file_path))
        video.duration = format_duration(duration_seconds)
    
    return video

@router.post("/{video_key}/check-downloaded")
async def check_video_downloaded(video_key: str):
    """Check if a specific video is downloaded locally."""
    videos = await service.list_backgrounds()
    video = next((v for v in videos if v.key == video_key), None)
    if not video:
        raise HTTPException(status_code=404, detail="Background video not found")
    
    return {
        "key": video_key,
        "downloaded": video.downloaded,
        "filename": video.filename,
        "file_size": video.file_size
    }

@router.post("/{video_key}/download")
async def download_background_video(video_key: str, background_tasks: BackgroundTasks):
    """Start downloading a background video."""
    # Check if exists
    videos = await service.list_backgrounds()
    if not any(video.key == video_key for video in videos):
        raise HTTPException(status_code=404, detail="Background video not found")
    
    background_tasks.add_task(service.download_background, video_key)
    return {"message": f"Download started for {video_key}"}

@router.post("", response_model=Background)
async def create_background_video(video: BackgroundCreate):
    """Create a new background video entry."""
    return await service.create_background(video)

@router.put("/{video_key}", response_model=Background)
async def update_background_video(video_key: str, video: BackgroundUpdate):
    """Update an existing background video entry."""
    updated = await service.update_background(video_key, video)
    if not updated:
        raise HTTPException(status_code=404, detail="Background video not found")
    return updated

@router.delete("/{video_key}")
async def delete_background_video(video_key: str):
    """Delete a background video entry."""
    success = await service.delete_background(video_key)
    if not success:
        raise HTTPException(status_code=404, detail="Background video not found")
    return {"success": True}