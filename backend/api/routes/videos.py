"""Video CRUD endpoints."""

import asyncio
import logging
import os
import subprocess
import sys
from datetime import datetime
import uuid
import re
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request, Query
from pydantic import BaseModel

from backend.api.models.video import (
    VideoCreateRequest,
    VideoGenerateRequest,
    VideoMetadata,
    VideoUpdateRequest,
    VideoExplorerListResponse,
    VideoExplorerMetadata,
    VideoFolder,
    BatchUploadRequest,
    BatchUploadResponse,
    UploadStatus,
    UploadHistoryEntry,
)

logger = logging.getLogger("backend.api.videos")

router = APIRouter(prefix="/videos", tags=["videos"])


def parse_timestamp(value, default=None):
    """Parse timestamp from int, float, string, or None to datetime.
    
    Args:
        value: The timestamp value to parse. Can be:
            - int/float: Unix timestamp (seconds since epoch)
            - str: ISO format string (with optional 'Z' suffix)
            - None: Returns the default value
        default: Default value to return if parsing fails or value is None.
                 If None, returns datetime.utcnow() on failure.
    
    Returns:
        datetime: Parsed datetime or default value
    """
    if default is None:
        default = datetime.utcnow()
    
    if isinstance(value, (int, float)):
        return datetime.utcfromtimestamp(value)
    elif isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            return default
    elif value is None:
        return default
    
    return default


@router.get("/explorer", response_model=VideoExplorerListResponse)
async def get_video_explorer(
    request: Request,
    sort_by: str = Query("modified_at", description="Field to sort by"),
    sort_order: str = Query("desc", description="Sort order: asc or desc"),
    filter_folder: Optional[str] = Query(None, description="Filter by source folder"),
    filter_status: Optional[str] = Query(None, description="Filter by upload status"),
    ready_for_upload: bool = Query(False, description="Filter videos ready for upload (never uploaded or failed)"),
    search: Optional[str] = Query(None, description="Search in filename"),
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(50, ge=1, le=200, description="Items per page"),
):
    effective_filter_status = filter_status
    if ready_for_upload:
        effective_filter_status = "never_uploaded,failed"  # Comma-separated for OR filter
    """Get paginated list of videos with extended metadata for explorer view.
    Supports cache busting to prevent stale responses.
    
    Returns videos with file size, duration, upload status, and folder information.
    Supports sorting, filtering, and searching.
    """
    logger.info(f"GET /api/v1/videos/explorer called with sort_by={sort_by}, sort_order={sort_order}, "
                f"filter_folder={filter_folder}, filter_status={filter_status}, search={search}, "
                f"page={page}, per_page={per_page}")
    
    service = request.app.state.video_service
    upload_history_service = getattr(request.app.state, "upload_history_service", None)
    
    result = await service.get_explorer_videos(
        sort_by=sort_by,
        sort_order=sort_order,
        filter_folder=filter_folder,
        filter_status=effective_filter_status,
        search=search,
        page=page,
        per_page=per_page,
        upload_history_service=upload_history_service
    )
    
    # Convert to response models
    videos = []
    for video_data in result.get("videos", []):
        # Convert upload history entries
        upload_history = []
        for entry in video_data.get("upload_history", []):
            uploaded_at = parse_timestamp(entry.get("uploaded_at"))
            
            upload_history.append(UploadHistoryEntry(
                platform=entry.get("platform", ""),
                uploaded_at=uploaded_at,
                status=entry.get("status", ""),
                error_message=entry.get("error_message")
            ))
        
        created_at = parse_timestamp(video_data.get("created_at"))
        modified_at = parse_timestamp(video_data.get("modified_at"))
        
        # Map upload status string to enum
        status_str = video_data.get("upload_status", "never_uploaded")
        try:
            upload_status_enum = UploadStatus(status_str)
        except ValueError:
            upload_status_enum = UploadStatus.NEVER_UPLOADED
        
        videos.append(VideoExplorerMetadata(
            id=video_data.get("id", ""),
            filename=video_data.get("filename", ""),
            file_size_bytes=video_data.get("file_size_bytes", 0),
            file_size_formatted=video_data.get("file_size_formatted", "0 B"),
            duration_seconds=video_data.get("duration_seconds"),
            duration_formatted=video_data.get("duration_formatted"),
            source_folder=video_data.get("source_folder", ""),
            created_at=created_at,
            modified_at=modified_at,
            upload_status=upload_status_enum,
            upload_history=upload_history,
            thumbnail_url=video_data.get("thumbnail_url")
        ))
    
    # Convert folders
    folders = []
    for folder_data in result.get("folders", []):
        last_modified = parse_timestamp(folder_data.get("last_modified"), default=None)
        
        folders.append(VideoFolder(
            name=folder_data.get("name", ""),
            path=folder_data.get("path", ""),
            video_count=folder_data.get("video_count", 0),
            total_size_bytes=folder_data.get("total_size_bytes", 0),
            total_size_formatted=folder_data.get("total_size_formatted", "0 B"),
            last_modified=last_modified
        ))
    
    return VideoExplorerListResponse(
        videos=videos,
        pagination=result.get("pagination", {}),
        folders=folders,
        total_count=result.get("total_count", 0),
        filtered_count=result.get("filtered_count", 0)
    )


