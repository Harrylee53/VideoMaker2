"""Upload service - wrapper around UploadWorkflow.

The core upload engine runs in background threads (uploads.manager). This service
provides an async-friendly interface for the API layer and bridges upload events
into WebSocket broadcasts.
"""

from __future__ import annotations

import logging
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional

from backend.utils.runtime import app_root
from backend.utils.websocket_manager import manager as ws_manager

project_root = app_root()
sys.path.insert(0, str(project_root))

logger = logging.getLogger("backend.upload_service")


class UploadService:
    """Service for upload queue management."""

    def __init__(self, video_service: Optional[Any] = None) -> None:
        self._workflow: Any = None
        self._ws_callback_registered = False
        self._video_service = video_service

    def _ensure_workflow(self) -> Any:
        """Lazy initialize UploadWorkflow."""
        if self._workflow is not None:
            return self._workflow

        try:
            from uploads.workflow import UploadWorkflow
            from utils import settings

            upload_config = settings.get_upload_settings()
            self._workflow = UploadWorkflow(upload_config)
            logger.info("UploadWorkflow initialized")

            if not self._ws_callback_registered and hasattr(self._workflow, "add_event_callback"):
                self._workflow.add_event_callback(self._handle_upload_event)
                self._ws_callback_registered = True
        except Exception as exc:
            logger.warning("UploadWorkflow not available: %s", exc)
            self._workflow = None

        return self._workflow

    def _handle_upload_event(self, event: Any) -> None:
        """Translate UploadEvent -> WebSocket notifications.

        Called from upload worker threads.
        """

        try:
            event_type = getattr(event, "event_type", "")
            job_id = getattr(event, "job_id", "")
            platform = getattr(event, "platform", None)
            data = getattr(event, "data", {}) or {}

            status: Optional[str] = None
            progress: int = 0
            message: str = ""

            job_dict = data.get("job") if isinstance(data, dict) else None
            if isinstance(job_dict, dict):
                status = job_dict.get("status")
                progress = int((job_dict.get("progress") or {}).get("percentage") or 0)
                message = (job_dict.get("progress") or {}).get("status_message") or ""

            if not status:
                workflow = self._workflow
                upload_manager = getattr(workflow, "manager", None) if workflow else None
                job = upload_manager.get_job(job_id) if upload_manager and hasattr(upload_manager, "get_job") else None
                if job is not None:
                    raw_status = getattr(job, "status", None)
                    status = getattr(raw_status, "value", raw_status) or status
                    progress = int(getattr(getattr(job, "progress", None), "percentage", 0) or 0)
                    message = getattr(getattr(job, "progress", None), "status_message", "") or ""

            if not status:
                status_map = {
                    "job_queued": "pending",
                    "auth_start": "authenticating",
                    "auth_success": "preparing",
                    "retry": "retrying",
                    "quota_exceeded": "failed",
                    "job_completed": "completed",
                    "job_failed": "failed",
                    "job_cancelled": "cancelled",
                }
                status = status_map.get(event_type, "pending")

            if event_type in {"job_failed", "quota_exceeded"} and isinstance(data, dict):
                message = data.get("error") or data.get("full_error") or message

            ws_manager.publish_status(
                upload_id=job_id,
                status=str(status),
                progress=progress,
                message=message,
                platform=platform,
                event_type=event_type,
            )

            if event_type in {
                "job_queued",
                "job_cancelled",
                "job_completed",
                "job_failed",
            }:
                ws_manager.publish_queue_update()
        except Exception:
            # Never let the upload worker crash due to notification logic.
            return

    async def get_queue(self) -> List[Dict[str, Any]]:
        """Return current upload queue."""

        workflow = self._ensure_workflow()
        if workflow is None:
            return []

        try:
            upload_manager = getattr(workflow, "manager", None)
            jobs = getattr(upload_manager, "jobs", None)
            if not jobs:
                return []

            queue: List[Dict[str, Any]] = []
            for job_id, job in jobs.items() if isinstance(jobs, dict) else enumerate(jobs):
                raw_status = getattr(job, "status", "pending")
                status = getattr(raw_status, "value", raw_status)

                progress_obj = getattr(job, "progress", None)
                progress = float(getattr(progress_obj, "percentage", 0.0) or 0.0)
                status_message = getattr(progress_obj, "status_message", None)

                queue.append(
                    {
                        "video_id": getattr(job, "job_id", str(job_id)),
                        "platform": getattr(job, "platform", "unknown"),
                        "status": status,
                        "progress": progress,
                        "status_message": status_message,
                        "scheduled_time": getattr(job, "schedule_time", None),
                        "retry_count": getattr(job, "retry_count", 0),
                        "last_error": getattr(job, "error_message", None),
                    }
                )
            return queue
        except Exception as exc:
            logger.error("Error getting upload queue: %s", exc)
            return []

    async def queue_upload(
        self,
        video_id: str,
        platforms: List[str],
        title: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
        scheduled_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Add video to the upload queue with custom metadata."""
        workflow = self._ensure_workflow()
        if workflow is None:
            return {"success": False, "message": "Upload workflow not initialized"}

        try:
            # We need to resolve the video_id to a physical path.
            # In this service architecture, we'd ideally ask VideoService.
            # For simplicity, we'll re-implement the logic here or assume video_id
            # contains enough info (subreddit:filename).
            
            if self._video_service is None:
                from backend.services.video_service import VideoService
                self._video_service = VideoService()
            video_service = self._video_service
            video = await video_service.get_video(video_id)
            
            if not video:
                return {"success": False, "message": "Video not found"}
            
            source_folder = video.get("source_folder")
            filename = video.get("filename")
            
            if not source_folder or not filename:
                return {"success": False, "message": "Video metadata incomplete: missing source_folder or filename"}
            
            video_path = video_service.results_dir / str(source_folder) / str(filename)
            
            if not video_path.exists():
                return {"success": False, "message": "Video file not found on disk"}

            upload_manager = getattr(workflow, "manager", None)
            if upload_manager is None:
                return {"success": False, "message": "Upload manager not available"}

            if not platforms:
                return {"success": False, "message": "No platforms specified"}

            queued_count = 0
            for platform in platforms:
                job = upload_manager.create_job(
                    platform=platform,
                    video_path=str(video_path),
                    title=title or filename,
                    description=description or f"Uploaded from Reddit Video Maker. Subreddit: {source_folder}",
                    tags=tags or [],
                    visibility="public",  # Default
                )
                
                if scheduled_time:
                    job.schedule_time = scheduled_time
                
                upload_manager.queue_job(job)
                queued_count += 1
            
            ws_manager.publish_queue_update()
            return {"success": True, "message": f"Queued {queued_count} jobs for video {video_id}"}
            
        except Exception as exc:
            logger.error("Error queueing upload: %s", exc)
            return {"success": False, "message": str(exc)}

    async def start_uploads(
        self, video_ids: Optional[List[str]] = None, platforms: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Start upload workers.

        Args:
            video_ids: Optional selection of job IDs to prioritize (currently unused).
            platforms: Optional platform list (reserved for future).
        """

        _ = video_ids
        _ = platforms

        workflow = self._ensure_workflow()
        if workflow is None:
            return {"success": False, "message": "Upload workflow not initialized"}

        try:
            if hasattr(workflow, "start_upload_workers"):
                workflow.start_upload_workers(num_workers=1)
                ws_manager.publish_queue_update()
                return {"success": True, "message": "Upload workers started"}

            return {"success": False, "message": "Upload start method not available"}
        except Exception as exc:
            logger.error("Error starting uploads: %s", exc)
            return {"success": False, "message": str(exc)}

    async def cancel_upload(self, upload_id: str) -> Dict[str, Any]:
        """Cancel specific upload job."""

        workflow = self._ensure_workflow()
        if workflow is None:
            return {"success": False, "message": "Upload workflow not initialized"}

        try:
            upload_manager = getattr(workflow, "manager", None)
            if upload_manager is None or not hasattr(upload_manager, "cancel_job"):
                return {"success": False, "message": "Cancel method not available"}

            ok = bool(upload_manager.cancel_job(upload_id))
            ws_manager.publish_queue_update()
            return {
                "success": ok,
                "message": f"Upload {upload_id} cancelled" if ok else "Upload not found",
            }
        except Exception as exc:
            logger.error("Error cancelling upload: %s", exc)
            return {"success": False, "message": str(exc)}

    async def retry_upload(self, upload_id: str) -> Dict[str, Any]:
        """Retry a cancelled upload job (best-effort)."""

        workflow = self._ensure_workflow()
        if workflow is None:
            return {"success": False, "message": "Upload workflow not initialized"}

        try:
            from uploads.models import UploadStatus

            upload_manager = getattr(workflow, "manager", None)
            if upload_manager is None:
                return {"success": False, "message": "Retry method not available"}

            job = upload_manager.get_job(upload_id) if hasattr(upload_manager, "get_job") else None
            if job is None:
                return {"success": False, "message": "Upload not found"}

            if getattr(getattr(job, "status", None), "value", getattr(job, "status", None)) != UploadStatus.CANCELLED.value:
                return {"success": False, "message": "Only cancelled jobs can be retried"}

            with upload_manager.lock:
                job.status = UploadStatus.PENDING
                job.error_message = None
                job.error_category = None
                job.retry_count = 0

            upload_manager.job_queue.put(upload_id)
            ws_manager.publish_queue_update()
            return {"success": True, "message": f"Upload {upload_id} retry queued"}
        except Exception as exc:
            logger.error("Error retrying upload: %s", exc)
            return {"success": False, "message": str(exc)}
