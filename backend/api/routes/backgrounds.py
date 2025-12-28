from typing import List
from fastapi import APIRouter, HTTPException, BackgroundTasks
from backend.api.models.background import Background, BackgroundCreate, BackgroundUpdate
from backend.services.background_service import BackgroundService

router = APIRouter(prefix="/backgrounds", tags=["backgrounds"])
service = BackgroundService()

@router.get("", response_model=List[Background])
async def list_backgrounds():
    return await service.list_backgrounds()

@router.post("", response_model=Background)
async def create_background(bg: BackgroundCreate):
    return await service.create_background(bg)

@router.put("/{key}", response_model=Background)
async def update_background(key: str, bg: BackgroundUpdate):
    updated = await service.update_background(key, bg)
    if not updated:
        raise HTTPException(status_code=404, detail="Background not found")
    return updated

@router.delete("/{key}")
async def delete_background(key: str):
    success = await service.delete_background(key)
    if not success:
        raise HTTPException(status_code=404, detail="Background not found")
    return {"success": True}

@router.post("/{key}/download")
async def download_background(key: str, background_tasks: BackgroundTasks):
    # Check if exists
    backgrounds = await service.list_backgrounds()
    if not any(bg.key == key for bg in backgrounds):
        raise HTTPException(status_code=404, detail="Background not found")
    
    background_tasks.add_task(service.download_background, key)
    return {"message": f"Download started for {key}"}

@router.get("/registry/status")
async def get_registry_status():
    backgrounds = await service.list_backgrounds()
    total = len(backgrounds)
    downloaded = sum(1 for bg in backgrounds if bg.downloaded)
    return {
        "total": total,
        "downloaded": downloaded,
        "missing": total - downloaded
    }

@router.post("/save")
async def save_backgrounds():
    # In this implementation, create/update/delete already save to file
    return {"success": True, "message": "Backgrounds persisted"}

@router.post("/refresh")
async def refresh_backgrounds():
    # Reloading happens on every request in this implementation
    return {"success": True, "message": "Backgrounds refreshed from file"}
