"""Video CRUD endpoints."""

import logging
from datetime import datetime
import uuid
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request, Query
from pydantic import BaseModel

from backend.api.models.video import (
    VideoCreateRequest,
    VideoGenerateRequest,
    VideoMetadata,
    VideoUpdateRequest,
)

logger = logging.getLogger("backend.api.videos")

router = APIRouter(prefix="/videos", tags=["videos"])


@router.get("", response_model=List[VideoMetadata])
async def list_videos(request: Request):
    service = request.app.state.video_service
    raw = await service.list_videos()

    videos: List[VideoMetadata] = []
    for item in raw:
        created_at = item.get("created_at")
        if isinstance(created_at, (int, float)):
            created_at = datetime.utcfromtimestamp(created_at)
        elif created_at is None:
            created_at = datetime.utcnow()

        videos.append(
            VideoMetadata(
                id=str(item.get("id")),
                filename=str(item.get("filename")),
                platforms=list(item.get("platforms") or []),
                caption_mode=str(item.get("caption_mode") or ""),
                scheduled_time=item.get("scheduled_time"),
                upload_status=str(item.get("upload_status") or "pending"),
                source_folder=str(item.get("source_folder") or ""),
                created_at=created_at,
            )
        )

    return videos


class GenerateVideosRequest(BaseModel):
    subreddit: Optional[str] = None
    post_id: Optional[str] = None


@router.post("/generate", response_model=dict)
async def generate_videos(payload: GenerateVideosRequest, request: Request):
    logger.info(f"POST /api/v1/videos/generate called with payload: {payload}")
    service = request.app.state.video_service

    subreddit = payload.subreddit
    post_id = payload.post_id

    if not subreddit:
        logger.debug("Subreddit not provided in payload, fetching from config")
        config_thread = await service.get_config("reddit.thread")
        subreddit = (
            config_thread.get("subreddit") if isinstance(config_thread, dict) else None
        )
        if not post_id:
            post_id = config_thread.get("post_id") if isinstance(config_thread, dict) else None
        logger.debug(f"Resolved from config: subreddit={subreddit}, post_id={post_id}")

    if not subreddit:
        logger.warning("Generation failed: Subreddit is not configured")
        raise HTTPException(status_code=400, detail="Subreddit is not configured")

    app_cfg = await service.get_config("app")
    times_to_run = 1
    if isinstance(app_cfg, dict):
        try:
            times_to_run = int(app_cfg.get("times_to_run") or 1)
        except Exception:
            times_to_run = 1
    
    logger.debug(f"times_to_run set to {times_to_run}")

    video_id = f"gen_{uuid.uuid4().hex}"
    logger.info(f"Triggering generation for video_id={video_id}")
    return await service.generate_video(
        video_id=video_id,
        subreddit=subreddit,
        post_id=post_id,
        times_to_run=times_to_run,
    )


@router.get("/history", response_model=dict)
async def get_generation_history(
    request: Request,
    limit: int = Query(10, ge=1, le=50),
    offset: int = Query(0, ge=0),
):
    logger.info(f"GET /api/v1/videos/history called with limit={limit}, offset={offset}")
    service = request.app.state.video_service
    return await service.get_generation_history(limit=limit, offset=offset)


@router.delete("/history", response_model=dict)
async def clear_generation_history(request: Request):
    """Clear all generation history."""
    logger.info("[API] [INFO] Clearing generation history")
    service = request.app.state.video_service
    result = await service.clear_generation_history()
    logger.info(f"[API] [INFO] Cleared generation history: {result}")
    return result


@router.post("/generation/{job_id}/cancel", response_model=dict)
async def cancel_generation(job_id: str, request: Request):
    logger.info(f"[cancel_generation] Endpoint called with job_id={job_id}")
    service = request.app.state.video_service
    
    # Check if job exists
    if job_id not in service._jobs:
        logger.warning(f"[cancel_generation] Job {job_id} not found")
        raise HTTPException(status_code=404, detail="Generation job not found")
    
    logger.info(f"[cancel_generation] Found job {job_id} in service")
    ok = await service.cancel_generation(job_id)
    if not ok:
        logger.warning(f"[cancel_generation] Cancel failed for job {job_id}")
        raise HTTPException(status_code=404, detail="Generation job not found")
    logger.info(f"[cancel_generation] Cancel successful for job {job_id}")
    return {"success": True, "job_id": job_id}


@router.get("/{video_id}", response_model=VideoMetadata)
async def get_video(video_id: str, request: Request):
    service = request.app.state.video_service
    item = await service.get_video(video_id)
    if not item:
        raise HTTPException(status_code=404, detail="Video not found")

    created_at = item.get("created_at")
    if isinstance(created_at, (int, float)):
        created_at = datetime.utcfromtimestamp(created_at)
    elif created_at is None:
        created_at = datetime.utcnow()

    return VideoMetadata(
        id=str(item.get("id")),
        filename=str(item.get("filename")),
        platforms=list(item.get("platforms") or []),
        caption_mode=str(item.get("caption_mode") or ""),
        scheduled_time=item.get("scheduled_time"),
        upload_status=str(item.get("upload_status") or "pending"),
        source_folder=str(item.get("source_folder") or ""),
        created_at=created_at,
    )


@router.post("", response_model=dict)
async def create_video(payload: VideoCreateRequest, request: Request):
    service = request.app.state.video_service
    data = payload.model_dump(exclude_unset=True)

    return await service.create_video(
        subreddit=data.get("subreddit"),
        post_id=data.get("post_id"),
        filename=data.get("filename"),
        platforms=data.get("platforms"),
        caption_mode=data.get("caption_mode"),
        scheduled_time=data.get("scheduled_time"),
        source_folder=data.get("source_folder"),
        title=data.get("title"),
        description=data.get("description"),
        tags=data.get("tags"),
    )


@router.patch("/{video_id}", response_model=dict)
async def update_video(video_id: str, payload: VideoUpdateRequest, request: Request):
    # Placeholder: metadata persistence not yet implemented
    service = request.app.state.video_service
    item = await service.get_video(video_id)
    if not item:
        raise HTTPException(status_code=404, detail="Video not found")

    return {
        "success": True,
        "video_id": video_id,
        "message": "Update accepted (metadata persistence not implemented)",
        "updates": payload.model_dump(exclude_unset=True),
    }


@router.delete("/{video_id}", response_model=dict)
async def delete_video(video_id: str, request: Request):
    service = request.app.state.video_service
    ok = await service.delete_video(video_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Video not found")
    return {"success": True, "video_id": video_id}


@router.post("/{video_id}/generate", response_model=dict)
async def generate_video(video_id: str, payload: VideoGenerateRequest, request: Request):
    service = request.app.state.video_service
    return await service.generate_video(
        video_id=video_id,
        force_rerender=payload.force_rerender,
        subreddit=payload.subreddit,
        post_id=payload.post_id,
        times_to_run=payload.times_to_run
    )
