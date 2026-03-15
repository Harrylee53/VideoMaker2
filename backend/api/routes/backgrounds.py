from typing import List
from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from backend.api.models.background import Background, BackgroundCreate, BackgroundUpdate
from backend.services.background_service import BackgroundService

router = APIRouter(prefix="/backgrounds", tags=["backgrounds"])

def get_service() -> BackgroundService:
    if not hasattr(get_service, "_instance"):
        get_service._instance = BackgroundService()
    return get_service._instance

@router.get("", response_model=List[Background])
async def list_backgrounds(service: BackgroundService = Depends(get_service)):
    return await service.list_backgrounds()

@router.post("", response_model=Background)
async def create_background(bg: BackgroundCreate, service: BackgroundService = Depends(get_service)):
    return await service.create_background(bg)

@router.put("/{key}", response_model=Background)
async def update_background(key: str, bg: BackgroundUpdate, service: BackgroundService = Depends(get_service)):
    updated = await service.update_background(key, bg)
    if not updated:
        raise HTTPException(status_code=404, detail="Background not found")
    return updated

@router.delete("/{key}")
async def delete_background(key: str, service: BackgroundService = Depends(get_service)):
    success = await service.delete_background(key)
    if not success:
        raise HTTPException(status_code=404, detail="Background not found")
    return {"success": True}

@router.post("/{key}/download")
async def download_background(key: str, background_tasks: BackgroundTasks, service: BackgroundService = Depends(get_service)):
    background = await service.get_background(key)
    if not background:
        raise HTTPException(status_code=404, detail="Background not found")
    
    background_tasks.add_task(service.download_background, key)
    return {"message": f"Download started for {key}"}

@router.get("/registry/status")
async def get_registry_status(service: BackgroundService = Depends(get_service)):
    raw_backgrounds = service._load_backgrounds_raw()
    total = len([k for k in raw_backgrounds.keys() if k != "__comment"])
    
    downloaded = 0
    for key, data in raw_backgrounds.items():
        if key == "__comment":
            continue
        if isinstance(data, list) and len(data) >= 2:
            filename = data[1]
            file_path = service.assets_dir / filename
            if file_path.exists():
                downloaded += 1
    
    return {
        "total": total,
        "downloaded": downloaded,
        "missing": total - downloaded
    }

@router.post("/save")
async def save_backgrounds(service: BackgroundService = Depends(get_service)):
    return {"success": True, "message": "Backgrounds persisted"}

@router.post("/refresh")
async def refresh_backgrounds(service: BackgroundService = Depends(get_service)):
    return {"success": True, "message": "Backgrounds refreshed from file"}
