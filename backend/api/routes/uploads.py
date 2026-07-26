"""Canonical upload orchestration API routes."""

import logging
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Request, status

from backend.api.models.upload import (
    PublishOptimizationRequest,
    UploadActionResponse,
    UploadQueueRequest,
    UploadStatusResponse,
    UploadWorkerRequest,
)
from backend.services.publish_optimizer import generate_metadata, recommend_schedule, score_metadata
from uploads.models import UploadJob, UploadStatus

logger = logging.getLogger("backend.api.uploads")
router = APIRouter(prefix="/uploads", tags=["uploads"])


def _get_workflow(request: Request):
    workflow = getattr(request.app.state, "upload_workflow", None)
    if workflow is None:
        raise HTTPException(status_code=503, detail="Upload workflow is not initialized")
    return workflow


def _serialize_job(job: UploadJob) -> Dict[str, Any]:
    data = job.to_dict()
    if job.schedule_time is None:
        dispatch_mode = "immediate"
    elif job.platform == "youtube":
        dispatch_mode = "platform_scheduled"
    else:
        dispatch_mode = "local_scheduled"
    return {
        "job_id": job.job_id,
        "video_id": job.metadata.get("video_id") or job.metadata.get("post_id") or None,
        "platform": job.platform,
        "account_id": job.metadata.get("account_id"),
        "account_name": job.metadata.get("account_name"),
        "video_path": job.video_path,
        "title": job.title,
        "status": job.status.value,
        "progress": data["progress"],
        "retry_count": job.retry_count,
        "error_message": job.error_message,
        "schedule_time": data["schedule_time"],
        "dispatch_mode": dispatch_mode,
        "platform_id": job.platform_id,
        "platform_url": job.platform_url,
    }


def _status(workflow) -> Dict[str, Any]:
    manager = workflow.manager
    return {
        "jobs": [_serialize_job(job) for job in manager.get_all_jobs()],
        "statistics": manager.get_statistics(),
        "running": bool(manager.running),
        "workers_alive": sum(worker.is_alive() for worker in manager.workers),
    }


@router.get("/status", response_model=UploadStatusResponse)
async def get_upload_status(request: Request) -> Dict[str, Any]:
    """Return one canonical queue status shape."""
    return _status(_get_workflow(request))


@router.post("/queue", response_model=UploadStatusResponse, status_code=status.HTTP_201_CREATED)
async def queue_uploads(payload: UploadQueueRequest, request: Request) -> Dict[str, Any]:
    """Queue selected library videos for the requested platforms."""
    workflow = _get_workflow(request)
    video_service = request.app.state.video_service
    missing_video_ids = []
    created_jobs = []
    account_catalog = request.app.state.config_service.credential_store.list_accounts()
    resolved_accounts: Dict[str, Dict[str, Any]] = {}
    for platform in payload.platforms:
        available = account_catalog.get(platform, [])
        requested_id = payload.accounts.get(platform)
        account = next(
            (
                item
                for item in available
                if item.get("configured")
                and (item.get("id") == requested_id if requested_id else item.get("is_default"))
            ),
            None,
        )
        if account is None:
            detail = f"Selected account is unavailable for {platform}" if requested_id else f"No default account is configured for {platform}"
            raise HTTPException(status_code=409, detail=detail)
        resolved_accounts[platform] = account

    for video_id in payload.video_ids:
        video = await video_service.get_video(video_id)
        video_path = video_service.get_video_path(video_id)
        if video is None or video_path is None:
            missing_video_ids.append(video_id)
            continue

        optimized_metadata = payload.metadata_by_video.get(video_id, {})
        reddit_obj = {
            "thread_title": optimized_metadata.get("title") or payload.title or video.get("title") or Path(video_path).stem,
            "subreddit": video.get("source_folder", "reddit"),
            "thread_id": video_id,
        }
        jobs = workflow.queue_video_for_platforms(
            video_path=video_path,
            reddit_obj=reddit_obj,
            platform_list=payload.platforms,
            schedule_time=payload.scheduled_times.get(video_id, payload.scheduled_time),
            account_map=resolved_accounts,
            job_metadata={**payload.metadata, "video_id": video_id},
        )
        for job in jobs:
            optimized_description = optimized_metadata.get("description")
            optimized_tags = optimized_metadata.get("tags")
            if optimized_description is not None or payload.description is not None:
                job.description = optimized_description if optimized_description is not None else payload.description
            if optimized_tags is not None or payload.tags is not None:
                job.tags = optimized_tags if optimized_tags is not None else payload.tags
        created_jobs.extend(jobs)

    if missing_video_ids:
        raise HTTPException(
            status_code=404,
            detail={"message": "One or more videos were not found", "video_ids": missing_video_ids},
        )
    if not created_jobs:
        raise HTTPException(
            status_code=409,
            detail="No jobs were queued. Check that the selected platforms are enabled.",
        )
    workflow.manager.save_state()
    return _status(workflow)


