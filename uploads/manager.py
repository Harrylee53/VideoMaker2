"""
Upload manager for coordinating multi-platform video uploads.
"""

import json
import logging
import uuid
import threading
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
        
        # Logger for lifecycle debugging
        self.logger = logging.getLogger(__name__)
        self.logger.info("=== UploadManager Lifecycle Debug: Initialized ===")
        self.logger.info(f"Initial jobs dict: {len(self.jobs)} jobs")
        self.logger.info(f"Initial queue size: {self.job_queue.qsize()}")
        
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
        
        self.job_queue.put(job.job_id)
        
        self.logger.info(f"Queue size after queuing: {self.job_queue.qsize()}")
        self.logger.info(f"Jobs dict size: {len(self.jobs)} jobs")
        self.logger.info(f"Cancelled jobs set size: {len(self.cancelled_jobs)} jobs")
        
        self._emit_event(UploadEvent(
            event_type="job_queued",
            job_id=job.job_id,
            platform=job.platform,
            data={"position": self.job_queue.qsize()}
        ))
    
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
            
            self.logger.info(f"Job {job_id} status changed to CANCELLED")
            self.logger.info(f"Cancelled jobs set size after: {len(self.cancelled_jobs)} jobs")
            self.logger.info(f"Jobs dict size after: {len(self.jobs)} jobs (job not removed from dict)")
        
        self._emit_event(UploadEvent(
            event_type="job_cancelled",
            job_id=job_id,
            platform=job.platform,
        ))
        
        self._save_history()
        self.logger.info(f"Cancellation complete for job {job_id}")
        return True
    
    def clear_history(self):
        """Clear persisted job history and drain the queue."""
        self.logger.info("=== CLEAR HISTORY DEBUG ===")
        self.logger.info(f"Clearing upload history and draining queue")
        self.logger.info(f"  Current jobs dict size: {len(self.jobs)} jobs")
        self.logger.info(f"  Current cancelled jobs set size: {len(self.cancelled_jobs)} jobs")
        self.logger.info(f"  Current queue size: {self.job_queue.qsize()}")
        
        with self.lock:
            self.jobs.clear()
            self.cancelled_jobs.clear()
        
        drained = True
        drained_count = 0
        while drained:
            try:
                job_id = self.job_queue.get_nowait()
                self.job_queue.task_done()
                drained_count += 1
                self.logger.info(f"Drained job {job_id} from queue")
            except Empty:
                drained = False
        
        self.logger.info(f"Drained {drained_count} jobs from queue")
        self.logger.info(f"After clearing - jobs dict size: {len(self.jobs)} jobs")
        self.logger.info(f"After clearing - cancelled jobs set size: {len(self.cancelled_jobs)} jobs")
        self.logger.info(f"After clearing - queue size: {self.job_queue.qsize()}")
        
        if self.storage_path.exists():
            try:
                self.storage_path.unlink()
                self.logger.info(f"Removed history file: {self.storage_path}")
            except Exception:
                self.logger.warning(f"Failed to remove history file: {self.storage_path}")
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
    
    def reset_cancelled_jobs(self) -> int:
        """
        Reset all cancelled jobs to pending and re-queue them.
        
        Returns:
            Number of jobs that were reset
        """
        self.logger.info("=== RESET CANCELLED JOBS DEBUG ===")
        self.logger.info(f"Looking for cancelled jobs to reset")
        self.logger.info(f"  Jobs dict size: {len(self.jobs)} jobs")
        self.logger.info(f"  Cancelled jobs set size: {len(self.cancelled_jobs)} jobs")
        self.logger.info(f"  Queue size before reset: {self.job_queue.qsize()}")
        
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
                job.progress = UploadProgress()  # Reset progress
                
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

                # Save history after each job
                self._save_history()

            except Exception as e:
                # Worker should never crash; move on to next job
                self.logger.error(f"Worker {worker_name}: Error processing job {job_id}: {e}")
                pass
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
            
            self._emit_event(UploadEvent(
                event_type="job_failed",
                job_id=job.job_id,
                platform=job.platform,
                data={
                    "error": str(e),
                    "category": e.category.value,
                    "full_error": repr(e),
                    "job_status_before_failure": job.status.value if job else "unknown"
                }
            ))
            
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
            
            self._emit_event(UploadEvent(
                event_type="job_failed",
                job_id=job.job_id,
                platform=job.platform,
                data={
                    "error": str(e),
                    "category": ErrorCategory.UNKNOWN.value,
                    "full_error": repr(e),
                    "error_type": type(e).__name__,
                    "job_status_before_failure": job.status.value if job else "unknown"
                }
            ))
        
        self.logger.info(f"=== PROCESS JOB COMPLETE ===")
        self.logger.info(f"Job {job.job_id} final status: {job.status.value}")
    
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