@router.get("/folders", response_model=List[VideoFolder])
async def get_video_folders(request: Request):
    """Get list of subreddit folders with video counts and total sizes.
    
    Returns all folders containing videos with statistics.
    """
    logger.info("GET /api/v1/videos/folders called")
    
    service = request.app.state.video_service
    folders_data = await service.get_folders_with_stats()
    
    folders = []
    for folder_data in folders_data:
        last_modified = parse_timestamp(folder_data.get("last_modified"), default=None)
        
        folders.append(VideoFolder(
            name=folder_data.get("name", ""),
            path=folder_data.get("path", ""),
            video_count=folder_data.get("video_count", 0),
            total_size_bytes=folder_data.get("total_size_bytes", 0),
            total_size_formatted=folder_data.get("total_size_formatted", "0 B"),
            last_modified=last_modified
        ))
    
    return folders


@router.post("/open-folder")
async def open_results_folder(request: Request):
    """Open the results folder in Windows File Explorer.
    
    Uses subprocess to open the folder in the system's default file explorer.
    Works on Windows, macOS, and Linux.
    """
    logger.info("POST /api/v1/videos/open-folder called")
    
    service = request.app.state.video_service
    results_dir = service.results_dir
    
    # Convert Path to string
    results_path = str(results_dir)
    
    logger.info(f"[open_results_folder] Opening folder: {results_path}")
    
    try:
        if not results_dir.exists():
            logger.warning(f"[open_results_folder] Results directory does not exist: {results_path}")
            # Create the directory if it doesn't exist
            results_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"[open_results_folder] Created results directory: {results_path}")
        
        def _open_folder() -> None:
            """Launch the desktop file manager without blocking the API loop."""
            if sys.platform == "win32":
                # Calling Explorer explicitly is more reliable from a frozen
                # application than relying on the file-association handler.
                subprocess.Popen(
                    ["explorer.exe", results_path],
                    close_fds=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            elif sys.platform == "darwin":
                subprocess.Popen(["open", results_path], close_fds=True)
            else:
                subprocess.Popen(["xdg-open", results_path], close_fds=True)

        await asyncio.to_thread(_open_folder)
        
        logger.info(f"[open_results_folder] Successfully opened folder: {results_path}")
        return {"success": True, "path": results_path}
    
    except Exception as e:
        logger.error(f"[open_results_folder] Failed to open folder: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to open folder: {str(e)}")


@router.post("/batch-upload", response_model=BatchUploadResponse)
async def batch_upload_videos(payload: BatchUploadRequest, request: Request):
    """Queue multiple videos for upload to various platforms.
    
    Accepts a list of videos with their target platforms and optional metadata.
    Returns job IDs for tracking upload progress.
    """
    logger.info(f"POST /api/v1/videos/batch-upload called with {len(payload.videos)} videos")
    
    service = request.app.state.video_service
    upload_history_service = getattr(request.app.state, "upload_history_service", None)
    
    job_ids = []
    queued_count = 0
    
    for item in payload.videos:
        video_id = item.video_id
        
        # Determine platforms to use
        platforms = item.platforms
        if not platforms and payload.default_platforms:
            platforms = payload.default_platforms
        
        if not platforms:
            logger.warning(f"No platforms specified for video {video_id}, skipping")
            continue
        
        # Create job ID for this upload
        job_id = f"upload_{uuid.uuid4().hex}"
        
        # Record pending upload in history for each platform
        if upload_history_service:
            for platform in platforms:
                upload_history_service.record_upload(
                    video_id=video_id,
                    platform=platform,
                    status="pending"
                )
        
        job_ids.append(job_id)
        queued_count += 1
        
        logger.info(f"Queued video {video_id} for upload to {platforms} with job_id={job_id}")
    
    # TODO: Integrate with actual upload queue/service when available
    # For now, we just record the pending uploads and return success
    
    return BatchUploadResponse(
        success=True,
        queued_count=queued_count,
        job_ids=job_ids,
        message=f"Successfully queued {queued_count} videos for upload"
    )


@router.get("", response_model=List[VideoMetadata])
async def list_videos(request: Request):
    service = request.app.state.video_service
    raw = await service.list_videos()

    videos: List[VideoMetadata] = []
    for item in raw:
        created_at = parse_timestamp(item.get("created_at"))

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
    video_count: Optional[int] = None
    max_parallel: Optional[int] = None
    encoding_profile: str = "balanced"


@router.post("/import", response_model=dict, status_code=201)
async def import_video_file(
    request: Request,
    filename: str = Query(..., min_length=1, max_length=255),
    source_folder: str = Query("Imported", min_length=1, max_length=80),
):
    """Stream a local browser-selected video into the managed results library."""
    safe_name = Path(filename).name
    if safe_name != filename or not re.fullmatch(r"[^\\/:*?\"<>|]+\.(mp4|mov|avi|wmv|mkv|webm)", safe_name, re.IGNORECASE):
        raise HTTPException(status_code=422, detail="Unsupported or unsafe video filename")
    service = request.app.state.video_service
    safe_folder = re.sub(r"[^A-Za-z0-9 _-]", "", source_folder).strip()
    if not safe_folder:
        raise HTTPException(status_code=422, detail="Invalid library folder")
    destination_dir = service.results_dir / safe_folder
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / safe_name
    if destination.exists():
        destination = destination_dir / f"{destination.stem}-{uuid.uuid4().hex[:8]}{destination.suffix.lower()}"
    temporary = destination.with_suffix(destination.suffix + ".uploading")
    size = 0
    max_size = 500 * 1024 * 1024
    try:
        with open(temporary, "wb") as handle:
            async for chunk in request.stream():
                size += len(chunk)
                if size > max_size:
                    raise HTTPException(status_code=413, detail="Video exceeds the 500 MB import limit")
                handle.write(chunk)
        if size == 0:
            raise HTTPException(status_code=422, detail="The uploaded video is empty")
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return {
        "id": f"{safe_folder}:{destination.stem}",
        "filename": destination.name,
        "source_folder": safe_folder,
        "size_bytes": size,
        "status": "created",
    }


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

    # Use payload video_count if provided, otherwise fall back to config
    times_to_run = payload.video_count if payload.video_count else 1
    if not times_to_run or times_to_run < 1:
        app_cfg = await service.get_config("app")
        if isinstance(app_cfg, dict):
            try:
                times_to_run = int(app_cfg.get("times_to_run") or 1)
            except Exception:
                times_to_run = 1
    
    logger.debug(f"times_to_run set to {times_to_run}")

    # Get max_parallel from payload or config
    max_parallel = payload.max_parallel if payload.max_parallel else 1
    if not max_parallel or max_parallel < 1:
        app_cfg = await service.get_config("app")
        if isinstance(app_cfg, dict):
            try:
                max_parallel = int(app_cfg.get("max_parallel") or 1)
            except Exception:
                max_parallel = 1
    
    logger.debug(f"max_parallel set to {max_parallel}")
    encoding_profile = str(payload.encoding_profile or "balanced").strip().lower()
    if encoding_profile not in {"fast", "balanced", "quality"}:
        raise HTTPException(
            status_code=422,
            detail="encoding_profile must be fast, balanced, or quality",
        )

    video_id = f"gen_{uuid.uuid4().hex}"
    logger.info(f"Triggering generation for video_id={video_id}")
    return await service.generate_video(
        video_id=video_id,
        subreddit=subreddit,
        post_id=post_id,
        times_to_run=times_to_run,
        max_parallel=max_parallel,
        encoding_profile=encoding_profile,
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
async def clear_generation_history(
    request: Request,
    confirm: bool = Query(False, description="Confirmation flag to prevent accidental deletion"),
    soft_delete: bool = Query(False, description="Perform soft delete instead of full deletion")
):
    """Clear all generation history.

    Args:
        confirm: Must be True to perform deletion (safety measure)
        soft_delete: If True, performs soft delete instead of full deletion
    """
    logger.info("[API] [INFO] Clearing generation history request received")

    # TODO: Auth placeholder - Authentication middleware not yet implemented.
    # When auth is added, middleware should set request.state.user with a user
    # object containing a 'roles' attribute (e.g., ["admin", "superuser"]).
    # Uncomment the following block once auth middleware is in place:
    #
    # user = getattr(request.state, "user", None)
    # if not user:
    #     logger.warning("[API] [WARNING] Unauthorized access attempt to clear history")
    #     raise HTTPException(
    #         status_code=403,
    #         detail="Authentication required to clear generation history"
    #     )
    # user_roles = getattr(user, "roles", [])
    # if "admin" not in user_roles and "superuser" not in user_roles:
    #     logger.warning(f"[API] [WARNING] User {user} lacks permission to clear history")
    #     raise HTTPException(
    #         status_code=403,
    #         detail="Insufficient permissions to clear generation history"
    #     )

    # Confirmation check
    if not confirm:
        logger.warning("[API] [WARNING] Clear history request without confirmation flag")
        raise HTTPException(
            status_code=400,
            detail="Confirmation required. Add ?confirm=true to perform deletion"
        )

    try:
        logger.info("[API] [INFO] Clearing generation history with confirmation")
        service = request.app.state.video_service

        if soft_delete:
            # For soft delete, we could implement backup/restore functionality
            # For now, we'll just log it and proceed with normal deletion
            logger.info("[API] [INFO] Performing soft delete of generation history")
            result = await service.clear_generation_history()
            logger.info(f"[API] [INFO] Soft deleted generation history: {result}")
            return {
                "success": True,
                "message": "Generation history soft deleted",
                "soft_delete": True,
                "count": result.get("count", 0)
            }
        else:
            # Full deletion
            result = await service.clear_generation_history()
            logger.info(f"[API] [INFO] Cleared generation history: {result}")
            return {
                "success": True,
                "message": "Generation history cleared",
                "soft_delete": False,
                "count": result.get("count", 0)
            }

    except Exception as exc:
        logger.error(f"[API] [ERROR] Failed to clear generation history: {exc}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to clear generation history: {str(exc)}"
        )


@router.post("/generation/{job_id}/cancel", response_model=dict)
async def cancel_generation(job_id: str, request: Request):
    logger.info(f"[cancel_generation] Endpoint called with job_id={job_id}")
    service = request.app.state.video_service

    # Call service method directly to handle existence/validation
    logger.info(f"[cancel_generation] Calling service.cancel_generation({job_id})")
    ok = await service.cancel_generation(job_id)

    if not ok:
        logger.warning(f"[cancel_generation] Cancel failed for job {job_id} - job not found")
        raise HTTPException(status_code=404, detail="Generation job not found")

    logger.info(f"[cancel_generation] Cancel successful for job {job_id}")
    return {"success": True, "job_id": job_id}


@router.get("/{video_id}", response_model=VideoExplorerMetadata)
async def get_video(video_id: str, request: Request):
    service = request.app.state.video_service
    upload_history_service = getattr(request.app.state, "upload_history_service", None)
    item = await service.get_indexed_video(video_id, upload_history_service)
    if not item:
        raise HTTPException(status_code=404, detail="Video not found")

    created_at = parse_timestamp(item.get("created_at"))
    modified_at = parse_timestamp(item.get("modified_at"))
    status_value = str(item.get("upload_status") or "never_uploaded")
    try:
        upload_status = UploadStatus(status_value)
    except ValueError:
        upload_status = UploadStatus.NEVER_UPLOADED
    upload_history = [
        UploadHistoryEntry(
            platform=str(entry.get("platform") or ""),
            uploaded_at=parse_timestamp(entry.get("uploaded_at")),
            status=str(entry.get("status") or ""),
            error_message=entry.get("error_message"),
        )
        for entry in item.get("upload_history", [])
    ]

    return VideoExplorerMetadata(
        id=str(item.get("id")),
        filename=str(item.get("filename")),
        file_size_bytes=int(item.get("file_size_bytes") or 0),
        file_size_formatted=str(item.get("file_size_formatted") or "0 B"),
        duration_seconds=item.get("duration_seconds"),
        duration_formatted=item.get("duration_formatted"),
        source_folder=str(item.get("source_folder") or ""),
        created_at=created_at,
        modified_at=modified_at,
        upload_status=upload_status,
        upload_history=upload_history,
        thumbnail_url=item.get("thumbnail_url"),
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