@router.post("/optimize")
async def optimize_publish_details(payload: PublishOptimizationRequest, request: Request) -> Dict[str, Any]:
    """Generate local metadata and explainable publishing-time recommendations."""
    video_service = request.app.state.video_service
    videos = []
    missing_video_ids = []
    for video_id in payload.video_ids:
        video = await video_service.get_video(video_id)
        if video is None:
            missing_video_ids.append(video_id)
        else:
            videos.append(video)
    if missing_video_ids:
        raise HTTPException(
            status_code=404,
            detail={"message": "One or more videos were not found", "video_ids": missing_video_ids},
        )

    recommendations = []
    for video_id, video in zip(payload.video_ids, videos):
        metadata = generate_metadata(video)
        recommendations.append({
            "video_id": video_id,
            **metadata,
            "seo": score_metadata(
                metadata["title"],
                metadata["description"],
                metadata["tags"],
                metadata["primary_keyword"],
            ),
        })

    history = _get_workflow(request).manager.get_history_entries(limit=250)
    schedule = recommend_schedule(len(videos), payload.timezone, history)
    for recommendation, slot in zip(recommendations, schedule["plan"]):
        recommendation["scheduled_time"] = slot["scheduled_time"]

    return {"recommendations": recommendations, "schedule": schedule}


@router.post("/workers/start", response_model=UploadActionResponse)
async def start_workers(payload: UploadWorkerRequest, request: Request) -> Dict[str, Any]:
    """Start the managed upload worker pool."""
    workflow = _get_workflow(request)
    if not workflow.manager.running:
        workflow.start_upload_workers(payload.num_workers)
    return {
        "success": True,
        "message": "Upload workers are running",
        "status": _status(workflow),
    }


@router.post("/workers/stop", response_model=UploadActionResponse)
async def stop_workers(request: Request) -> Dict[str, Any]:
    """Stop the managed upload worker pool."""
    workflow = _get_workflow(request)
    if workflow.manager.running:
        workflow.stop_upload_workers()
    return {
        "success": True,
        "message": "Upload workers are stopped",
        "status": _status(workflow),
    }


@router.delete("/queue", response_model=UploadActionResponse)
async def clear_queue(request: Request) -> Dict[str, Any]:
    """Cancel every pending upload job."""
    workflow = _get_workflow(request)
    cancelled = 0
    for job in workflow.manager.get_jobs_by_status(UploadStatus.PENDING):
        cancelled += int(workflow.manager.cancel_job(job.job_id))
    workflow.manager.save_state()
    return {
        "success": True,
        "message": f"Cancelled {cancelled} pending upload job(s)",
        "status": _status(workflow),
    }


@router.delete("/queue/{job_id}", response_model=UploadActionResponse)
async def cancel_job(job_id: str, request: Request) -> Dict[str, Any]:
    """Cancel one upload job."""
    workflow = _get_workflow(request)
    if not workflow.manager.cancel_job(job_id):
        raise HTTPException(status_code=404, detail="Upload job not found")
    workflow.manager.save_state()
    return {
        "success": True,
        "message": f"Cancelled upload job {job_id}",
        "status": _status(workflow),
    }
