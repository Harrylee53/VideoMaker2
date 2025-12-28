from typing import List, Dict, Any
from fastapi import APIRouter, HTTPException, Body
from backend.api.models.compilation import CompilationConfig, CompilationJob
from backend.services.compilation_service import CompilationService

router = APIRouter(prefix="/compilations", tags=["compilations"])
service = CompilationService()

@router.get("/config", response_model=CompilationConfig)
async def get_compilation_config():
    return await service.get_compilation_config()

@router.post("/config")
async def update_compilation_config(config: CompilationConfig):
    return await service.update_compilation_config(config)

@router.get("/available-videos")
async def list_available_videos():
    return await service.list_available_videos()

@router.post("/generate", response_model=CompilationJob)
async def start_compilation(video_paths: List[str] = Body(..., embed=True)):
    if not video_paths:
        raise HTTPException(status_code=400, detail="No videos selected")
    return await service.start_compilation(video_paths)

@router.get("/progress/{job_id}", response_model=CompilationJob)
async def get_compilation_progress(job_id: str):
    job = await service.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@router.post("/cancel/{job_id}")
async def cancel_compilation(job_id: str):
    success = await service.cancel_job(job_id)
    if not success:
        raise HTTPException(status_code=404, detail="Job not found or not cancellable")
    return {"success": True}

@router.get("/queue", response_model=List[CompilationJob])
async def get_compilation_queue():
    return await service.list_jobs()
