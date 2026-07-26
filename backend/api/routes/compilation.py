from typing import List, Any
from fastapi import APIRouter, HTTPException, Body, Depends, Request
from backend.api.models.compilation import (
    CompilationConfig,
    CompilationJob,
    GeneratedCompilationRequest,
)
from backend.services.compilation_service import CompilationService

router = APIRouter(prefix="/compilations", tags=["compilations"])

def get_service(request: Request) -> CompilationService:
    return request.app.state.compilation_service

@router.get("/config", response_model=CompilationConfig)
async def get_compilation_config(service: CompilationService = Depends(get_service)):
    return await service.get_compilation_config()

@router.post("/config")
async def update_compilation_config(config: CompilationConfig, service: CompilationService = Depends(get_service)):
    return await service.update_compilation_config(config)

@router.get("/available-videos")
async def list_available_videos(service: CompilationService = Depends(get_service)):
    return await service.list_available_videos()

@router.post("/generate", response_model=CompilationJob)
async def start_compilation(
    video_paths: List[str] = Body(..., embed=True),
    service: CompilationService = Depends(get_service),
):
    if not video_paths:
        raise HTTPException(status_code=400, detail="No videos selected")
    try:
        return await service.start_compilation(video_paths)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/generate-full", response_model=CompilationJob)
async def start_generated_compilation(
    payload: GeneratedCompilationRequest,
    request: Request,
    service: CompilationService = Depends(get_service),
):
    """Generate fresh videos, then combine those outputs into one compilation."""
    video_service = request.app.state.video_service
    thread_config = await video_service.get_config("reddit.thread")
    subreddit = thread_config.get("subreddit") if isinstance(thread_config, dict) else None
    post_id = thread_config.get("post_id") if isinstance(thread_config, dict) else None
    if not subreddit:
        raise HTTPException(status_code=400, detail="Subreddit is not configured")
    return await service.start_generated_compilation(
        video_service=video_service,
        subreddit=subreddit,
        post_id=post_id,
        video_count=payload.video_count,
        max_parallel=payload.max_parallel,
    )

@router.get("/progress/{job_id}", response_model=CompilationJob)
async def get_compilation_progress(job_id: str, service: CompilationService = Depends(get_service)):
    job = await service.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@router.post("/cancel/{job_id}")
async def cancel_compilation(
    job_id: str,
    request: Request,
    service: CompilationService = Depends(get_service),
):
    success = await service.cancel_job(job_id, video_service=request.app.state.video_service)
    if not success:
        raise HTTPException(status_code=404, detail="Job not found or not cancellable")
    return {"success": True}

@router.get("/queue", response_model=List[CompilationJob])
async def get_compilation_queue(service: CompilationService = Depends(get_service)):
    return await service.list_jobs()
