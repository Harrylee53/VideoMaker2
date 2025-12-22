"""
Upload manager for coordinating multi-platform video uploads.
"""

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any
from queue import Queue, Empty
from threading import Thread, Lock

from uploads.models import UploadJob, UploadStatus, UploadEvent, ErrorCategory
from uploads.exceptions import UploadException
from uploads.youtube import YouTubeAdapter
from uploads.tiktok import TikTokAdapter
from uploads.instagram import InstagramAdapter
from uploads.facebook import FacebookAdapter


class UploadManager:
    """
    Manages video uploads across multiple platforms.
    
    Features:
    - Queue-based job management
    - Multi-threaded uploads
    - Status tracking and history
    - Event emission for UI/CLI updates
    - Persistent job storage
    """
    
    ADAPTERS = {
        "youtube": YouTubeAdapter,
        "tiktok": TikTokAdapter,
        "instagram": InstagramAdapter,
        "facebook": FacebookAdapter
    }
    
    def __init__(self, config: Dict[str, Any], storage_path: str = "data/upload_history.json"):
        """
        Initialize upload manager.
        
        Args:
            config: Upload configuration (from UploadConfig)
            storage_path: Path to store upload history
        """
        self.config = config
        self.storage_path = Path(storage_path)
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Job management
        self.jobs: Dict[str, UploadJob] = {}
        self.job_queue: Queue = Queue()
        self.lock = Lock()
        self.cancelled_jobs: set[str] = set()
        
        # Event callbacks
        self.event_callbacks: List[Callable] = []
        
        # Workers
        self.workers: List[Thread] = []
        self.running = False
        
        # Load history
        self._load_history()
    
    def add_event_callback(self, callback: Callable[[UploadEvent], None]):
        """
        Add event callback for upload events.
        
        Args:
            callback: Function to call on events
        """
        self.event_callbacks.append(callback)
    
    def _emit_event(self, event: UploadEvent):
        """Emit event to all registered callbacks."""
        for callback in self.event_callbacks:
            try:
                callback(event)
            except Exception:
                pass  # Don't let callback errors break the manager
    
    def create_job(self, platform: str, video_path: str, title: str, 
                  description: str, tags: Optional[List[str]] = None,
                  visibility: Optional[str] = None, 
                  metadata: Optional[Dict] = None) -> UploadJob:
        """
        Create a new upload job.
        
        Args:
            platform: Target platform (youtube, tiktok, instagram, facebook)
            video_path: Path to video file
            title: Video title
            description: Video description
            tags: Optional list of tags
            visibility: Optional visibility setting (uses platform default if not provided)
            metadata: Optional additional metadata
            
        Returns:
            Created UploadJob
            
        Raises:
            ValueError: If platform is not supported or not enabled
        """
        # Validate platform
        if platform not in self.ADAPTERS:
            raise ValueError(f"Unsupported platform: {platform}")
        
        platform_config = self.config.get(platform, {})
        if not platform_config.get("enabled", False):
            raise ValueError(f"Platform {platform} is not enabled in configuration")
        
        # Create job
        job_id = str(uuid.uuid4())
        
        # Use platform defaults if not specified
        if visibility is None:
            visibility = platform_config.get("visibility", "private")
        
        if tags is None:
            tags = []
        
        max_retries = platform_config.get("retry_limit", 3)
        
        job = UploadJob(
            job_id=job_id,
            platform=platform,
            video_path=video_path,
            title=title,
            description=description,
            tags=tags,
            visibility=visibility,
            metadata=metadata or {},
            max_retries=max_retries
        )
        
        with self.lock:
            self.jobs[job_id] = job
        
        return job
    
    def queue_job(self, job: UploadJob):
        """
        Add job to upload queue.
        
        Args:
            job: Upload job to queue
        """
        self.job_queue.put(job.job_id)
        self._emit_event(UploadEvent(
            event_type="job_queued",
            job_id=job.job_id,
            platform=job.platform,
            data={"position": self.job_queue.qsize()}
        ))
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a queued job and emit a cancellation event."""
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                return False
            job.status = UploadStatus.CANCELLED
            self.cancelled_jobs.add(job_id)
        self._emit_event(UploadEvent(
            event_type="job_cancelled",
            job_id=job_id,
            platform=job.platform,
        ))
        self._save_history()
        return True
    
    def clear_history(self):
        """Clear persisted job history and drain the queue."""
        with self.lock:
            self.jobs.clear()
            self.cancelled_jobs.clear()
        drained = True
        while drained:
            try:
                job_id = self.job_queue.get_nowait()
                self.job_queue.task_done()
            except Empty:
                drained = False
        if self.storage_path.exists():
            try:
                self.storage_path.unlink()
            except Exception:
                pass

    def reload_history(self, replace: bool = True) -> int:
        """Reload persisted upload history from disk.

        Args:
            replace: If True, replace the in-memory job list with the contents of the
                history file. If False, merge jobs from disk into the existing map.

        Returns:
            Number of jobs loaded from disk.
        """
        if not self.storage_path.exists():
            if replace:
                with self.lock:
                    self.jobs.clear()
            return 0

        try:
            with open(self.storage_path, "r") as f:
                data = json.load(f)

            loaded: Dict[str, UploadJob] = {}
            for job_data in data.get("jobs", []):
                job = self._job_from_dict(job_data)
                if job:
                    loaded[job.job_id] = job

            with self.lock:
                if replace:
                    self.jobs.clear()
                self.jobs.update(loaded)

            return len(loaded)

        except Exception:
            return 0

    def get_job(self, job_id: str) -> Optional[UploadJob]:
        """
        Get job by ID.
        
        Args:
            job_id: Job ID
            
        Returns:
            UploadJob or None if not found
        """
        with self.lock:
            return self.jobs.get(job_id)
    
    def get_all_jobs(self) -> List[UploadJob]:
        """
        Get all jobs.
        
        Returns:
            List of all UploadJob instances
        """
        with self.lock:
            return list(self.jobs.values())
    
    def get_jobs_by_status(self, status: UploadStatus) -> List[UploadJob]:
        """
        Get jobs by status.
        
        Args:
            status: Job status to filter by
            
        Returns:
            List of matching jobs
        """
        with self.lock:
            return [job for job in self.jobs.values() if job.status == status]
    
    def get_jobs_by_platform(self, platform: str) -> List[UploadJob]:
        """
        Get jobs by platform.
        
        Args:
            platform: Platform name
            
        Returns:
            List of matching jobs
        """
        with self.lock:
            return [job for job in self.jobs.values() if job.platform == platform]
    
    def start_workers(self, num_workers: int = 1):
        """
        Start worker threads to process upload queue.
        
        Args:
            num_workers: Number of worker threads
        """
        # Allow starting workers even if they were previously stopped
        # Clear any old worker references before starting new ones
        self.workers.clear()
        self.running = True
        
        for i in range(num_workers):
            worker = Thread(target=self._worker, name=f"UploadWorker-{i}", daemon=True)
            worker.start()
            self.workers.append(worker)
    
    def stop_workers(self):
        """Stop all worker threads (non-blocking)."""
        logger = logging.getLogger(__name__)
        logger.info("Stop signal received - halting upload workers")
        
        # Set flag to stop workers - they'll check this and exit gracefully
        self.running = False
        
        # Clear the job queue to prevent blocking on stale jobs
        # This ensures new jobs can be queued immediately after stopping
        cleared_count = 0
        while True:
            try:
                job_id = self.job_queue.get_nowait()
                self.job_queue.task_done()
                cleared_count += 1
                # Mark job as cancelled if it exists
                with self.lock:
                    job = self.jobs.get(job_id)
                    if job and job.status not in [UploadStatus.COMPLETED, UploadStatus.FAILED]:
                        job.status = UploadStatus.CANCELLED
                        self._emit_event(UploadEvent(
                            event_type="job_cancelled",
                            job_id=job_id,
                            platform=job.platform,
                            data={"reason": "Upload stopped by user"}
                        ))
            except Empty:
                break
        
        logger.info(f"Cleared {cleared_count} pending jobs from queue")
        
        # Don't block waiting for workers - they'll check the running flag and exit
        # Workers are daemon threads, so they'll be cleaned up automatically
        # We keep the worker list for reference but workers will exit on their own
        # This prevents UI freezing from blocking join() calls
        logger.info("Stop signal set - workers will exit on next check (non-blocking)")
    
    def _worker(self):
        """Worker thread that processes upload queue."""
        while self.running:
            try:
                job_id = self.job_queue.get(timeout=1)
            except Empty:
                continue
            except Exception:
                continue

            # Check if we should stop before processing
            if not self.running:
                # Mark task as done since we're not processing it
                self.job_queue.task_done()
                break

            try:
                with self.lock:
                    job = self.jobs.get(job_id)
                    cancelled = job_id in self.cancelled_jobs
                    if cancelled:
                        self.cancelled_jobs.discard(job_id)

                if not job or cancelled or job.status == UploadStatus.CANCELLED:
                    self.job_queue.task_done()
                    continue

                # Process job (will check running flag internally)
                self._process_job(job)

                # Save history after each job
                self._save_history()

            except Exception as e:
                # Worker should never crash; move on to next job
                logger = logging.getLogger(__name__)
                logger.error(f"Worker error processing job {job_id}: {e}")
                pass
            finally:
                # Ensure task_done is always called
                try:
                    self.job_queue.task_done()
                except Exception:
                    pass
    
    def _process_job(self, job: UploadJob):
        """
        Process a single upload job.
        
        Args:
            job: Job to process
        """
        try:
            # Check if we should stop before starting
            if not self.running:
                logger = logging.getLogger(__name__)
                logger.info(f"Stopping job {job.job_id} ({job.platform}) - stop signal received")
                job.status = UploadStatus.CANCELLED
                self._emit_event(UploadEvent(
                    event_type="job_cancelled",
                    job_id=job.job_id,
                    platform=job.platform,
                    data={"reason": "Upload stopped by user"}
                ))
                return
            
            # Get platform configuration
            platform_config = self.config.get(job.platform, {})
            
            # Create adapter with stop check callback
            adapter_class = self.ADAPTERS[job.platform]
            adapter = adapter_class(
                config=platform_config,
                event_callback=self._emit_event
            )
            # Pass stop check function to adapter
            adapter._should_stop = lambda: not self.running or job.status == UploadStatus.CANCELLED
            
            # Upload with retry
            result = adapter.upload_with_retry(job)
            
            # Check if we were stopped during upload
            if not self.running or job.status == UploadStatus.CANCELLED:
                job.status = UploadStatus.CANCELLED
                self._emit_event(UploadEvent(
                    event_type="job_cancelled",
                    job_id=job.job_id,
                    platform=job.platform,
                    data={"reason": "Upload stopped during processing"}
                ))
                return
            
            # Mark as completed
            job.mark_completed(
                platform_id=result["platform_id"],
                platform_url=result["platform_url"]
            )
            
            self._emit_event(UploadEvent(
                event_type="job_completed",
                job_id=job.job_id,
                platform=job.platform,
                data=result
            ))
            
        except UploadException as e:
            # Check if we were stopped
            if not self.running or job.status == UploadStatus.CANCELLED:
                job.status = UploadStatus.CANCELLED
                self._emit_event(UploadEvent(
                    event_type="job_cancelled",
                    job_id=job.job_id,
                    platform=job.platform,
                    data={"reason": "Upload stopped during error handling"}
                ))
                return
            
            # Mark as failed
            job.mark_failed(str(e), e.category)
            
            self._emit_event(UploadEvent(
                event_type="job_failed",
                job_id=job.job_id,
                platform=job.platform,
                data={
                    "error": str(e),
                    "category": e.category.value
                }
            ))
            
        except Exception as e:
            # Check if we were stopped
            if not self.running or job.status == UploadStatus.CANCELLED:
                job.status = UploadStatus.CANCELLED
                self._emit_event(UploadEvent(
                    event_type="job_cancelled",
                    job_id=job.job_id,
                    platform=job.platform,
                    data={"reason": "Upload stopped during exception"}
                ))
                return
            
            # Unexpected error
            job.mark_failed(str(e), ErrorCategory.UNKNOWN)
            
            self._emit_event(UploadEvent(
                event_type="job_failed",
                job_id=job.job_id,
                platform=job.platform,
                data={
                    "error": str(e),
                    "category": ErrorCategory.UNKNOWN.value
                }
            ))
    
    def upload_sync(self, job: UploadJob) -> bool:
        """
        Upload synchronously without using queue.
        
        Args:
            job: Job to upload
            
        Returns:
            True if successful, False otherwise
        """
        self._process_job(job)
        self._save_history()
        return job.status == UploadStatus.COMPLETED
    
    def _load_history(self):
        """Load upload history from disk."""
        if not self.storage_path.exists():
            return
        
        try:
            with open(self.storage_path, "r") as f:
                data = json.load(f)
            
            # Reconstruct jobs
            for job_data in data.get("jobs", []):
                job = self._job_from_dict(job_data)
                if job:
                    self.jobs[job.job_id] = job
                    
        except Exception:
            pass  # If history is corrupted, start fresh
    
    def _save_history(self):
        """Save upload history to disk."""
        try:
            data = {
                "last_updated": datetime.now().isoformat(),
                "jobs": [job.to_dict() for job in self.jobs.values()]
            }
            
            with open(self.storage_path, "w") as f:
                json.dump(data, f, indent=2)
                
        except Exception:
            pass  # Non-critical error
    
    def _job_from_dict(self, data: Dict) -> Optional[UploadJob]:
        """Reconstruct UploadJob from dictionary."""
        try:
            from uploads.models import UploadProgress
            
            job = UploadJob(
                job_id=data["job_id"],
                platform=data["platform"],
                video_path=data["video_path"],
                title=data["title"],
                description=data["description"],
                tags=data.get("tags", []),
                visibility=data.get("visibility", "private"),
                metadata=data.get("metadata", {}),
                max_retries=data.get("max_retries", 3)
            )
            
            job.status = UploadStatus(data["status"])
            job.retry_count = data.get("retry_count", 0)
            job.error_message = data.get("error_message")
            
            if data.get("error_category"):
                job.error_category = ErrorCategory(data["error_category"])
            
            # Restore progress
            progress_data = data.get("progress", {})
            job.progress.bytes_uploaded = progress_data.get("bytes_uploaded", 0)
            job.progress.bytes_total = progress_data.get("bytes_total", 0)
            job.progress.percentage = progress_data.get("percentage", 0)
            job.progress.status_message = progress_data.get("status_message", "")
            
            # Restore timestamps
            if data.get("created_at"):
                job.created_at = datetime.fromisoformat(data["created_at"])
            if data.get("updated_at"):
                job.updated_at = datetime.fromisoformat(data["updated_at"])
            if data.get("completed_at"):
                job.completed_at = datetime.fromisoformat(data["completed_at"])
            if data.get("schedule_time"):
                job.schedule_time = datetime.fromisoformat(data["schedule_time"])
            
            job.platform_id = data.get("platform_id")
            job.platform_url = data.get("platform_url")
            
            return job
            
        except Exception:
            return None
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get upload statistics.
        
        Returns:
            Dictionary with statistics
        """
        with self.lock:
            total = len(self.jobs)
            completed = len([j for j in self.jobs.values() if j.status == UploadStatus.COMPLETED])
            failed = len([j for j in self.jobs.values() if j.status == UploadStatus.FAILED])
            pending = len([j for j in self.jobs.values() if j.status == UploadStatus.PENDING])
            uploading = len([j for j in self.jobs.values() if j.status == UploadStatus.UPLOADING])
            
            by_platform = {}
            for platform in self.ADAPTERS.keys():
                platform_jobs = [j for j in self.jobs.values() if j.platform == platform]
                by_platform[platform] = {
                    "total": len(platform_jobs),
                    "completed": len([j for j in platform_jobs if j.status == UploadStatus.COMPLETED]),
                    "failed": len([j for j in platform_jobs if j.status == UploadStatus.FAILED])
                }
            
            return {
                "total_jobs": total,
                "completed": completed,
                "failed": failed,
                "pending": pending,
                "uploading": uploading,
                "by_platform": by_platform,
                "queue_size": self.job_queue.qsize()
            }
