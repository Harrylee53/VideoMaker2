"""Upload queue endpoints."""

from typing import List

from fastapi import APIRouter, HTTPException, Request

from backend.api.models.upload import (
    UploadActionResponse,
    UploadQueueItem,
    UploadQueueRequest,
    UploadStartRequest,
)

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.get("/queue", response_model=List[UploadQueueItem])
async def get_upload_queue(request: Request):
    service = request.app.state.upload_service
    raw = await service.get_queue()

    items: List[UploadQueueItem] = []
    for item in raw:
        # Clamp progress to valid range [0.0, 100.0]
        raw_progress = item.get("progress", 0.0)
        try:
            progress = float(raw_progress or 0.0)
            progress = max(0.0, min(100.0, progress))
        except (ValueError, TypeError):
            progress = 0.0

        # Ensure retry_count is an integer
        raw_retry = item.get("retry_count", 0)
        try:
            retry_count = int(raw_retry or 0)
        except (ValueError, TypeError):
            retry_count = 0

        items.append(
            UploadQueueItem(
                video_id=str(item.get("video_id", "")),
                platform=str(item.get("platform", "unknown")),
                status=str(item.get("status", "pending")),
                progress=progress,
                status_message=item.get("status_message"),
                scheduled_time=item.get("scheduled_time"),
                retry_count=retry_count,
                last_error=item.get("last_error"),
            )
        )

    return items


@router.post("/queue", response_model=UploadActionResponse)
async def queue_upload(payload: UploadQueueRequest, request: Request):
    service = request.app.state.upload_service
    result = await service.queue_upload(
        video_id=payload.video_id,
        platforms=payload.platforms,
        title=payload.title,
        description=payload.description,
        tags=payload.tags,
        scheduled_time=payload.scheduled_time,
    )
    return UploadActionResponse(success=result["success"], message=result["message"])


@router.post("/start", response_model=UploadActionResponse)
async def start_uploads(payload: UploadStartRequest, request: Request):
    service = request.app.state.upload_service
    result = await service.start_uploads(video_ids=payload.video_ids, platforms=payload.platforms)
    return UploadActionResponse(success=result["success"], message=result["message"])


@router.post("/{upload_id}/cancel", response_model=UploadActionResponse)
async def cancel_upload(upload_id: str, request: Request):
    service = request.app.state.upload_service
    result = await service.cancel_upload(upload_id)
    return UploadActionResponse(success=result["success"], message=result["message"])


@router.post("/{upload_id}/retry", response_model=UploadActionResponse)
async def retry_upload(upload_id: str, request: Request):
    service = request.app.state.upload_service
    result = await service.retry_upload(upload_id)
    return UploadActionResponse(success=result["success"], message=result["message"])
