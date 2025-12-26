"""Upload service - wrapper around existing UploadWorkflow."""

import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

logger = logging.getLogger("backend.upload_service")


class UploadService:
    """Service for upload queue management."""

    def __init__(self) -> None:
        self._workflow: Any = None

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
        except Exception as e:
            logger.warning(f"UploadWorkflow not available: {e}")
            self._workflow = None

        return self._workflow

    async def get_queue(self) -> List[Dict[str, Any]]:
        """Return current upload queue."""
        workflow = self._ensure_workflow()
        if workflow is None:
            return []

        try:
            # Workflow stores jobs internally; expose a safe representation
            jobs = getattr(workflow, "jobs", None)
            if not jobs:
                return []

            queue: List[Dict[str, Any]] = []
            for job_id, job in jobs.items() if isinstance(jobs, dict) else enumerate(jobs):
                queue.append({
                    "video_id": getattr(job, "video_id", str(job_id)),
                    "platform": getattr(job, "platform", "unknown"),
                    "status": getattr(job, "status", "pending"),
                    "scheduled_time": getattr(job, "scheduled_time", None),
                    "retry_count": getattr(job, "retry_count", 0),
                    "last_error": getattr(job, "last_error", None),
                })
            return queue
        except Exception as e:
            logger.error(f"Error getting upload queue: {e}")
            return []

    async def start_uploads(self, video_id: Optional[str] = None, platforms: Optional[List[str]] = None) -> Dict[str, Any]:
        """Start upload process."""
        workflow = self._ensure_workflow()
        if workflow is None:
            return {"success": False, "message": "Upload workflow not initialized"}

        try:
            # Attempt to start worker threads if available
            if hasattr(workflow, "start"):
                workflow.start()
                return {"success": True, "message": "Upload process started"}
            return {"success": False, "message": "Upload start method not available"}
        except Exception as e:
            logger.error(f"Error starting uploads: {e}")
            return {"success": False, "message": str(e)}

    async def cancel_upload(self, upload_id: str) -> Dict[str, Any]:
        """Cancel specific upload."""
        workflow = self._ensure_workflow()
        if workflow is None:
            return {"success": False, "message": "Upload workflow not initialized"}

        try:
            if hasattr(workflow, "cancel_job"):
                workflow.cancel_job(upload_id)
                return {"success": True, "message": f"Upload {upload_id} cancelled"}
            return {"success": False, "message": "Cancel method not available"}
        except Exception as e:
            logger.error(f"Error cancelling upload: {e}")
            return {"success": False, "message": str(e)}

    async def retry_upload(self, upload_id: str) -> Dict[str, Any]:
        """Retry failed upload."""
        workflow = self._ensure_workflow()
        if workflow is None:
            return {"success": False, "message": "Upload workflow not initialized"}

        try:
            if hasattr(workflow, "retry_job"):
                workflow.retry_job(upload_id)
                return {"success": True, "message": f"Upload {upload_id} retry queued"}
            return {"success": False, "message": "Retry method not available"}
        except Exception as e:
            logger.error(f"Error retrying upload: {e}")
            return {"success": False, "message": str(e)}
