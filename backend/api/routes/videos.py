"""Video CRUD endpoints."""

from datetime import datetime
from typing import List

from fastapi import APIRouter, HTTPException, Request

from backend.api.models.video import (
    VideoCreateRequest,
    VideoGenerateRequest,
    VideoMetadata,
    VideoUpdateRequest,
)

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
