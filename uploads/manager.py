"""
Upload manager for coordinating multi-platform video uploads.
"""

import json
import logging
import tempfile
import traceback
import uuid
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any
from queue import Queue, Empty
from threading import Thread, Lock, RLock

from uploads.models import UploadJob, UploadProgress, UploadStatus, UploadEvent, ErrorCategory
from uploads.exceptions import UploadException
from uploads.youtube import YouTubeAdapter
from uploads.tiktok import TikTokAdapter
from uploads.instagram import InstagramAdapter
from uploads.facebook import FacebookAdapter


class UploadManager:
    """Manages video uploads across multiple platforms.

    Active jobs and completed/failed history are persisted atomically so an
    interrupted queue can be resumed after a backend restart.

    Features:
    - Queue-based job management
    - Multi-threaded uploads
    - Event emission for UI/CLI updates
    - Persistent upload history (success/failed only)
    """

    ADAPTERS = {
        "youtube": YouTubeAdapter,
        "tiktok": TikTokAdapter,
        "instagram": InstagramAdapter,
        "facebook": FacebookAdapter,
    }

    def __init__(
        self,
        config: Dict[str, Any],
        storage_path: Optional[str] = None,
        credential_resolver: Optional[Callable[[str, Optional[str]], Dict[str, str]]] = None,
    ):
        """Initialize upload manager.

        Args:
            config: Upload configuration (from UploadConfig)
            storage_path: Path to persistent upload state. When omitted, use
                isolated temporary storage suitable for one-off/CLI operation.
        """
        from backend.utils.websocket_manager import manager as ws_manager
        self.ws_manager = ws_manager

        self.config = config
        self.credential_resolver = credential_resolver
        self._temporary_storage = None
        if storage_path is None:
            self._temporary_storage = tempfile.TemporaryDirectory(prefix="upload-manager-")
            storage_path = str(Path(self._temporary_storage.name) / "upload_history.json")
        self.storage_path = Path(storage_path)
        if self.storage_path.parent:
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)

        self.history_lock = RLock()  # Use RLock to allow reentrant access

        # Job management
        self.jobs: Dict[str, UploadJob] = {}
        self.job_queue: Queue = Queue()
        self.lock = Lock()
        self.cancelled_jobs: set[str] = set()
        self._scheduled_timers: Dict[str, threading.Timer] = {}

        # Event callbacks
        self.event_callbacks: List[Callable] = []

        # Workers
        self.workers: List[Thread] = []
        self.running = False

        # Logger for lifecycle debugging
        self.logger = logging.getLogger(__name__)
        self.logger.info("=== UploadManager Lifecycle Debug: Initialized ===")
        self.logger.info(f"Initial jobs dict: {len(self.jobs)} jobs")
        self.logger.info(f"Initial queue size: {self.job_queue.qsize()}")

        self._ensure_history_file()
        self._load_active_jobs()

    def add_event_callback(self, callback: Callable) -> None:
        """
        Add event callback for upload events.

        Args:
            callback: Function to call on events
        """
        self.event_callbacks.append(callback)

    def _emit_event(self, event):
        """Emit event to all registered callbacks."""
        for callback in self.event_callbacks[:]:  # Copy to avoid modification during iteration
            try:
                callback(event)
            except Exception:
                self.logger.debug("Callback failed", exc_info=True)

        # Broadcast to WebSocket clients
        try:
            self.ws_manager.publish_upload_event(event.to_dict())
        except Exception as e:
            self.logger.debug(f"WS broadcast failed for event {event.event_type}: {e}")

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
        
        self.logger.info("=== JOB CREATION DEBUG ===")
        self.logger.info(f"Creating new job: {job_id}")
        self.logger.info(f"  Platform: {platform}")
        self.logger.info(f"  Video path: {video_path}")
        self.logger.info(f"  Title: {title}")
        self.logger.info(f"  Visibility: {visibility}")
        self.logger.info(f"  Tags: {tags}")
        self.logger.info(f"  Max retries: {max_retries}")
        self.logger.info(f"  Current jobs dict size: {len(self.jobs)} jobs")
        self.logger.info(f"  Cancelled jobs set size: {len(self.cancelled_jobs)} jobs")
        self.logger.info(f"  Queue size: {self.job_queue.qsize()}")
        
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
            self.logger.info(f"Added job {job_id} to jobs dict - new size: {len(self.jobs)} jobs")
            self.logger.info(f"Job status after creation: {job.status.value}")
        
        self.save_state()
        return job
    
    def queue_job(self, job: UploadJob):
        """
        Add job to upload queue.
        
        Args:
            job: Upload job to queue
        """
        self.logger.info("=== JOB QUEUE DEBUG ===")
        self.logger.info(f"Queueing job: {job.job_id}")
        self.logger.info(f"  Platform: {job.platform}")
        self.logger.info(f"  Current job status: {job.status.value}")
        self.logger.info(f"  Queue size before queuing: {self.job_queue.qsize()}")
        
        self._enqueue_when_due(job)
        
        self.logger.info(f"Queue size after queuing: {self.job_queue.qsize()}")
        self.logger.info(f"Jobs dict size: {len(self.jobs)} jobs")
        self.logger.info(f"Cancelled jobs set size: {len(self.cancelled_jobs)} jobs")
        
        self._emit_event(UploadEvent(
            event_type="job_queued",
            job_id=job.job_id,
            platform=job.platform,
            data={"position": self.job_queue.qsize()}
        ))
        self.save_state()

    @staticmethod
    def _seconds_until(schedule_time: Optional[datetime]) -> float:
        if schedule_time is None:
            return 0.0
        target = schedule_time
        if target.tzinfo is None:
            target = target.replace(tzinfo=timezone.utc)
        return (target.astimezone(timezone.utc) - datetime.now(timezone.utc)).total_seconds()

    def _enqueue_when_due(self, job: UploadJob) -> None:
        """Dispatch immediately or retain locally until a future schedule.

        YouTube supports a remote ``publishAt`` value, so a scheduled video is
        uploaded early as private and YouTube owns the release timer. Other
        adapters remain local until their scheduled time.
        """
        delay = self._seconds_until(job.schedule_time)
        previous = self._scheduled_timers.pop(job.job_id, None)
        if previous:
            previous.cancel()
        # YouTube accepts status.publishAt during upload. Upload it now as
        # private so a stopped desktop process cannot miss the release time.
        if delay <= 0 or (job.platform == "youtube" and job.schedule_time is not None):
            self.job_queue.put(job.job_id)
            return

        def enqueue() -> None:
            self._scheduled_timers.pop(job.job_id, None)
            with self.lock:
                current = self.jobs.get(job.job_id)
                cancelled = job.job_id in self.cancelled_jobs
            if current and not cancelled and current.status == UploadStatus.PENDING:
                self.job_queue.put(job.job_id)
                self._emit_event(UploadEvent(
                    event_type="job_due",
                    job_id=job.job_id,
                    platform=job.platform,
                ))

        timer = threading.Timer(delay, enqueue)
        timer.daemon = True
        self._scheduled_timers[job.job_id] = timer
        timer.start()
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a queued job and emit a cancellation event."""
        self.logger.info("=== JOB CANCELLATION DEBUG ===")
        self.logger.info(f"Cancelling job: {job_id}")
        self.logger.info(f"  Jobs dict size before cancellation: {len(self.jobs)} jobs")
        self.logger.info(f"  Cancelled jobs set size before: {len(self.cancelled_jobs)} jobs")
        self.logger.info(f"  Queue size before cancellation: {self.job_queue.qsize()}")
        
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                self.logger.warning(f"Job {job_id} not found in jobs dict for cancellation")
                return False
            
            self.logger.info(f"Found job {job_id} for cancellation:")
            self.logger.info(f"  Platform: {job.platform}")
            self.logger.info(f"  Status before cancellation: {job.status.value}")
            self.logger.info(f"  Title: {job.title}")
            
            job.status = UploadStatus.CANCELLED
            self.cancelled_jobs.add(job_id)
            timer = self._scheduled_timers.pop(job_id, None)
            if timer:
                timer.cancel()
            
            self.logger.info(f"Job {job_id} status changed to CANCELLED")
            self.logger.info(f"Cancelled jobs set size after: {len(self.cancelled_jobs)} jobs")
            self.logger.info(f"Jobs dict size after: {len(self.jobs)} jobs (job not removed from dict)")
        
        self._emit_event(UploadEvent(
            event_type="job_cancelled",
            job_id=job_id,
            platform=job.platform,
        ))
        self.save_state()

        self.logger.info(f"Cancellation complete for job {job_id}")
        return True

    def remove_job(self, job_id: str) -> bool:
        """Permanently remove a job from the current session.

        This is used by the GUI when a user removes an item from the session queue.
        The job is removed from the jobs dict and purged from the pending queue.
        Removed jobs are *not* written to history.

        Args:
            job_id: Upload job id

        Returns:
            True if a job was removed, False otherwise.
        """
        if not job_id:
            return False

        timer = self._scheduled_timers.pop(job_id, None)
        if timer:
            timer.cancel()

        with self.lock:
            job = self.jobs.get(job_id)
            if job:
                job.status = UploadStatus.CANCELLED
                self.cancelled_jobs.add(job_id)

        removed_from_queue = self._purge_job_from_queue(job_id)

        removed_from_jobs = False
        with self.lock:
            if job_id in self.jobs:
                self.jobs.pop(job_id, None)
                self.cancelled_jobs.discard(job_id)
                removed_from_jobs = True

        if removed_from_jobs or removed_from_queue:
            self.save_state()
            self.logger.info(f"Removed job {job_id} from session (queue_removed={removed_from_queue})")
            return True
        return False

    def _purge_job_from_queue(self, job_id: str) -> int:
        """Remove all occurrences of a job id from the pending queue.

        Returns:
            Number of queue entries removed.
        """
        if not job_id:
            return 0

        removed = 0
        try:
            with self.job_queue.mutex:
                original = list(self.job_queue.queue)
                if not original:
                    return 0
                filtered = [item for item in original if item != job_id]
                removed = len(original) - len(filtered)
                if removed:
                    self.job_queue.queue.clear()
                    self.job_queue.queue.extend(filtered)
                    # Keep join() from hanging by decrementing unfinished_tasks.
                    self.job_queue.unfinished_tasks = max(0, self.job_queue.unfinished_tasks - removed)
                    self.job_queue.all_tasks_done.notify_all()
                    self.job_queue.not_full.notify_all()
        except Exception:
            return 0

        return removed

    def _remove_session_job(self, job_id: str):
        """Remove a job from the in-memory session map."""
        if not job_id:
            return
        with self.lock:
            self.jobs.pop(job_id, None)
            self.cancelled_jobs.discard(job_id)

    def clear_history(self):
        """Clear persisted history and the current in-memory queue."""
        self.logger.info("=== CLEAR HISTORY DEBUG ===")
        self.logger.info("Clearing persistent upload history")

        for timer in self._scheduled_timers.values():
            timer.cancel()
        self._scheduled_timers.clear()
        with self.lock:
            self.jobs.clear()
            self.cancelled_jobs.clear()
            with self.job_queue.mutex:
                self.job_queue.queue.clear()
                self.job_queue.unfinished_tasks = 0
                self.job_queue.all_tasks_done.notify_all()
                self.job_queue.not_full.notify_all()

        with self.history_lock:
            try:
                if self.storage_path.exists():
                    self.storage_path.unlink()
            except Exception as exc:  # pylint: disable=broad-except
                self.logger.warning(f"Failed to clear history file {self.storage_path}: {exc}")

    def reload_history(self, replace: bool = True) -> int:
        """Reload persisted upload history entries from disk.

        Args:
            replace: Deprecated (kept for backward compatibility).

        Returns:
            Number of history entries loaded from disk.
        """
        _ = replace
        return len(self.get_history_entries())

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
    
    def reset_cancelled_jobs(self) -> int:
        """
        Reset all cancelled jobs to pending and re-queue them.
        
        Returns:
            Number of jobs that were reset
        """
        reset_count = 0
        skipped_count = 0
        
        with self.lock:
            # Find all cancelled jobs
            cancelled_jobs = []
            for job_id, job in self.jobs.items():
                if job.status == UploadStatus.CANCELLED:
                    cancelled_jobs.append((job_id, job))
            
            self.logger.info(f"Found {len(cancelled_jobs)} cancelled jobs to reset")
            
            # Reset each cancelled job
            for job_id, job in cancelled_jobs:
                self.logger.info(f"Evaluating job {job_id} for reset:")
                self.logger.info(f"  Platform: {job.platform}")
                self.logger.info(f"  Title: {job.title}")
                self.logger.info(f"  Video path: {job.video_path}")
                self.logger.info(f"  Status before: {job.status.value}")
                self.logger.info(f"  Error message (if any): {job.error_message}")
                self.logger.info(f"  Retry count: {job.retry_count}")
                
                # Validate that video file still exists before resetting
                if not Path(job.video_path).exists():
                    self.logger.warning(f"  SKIPPING: Video file does not exist: {job.video_path}")
                    skipped_count += 1
                    continue
                
                # Reset job state completely
                job.status = UploadStatus.PENDING
                job.error_message = None
                job.error_category = None
                job.retry_count = 0
                # Reset progress - use the job's progress object if it exists
                if hasattr(job, 'progress') and job.progress:
                    job.progress.percentage = 0.0
                    job.progress.message = ""
                else:
                    # Create a basic progress object if it doesn't exist
                    job.progress = type('Progress', (), {'percentage': 0.0, 'message': ''})()
                
                # Remove from cancelled set
                if job_id in self.cancelled_jobs:
                    self.cancelled_jobs.remove(job_id)
                
                # Re-add to queue
                self.job_queue.put(job_id)
                reset_count += 1
                
                self.logger.info(f"  Status after: {job.status.value}")
                self.logger.info(f"  Error cleared: yes")
                self.logger.info(f"  Retry count reset: yes")
                self.logger.info(f"  Progress reset: yes")
                self.logger.info(f"  Re-queued: yes")
        
        self.logger.info(f"Reset {reset_count} cancelled jobs to pending")
        if skipped_count > 0:
            self.logger.info(f"Skipped {skipped_count} jobs due to missing video files")
        self.logger.info(f"  Queue size after reset: {self.job_queue.qsize()}")
        self.logger.info(f"  Cancelled jobs set size after: {len(self.cancelled_jobs)} jobs")
        self.logger.info("=== RESET CANCELLED JOBS COMPLETE ===")
        
        return reset_count

    def start_workers(self, num_workers: int = 1):
        """
        Start worker threads to process upload queue.
        
        Args:
            num_workers: Number of worker threads
        """
        self.logger.info("=== START WORKERS DEBUG ===")
        self.logger.info(f"Starting {num_workers} upload worker(s)")
        self.logger.info(f"  Current workers count: {len(self.workers)}")
        self.logger.info(f"  Running flag before start: {self.running}")
        self.logger.info(f"  Jobs dict size: {len(self.jobs)} jobs")
        self.logger.info(f"  Cancelled jobs set size: {len(self.cancelled_jobs)} jobs")
        self.logger.info(f"  Queue size: {self.job_queue.qsize()}")
        
        # Reset cancelled jobs to pending and re-queue them
        reset_count = self.reset_cancelled_jobs()
        if reset_count > 0:
            self.logger.info(f"Reset {reset_count} cancelled jobs to pending and re-queued them")
        
        # Allow starting workers even if they were previously stopped
        # Clear any old worker references before starting new ones
        self.logger.info("Clearing old worker references")
        self.workers.clear()
        self.running = True
        
        self.logger.info(f"Starting new workers - running flag set to: {self.running}")
        
        for i in range(num_workers):
            worker = Thread(target=self._worker, name=f"UploadWorker-{i}", daemon=True)
            worker.start()
            self.workers.append(worker)
            self.logger.info(f"Started worker {i}: {worker.name}")
        
        self.logger.info(f"=== START WORKERS COMPLETE ===")
        self.logger.info(f"All {num_workers} worker(s) started successfully")
        self.logger.info(f"  Final workers count: {len(self.workers)}")
        self.logger.info(f"  Final running flag: {self.running}")
        self.logger.info(f"  Queue size after start: {self.job_queue.qsize()}")
    
    def stop_workers(self):
        """Stop all worker threads (non-blocking)."""
        self.logger.info("=== STOP WORKERS DEBUG ===")
        self.logger.info(f"Stop signal received - halting upload workers")
        self.logger.info(f"  Current workers count: {len(self.workers)}")
        self.logger.info(f"  Running flag before stop: {self.running}")
        self.logger.info(f"  Jobs dict size: {len(self.jobs)} jobs")
        self.logger.info(f"  Cancelled jobs set size: {len(self.cancelled_jobs)} jobs")
        self.logger.info(f"  Queue size before clearing: {self.job_queue.qsize()}")
        
        # Set flag to stop workers - they'll check this and exit gracefully
        self.running = False
        self.logger.info(f"Running flag set to: {self.running}")
        
        # Clear the job queue to prevent blocking on stale jobs
        # This ensures new jobs can be queued immediately after stopping
        cleared_count = 0
        cancelled_jobs_during_stop = []
        while True:
            try:
                job_id = self.job_queue.get_nowait()
                self.job_queue.task_done()
                cleared_count += 1
                self.logger.info(f"Cleared job {job_id} from queue during stop")
                
                # Mark job as cancelled if it exists
                with self.lock:
                    job = self.jobs.get(job_id)
                    if job and job.status not in [UploadStatus.COMPLETED, UploadStatus.FAILED]:
                        old_status = job.status
                        job.status = UploadStatus.CANCELLED
                        self.cancelled_jobs.add(job_id)
                        cancelled_jobs_during_stop.append((job_id, old_status.value))
                        self.logger.info(f"Marked job {job_id} as CANCELLED during stop (was: {old_status.value})")
                        self._emit_event(UploadEvent(
                            event_type="job_cancelled",
                            job_id=job_id,
                            platform=job.platform,
                            data={"reason": "Upload stopped by user"}
                        ))
            except Empty:
                break
        
        self.logger.info(f"Cleared {cleared_count} pending jobs from queue")
        if cancelled_jobs_during_stop:
            self.logger.info(f"Cancelled {len(cancelled_jobs_during_stop)} jobs during stop:")
            for job_id, old_status in cancelled_jobs_during_stop:
                self.logger.info(f"  {job_id}: {old_status} -> CANCELLED")
        
        # Log final state
        self.logger.info(f"Jobs dict size after stop: {len(self.jobs)} jobs")
        self.logger.info(f"Cancelled jobs set size after stop: {len(self.cancelled_jobs)} jobs")
        self.logger.info(f"Queue size after stop: {self.job_queue.qsize()}")
        
        # Don't block waiting for workers - they'll check the running flag and exit
        # Workers are daemon threads, so they'll be cleaned up automatically
        # We keep the worker list for reference but workers will exit on their own
        # This prevents UI freezing from blocking join() calls
        self.logger.info("Stop signal set - workers will exit on next check (non-blocking)")
        self.logger.info("=== STOP WORKERS COMPLETE ===")
    
    def _worker(self):
        """Worker thread that processes upload queue."""
        worker_name = threading.current_thread().name
        self.logger.info(f"Worker {worker_name} starting")
        self.logger.info(f"  Worker running flag check: {self.running}")
        self.logger.info(f"  Jobs dict size: {len(self.jobs)} jobs")
        self.logger.info(f"  Cancelled jobs set size: {len(self.cancelled_jobs)} jobs")
        self.logger.info(f"  Queue size: {self.job_queue.qsize()}")
        
        while self.running:
            try:
                job_id = self.job_queue.get(timeout=1)
                self.logger.info(f"Worker {worker_name}: Got job {job_id} from queue")
                self.logger.info(f"  Queue size after getting job: {self.job_queue.qsize()}")
                self.logger.info(f"  Running flag check after getting job: {self.running}")
                
                # Log current job state when pulled from queue
                with self.lock:
                    current_job = self.jobs.get(job_id)
                    if current_job:
                        self.logger.info(f"  Job state when pulled from queue:")
                        self.logger.info(f"    - Job ID: {current_job.job_id}")
                        self.logger.info(f"    - Platform: {current_job.platform}")
                        self.logger.info(f"    - Status: {current_job.status.value}")
                        self.logger.info(f"    - Title: {current_job.title}")
                        self.logger.info(f"    - Video path: {current_job.video_path}")
                        self.logger.info(f"    - Error message: {current_job.error_message}")
                        self.logger.info(f"    - Error category: {current_job.error_category}")
                        self.logger.info(f"    - Retry count: {current_job.retry_count}")
                        self.logger.info(f"    - Max retries: {current_job.max_retries}")
                        self.logger.info(f"    - In cancelled set: {job_id in self.cancelled_jobs}")
                    else:
                        self.logger.warning(f"  WARNING: Job {job_id} not found in jobs dict")
            except Empty:
                continue
            except Exception as e:
                self.logger.error(f"Worker {worker_name}: Exception getting job from queue: {e}")
                continue

            # Check if we should stop before processing
            if not self.running:
                self.logger.info(f"Worker {worker_name}: Stopping - running flag is False")
                # Mark task as done since we're not processing it
                self.job_queue.task_done()
                self.logger.info(f"Worker {worker_name}: Task done marked for cancelled job {job_id}")
                break

            try:
                with self.lock:
                    job = self.jobs.get(job_id)
                    cancelled = job_id in self.cancelled_jobs
                    if cancelled:
                        self.cancelled_jobs.discard(job_id)
                        self.logger.info(f"Worker {worker_name}: Found job {job_id} in cancelled set, removed from cancelled set")

                if not job:
                    self.logger.warning(f"Worker {worker_name}: Job {job_id} not found in jobs dict")
                    self.job_queue.task_done()
                    continue

                if cancelled or job.status == UploadStatus.CANCELLED:
                    self.logger.info(f"Worker {worker_name}: Skipping job {job_id} - cancelled status")
                    self.job_queue.task_done()
                    continue

                self.logger.info(f"Worker {worker_name}: Processing job {job_id}")
                self.logger.info(f"  Job details: platform={job.platform}, title={job.title}, status={job.status.value}")
                
                # Process job (will check running flag internally)
                self._process_job(job)

            except Exception as e:
                self.logger.error(f"Worker {worker_name}: Error processing job {job_id}: {e}")
                self.logger.error(traceback.format_exc())
            finally:
                # Ensure task_done is always called
                try:
                    self.job_queue.task_done()
                    self.logger.info(f"Worker {worker_name}: Task done marked for job {job_id}")
                except Exception:
                    self.logger.error(f"Worker {worker_name}: Error marking task done for job {job_id}")
                    pass
        
        self.logger.info(f"Worker {worker_name} exiting gracefully")
        self.logger.info(f"  Final running flag: {self.running}")
        self.logger.info(f"  Final queue size: {self.job_queue.qsize()}")
        self.logger.info(f"  Final cancelled jobs set size: {len(self.cancelled_jobs)} jobs")
    
    def _process_job(self, job: UploadJob):
        """
        Process a single upload job.
        
        Args:
            job: Job to process
        """
        self.logger.info(f"=== PROCESS JOB DEBUG ===")
        self.logger.info(f"Processing job: {job.job_id}")
        self.logger.info(f"  Platform: {job.platform}")
        self.logger.info(f"  Title: {job.title}")
        self.logger.info(f"  Current status: {job.status.value}")
        self.logger.info(f"  Video path: {job.video_path}")
        self.logger.info(f"  Error message: {job.error_message}")
        self.logger.info(f"  Error category: {job.error_category}")
        self.logger.info(f"  Retry count: {job.retry_count}")
        self.logger.info(f"  Max retries: {job.max_retries}")
        self.logger.info(f"  Running flag: {self.running}")
        self.logger.info(f"  Job exists in jobs dict: {job.job_id in self.jobs}")
        
        try:
            # Check if we should stop before starting
            if not self.running:
                self.logger.info(f"Stopping job {job.job_id} ({job.platform}) - stop signal received")
                job.status = UploadStatus.CANCELLED
                self._emit_event(UploadEvent(
                    event_type="job_cancelled",
                    job_id=job.job_id,
                    platform=job.platform,
                    data={"reason": "Upload stopped by user"}
                ))
                return
            
            # Get platform configuration
            platform_config = dict(self.config.get(job.platform, {}))
            if self.credential_resolver is not None:
                account_id = job.metadata.get("account_id")
                account_credentials = self.credential_resolver(job.platform, account_id)
                if not account_credentials:
                    raise ValueError(f"No credentials available for {job.platform} account")
                platform_config.update(account_credentials)
            
            # Create adapter with stop check callback
            # Resolve from the platform module at execution time. Besides
            # making adapters replaceable in tests, this avoids stale class
            # references when an integration reloads an adapter.
            if job.platform == "youtube":
                from uploads.youtube import YouTubeAdapter as adapter_class
            elif job.platform == "tiktok":
                from uploads.tiktok import TikTokAdapter as adapter_class
            elif job.platform == "instagram":
                from uploads.instagram import InstagramAdapter as adapter_class
            elif job.platform == "facebook":
                from uploads.facebook import FacebookAdapter as adapter_class
            else:
                raise ValueError(f"Unsupported platform: {job.platform}")
            adapter = adapter_class(
                config=platform_config,
                event_callback=self._emit_event
            )
            # Pass stop check function to adapter
            adapter._should_stop = lambda: not self.running or job.status == UploadStatus.CANCELLED
            
            # Upload with retry
            self.logger.info(f"Starting upload for job {job.job_id}")
            result = adapter.upload_with_retry(job)
            
            # Check if we were stopped during upload
            if not self.running or job.status == UploadStatus.CANCELLED:
                self.logger.info(f"Job {job.job_id} was stopped during upload processing")
                job.status = UploadStatus.CANCELLED
                self._emit_event(UploadEvent(
                    event_type="job_cancelled",
                    job_id=job.job_id,
                    platform=job.platform,
                    data={"reason": "Upload stopped during processing"}
                ))
                return
            
            # Mark as completed
            self.logger.info(f"Job {job.job_id} completed successfully")
            job.mark_completed(
                platform_id=result["platform_id"],
                platform_url=result["platform_url"],
            )

            history_entry = self.append_history_entry(self._build_history_entry_for_job(job))
            event_data = dict(result or {})
            event_data["job"] = job.to_dict()
            event_data["history_entry"] = history_entry

            self._emit_event(UploadEvent(
                event_type="job_completed",
                job_id=job.job_id,
                platform=job.platform,
                data=event_data,
            ))

            self._remove_session_job(job.job_id)
            
        except UploadException as e:
            # Check if we were stopped
            if not self.running or job.status == UploadStatus.CANCELLED:
                self.logger.info(f"Job {job.job_id} was stopped during error handling")
                job.status = UploadStatus.CANCELLED
                self._emit_event(UploadEvent(
                    event_type="job_cancelled",
                    job_id=job.job_id,
                    platform=job.platform,
                    data={"reason": "Upload stopped during error handling"}
                ))
                return
            
            self.logger.error(f"Job {job.job_id} failed with UploadException: {e}")
            self.logger.error(f"  Error details: {str(e)}")
            self.logger.error(f"  Error category: {e.category.value}")
            self.logger.error(f"  Job state: id={job.job_id}, platform={job.platform}, status={job.status.value}")
            self.logger.error(f"  Video path: {job.video_path}")
            job.mark_failed(str(e), e.category)

            history_entry = self.append_history_entry(self._build_history_entry_for_job(job))
            event_data = {
                "error": str(e),
                "category": e.category.value,
                "full_error": repr(e),
                "job_status_before_failure": job.status.value if job else "unknown",
                "job": job.to_dict(),
                "history_entry": history_entry,
            }

            self._emit_event(UploadEvent(
                event_type="job_failed",
                job_id=job.job_id,
                platform=job.platform,
                data=event_data,
            ))

            self._remove_session_job(job.job_id)
            
        except Exception as e:
            # Check if we were stopped
            if not self.running or job.status == UploadStatus.CANCELLED:
                self.logger.info(f"Job {job.job_id} was stopped during exception handling")
                job.status = UploadStatus.CANCELLED
                self._emit_event(UploadEvent(
                    event_type="job_cancelled",
                    job_id=job.job_id,
                    platform=job.platform,
                    data={"reason": "Upload stopped during exception"}
                ))
                return
            
            # Unexpected error
            self.logger.error(f"Job {job.job_id} failed with unexpected error: {e}")
            self.logger.error(f"  Error details: {str(e)}")
            self.logger.error(f"  Error type: {type(e).__name__}")
            self.logger.error(f"  Job state: id={job.job_id}, platform={job.platform}, status={job.status.value}")
            self.logger.error(f"  Video path: {job.video_path}")
            self.logger.exception(f"Full traceback for job {job.job_id}:")
            job.mark_failed(str(e), ErrorCategory.UNKNOWN)

            history_entry = self.append_history_entry(self._build_history_entry_for_job(job))
            event_data = {
                "error": str(e),
                "category": ErrorCategory.UNKNOWN.value,
                "full_error": repr(e),
                "error_type": type(e).__name__,
                "job_status_before_failure": job.status.value if job else "unknown",
                "job": job.to_dict(),
                "history_entry": history_entry,
            }

            self._emit_event(UploadEvent(
                event_type="job_failed",
                job_id=job.job_id,
                platform=job.platform,
                data=event_data,
            ))

            self._remove_session_job(job.job_id)
        
        self.logger.info(f"=== PROCESS JOB COMPLETE ===")
        self.logger.info(f"Job {job.job_id} final status: {job.status.value}")
    
    def upload_sync(self, job: UploadJob) -> bool:
        """Upload synchronously without using the worker queue."""
        was_running = self.running
        self.running = True
        try:
            self._process_job(job)
        finally:
            self.running = was_running
        return job.status == UploadStatus.COMPLETED

    def _ensure_history_file(self):
        """Create an empty history file if it does not exist."""
        with self.history_lock:
            if self.storage_path.exists():
                return
            payload = {
                "version": 2,
                "last_updated": datetime.now().isoformat(),
                "entries": [],
                "jobs": [],
            }
            self._write_history_payload(payload)

    def _read_history_payload(self) -> Dict[str, Any]:
        """Read the history JSON file, returning a normalized payload."""
        payload = {
            "version": 2,
            "last_updated": datetime.now().isoformat(),
            "entries": [],
            "jobs": [],
        }

        if not self.storage_path.exists():
            return payload

        try:
            with open(self.storage_path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                payload.update(
                    {
                        key: value
                        for key, value in data.items()
                        if key in {"version", "last_updated", "entries", "jobs"}
                    }
                )
            if not isinstance(payload.get("entries"), list):
                payload["entries"] = []
            if not isinstance(payload.get("jobs"), list):
                payload["jobs"] = []
        except Exception:
            return payload

        return payload

    def _write_history_payload(self, payload: Dict[str, Any]):
        """Persist history payload atomically."""
        tmp_path = self.storage_path.with_suffix(self.storage_path.suffix + ".tmp")
        backup_path = self.storage_path.with_suffix(self.storage_path.suffix + ".backup")

        payload = dict(payload or {})
        payload.setdefault("version", 1)
        payload["last_updated"] = datetime.now().isoformat()
        payload.setdefault("entries", [])
        payload.setdefault("jobs", [])

        try:
            if self.storage_path.exists():
                try:
                    backup_path.write_text(self.storage_path.read_text(encoding="utf-8"), encoding="utf-8")
                except Exception:
                    pass

            tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            tmp_path.replace(self.storage_path)
        finally:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except Exception:
                pass

    @staticmethod
    def _parse_datetime(value: Optional[str]) -> Optional[datetime]:
        """Parse a persisted ISO datetime value."""
        if not value:
            return None
        try:
            return datetime.fromisoformat(value)
        except (TypeError, ValueError):
            return None

    def _deserialize_job(self, data: Dict[str, Any]) -> Optional[UploadJob]:
        """Restore one validated upload job from the state file."""
        try:
            status = UploadStatus(data.get("status", UploadStatus.PENDING.value))
            if status in {
                UploadStatus.AUTHENTICATING,
                UploadStatus.PREPARING,
                UploadStatus.UPLOADING,
                UploadStatus.PROCESSING,
                UploadStatus.RETRYING,
            }:
                status = UploadStatus.PENDING
            error_category = data.get("error_category")
            progress_data = data.get("progress") or {}
            return UploadJob(
                job_id=str(data["job_id"]),
                platform=str(data["platform"]),
                video_path=str(data["video_path"]),
                title=str(data.get("title", "")),
                description=str(data.get("description", "")),
                tags=list(data.get("tags") or []),
                visibility=str(data.get("visibility", "private")),
                schedule_time=self._parse_datetime(data.get("schedule_time")),
                metadata=dict(data.get("metadata") or {}),
                status=status,
                progress=UploadProgress(
                    bytes_uploaded=int(progress_data.get("bytes_uploaded", 0)),
                    bytes_total=int(progress_data.get("bytes_total", 0)),
                    percentage=float(progress_data.get("percentage", 0.0)),
                    status_message=str(progress_data.get("status_message", "")),
                ),
                error_message=data.get("error_message"),
                error_category=ErrorCategory(error_category) if error_category else None,
                retry_count=int(data.get("retry_count", 0)),
                max_retries=int(data.get("max_retries", 3)),
                created_at=self._parse_datetime(data.get("created_at")) or datetime.now(),
                updated_at=self._parse_datetime(data.get("updated_at")) or datetime.now(),
                completed_at=self._parse_datetime(data.get("completed_at")),
                platform_id=data.get("platform_id"),
                platform_url=data.get("platform_url"),
            )
        except (KeyError, TypeError, ValueError):
            self.logger.warning("Ignoring an invalid persisted upload job", exc_info=True)
            return None

    def _load_active_jobs(self) -> None:
        """Load active and cancelled jobs, re-queueing interrupted work."""
        payload = self._read_history_payload()
        for raw_job in payload.get("jobs", []):
            if not isinstance(raw_job, dict):
                continue
            job = self._deserialize_job(raw_job)
            if job is None:
                continue
            self.jobs[job.job_id] = job
            if job.status in {UploadStatus.COMPLETED, UploadStatus.FAILED}:
                continue
            if job.status == UploadStatus.CANCELLED:
                self.cancelled_jobs.add(job.job_id)
            else:
                job.status = UploadStatus.PENDING
                self._enqueue_when_due(job)

    def save_state(self) -> None:
        """Persist current jobs alongside upload history using an atomic replace."""
        with self.lock:
            jobs = [job.to_dict() for job in self.jobs.values()]
        with self.history_lock:
            payload = self._read_history_payload()
            payload["version"] = 2
            payload["jobs"] = jobs
            self._write_history_payload(payload)

    def _save_history(self) -> None:
        """Backward-compatible alias for persisting the complete job state."""
        self.save_state()

    def get_history_entries(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Return persisted upload history entries."""
        with self.history_lock:
            payload = self._read_history_payload()
        entries = list(payload.get("entries", []))
        if limit is not None:
            return entries[-limit:]
        return entries

    def append_history_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        """Append an entry to the history file."""
        with self.history_lock:
            payload = self._read_history_payload()
            entries = payload.setdefault("entries", [])
            entries.append(entry)
            self._write_history_payload(payload)
        return entry

    def _build_history_entry_for_job(self, job: UploadJob) -> Dict[str, Any]:
        """Convert an UploadJob into a persisted history entry."""
        scheduled_time = None
        if getattr(job, "schedule_time", None):
            scheduled_time = job.schedule_time.isoformat()
        else:
            scheduled_time = (job.metadata or {}).get("scheduled_for")

        completed_time = None
        if getattr(job, "completed_at", None):
            completed_time = job.completed_at.isoformat()
        elif getattr(job, "updated_at", None):
            completed_time = job.updated_at.isoformat()

        status = "success" if job.status == UploadStatus.COMPLETED else "failed"

        return {
            "id": job.job_id,
            "video_name": Path(job.video_path).name if getattr(job, "video_path", None) else "",
            "platform": job.platform,
            "scheduled_time": scheduled_time,
            "completed_time": completed_time,
            "status": status,
            "platform_url": getattr(job, "platform_url", None),
            "error": getattr(job, "error_message", None),
        }
    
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
    
    def debug_state(self) -> Dict[str, Any]:
        """
        Get comprehensive debug state of the upload manager.
        
        Returns:
            Dictionary with detailed state information for debugging
        """
        self.logger.info("=== UPLOAD MANAGER STATE DEBUG ===")
        
        with self.lock:
            # Get all jobs with their status
            job_details = []
            for job_id, job in self.jobs.items():
                job_details.append({
                    "job_id": job_id,
                    "platform": job.platform,
                    "status": job.status.value,
                    "title": job.title,
                    "created_at": job.created_at.isoformat(),
                    "updated_at": job.updated_at.isoformat(),
                    "retry_count": job.retry_count,
                    "has_error": job.error_message is not None
                })
            
            # Sort jobs by creation time
            job_details.sort(key=lambda x: x["created_at"])
            
            cancelled_jobs = [j for j in job_details if j["status"] == "cancelled"]
            pending_jobs = [j for j in job_details if j["status"] == "pending"]
            uploading_jobs = [j for j in job_details if j["status"] == "uploading"]
            completed_jobs = [j for j in job_details if j["status"] == "completed"]
            failed_jobs = [j for j in job_details if j["status"] == "failed"]
            
            debug_state = {
                "manager_running": self.running,
                "workers_count": len(self.workers),
                "workers_alive": [w.name for w in self.workers if w.is_alive()],
                "jobs_dict_size": len(self.jobs),
                "cancelled_jobs_set_size": len(self.cancelled_jobs),
                "cancelled_jobs_ids": list(self.cancelled_jobs),
                "queue_size": self.job_queue.qsize(),
                "job_breakdown": {
                    "total": len(self.jobs),
                    "cancelled": len(cancelled_jobs),
                    "pending": len(pending_jobs),
                    "uploading": len(uploading_jobs),
                    "completed": len(completed_jobs),
                    "failed": len(failed_jobs)
                },
                "job_details": job_details,
                "cancelled_job_details": cancelled_jobs,
                "pending_job_details": pending_jobs
            }
            
            # Log the debug state
            self.logger.info(f"Manager running: {self.running}")
            self.logger.info(f"Workers: {len(self.workers)} total, {[w.name for w in self.workers if w.is_alive()]} alive")
            self.logger.info(f"Jobs dict: {len(self.jobs)} jobs")
            self.logger.info(f"Cancelled set: {len(self.cancelled_jobs)} jobs - {list(self.cancelled_jobs)}")
            self.logger.info(f"Queue: {self.job_queue.qsize()} jobs")
            self.logger.info(f"Job breakdown: {debug_state['job_breakdown']}")
            
            if cancelled_jobs:
                self.logger.warning(f"CANCELLED jobs found:")
                for job in cancelled_jobs:
                    self.logger.warning(f"  {job['job_id'][:8]} - {job['platform']} - {job['title'][:50]}...")
            
            self.logger.info("=== UPLOAD MANAGER STATE DEBUG COMPLETE ===")
            
            return debug_state
