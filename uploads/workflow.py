"""
Upload workflow coordinator.

Orchestrates the flow from video generation to upload queuing, handling
metadata extraction, job creation, and history tracking.
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any

from uploads.manager import UploadManager
from uploads.models import UploadJob, UploadEvent


logger = logging.getLogger(__name__)


class UploadWorkflow:
    """Coordinates video generation and upload workflows."""

    def __init__(
        self,
        upload_config: Dict[str, Any],
        storage_path: str = "upload_history.json",
        credential_resolver: Optional[Callable[[str, Optional[str]], Dict[str, str]]] = None,
    ):
        """Initialize upload workflow.

        Args:
            upload_config: Upload configuration from ConfigManager
            storage_path: Path to persistent upload history file
        """
        self.upload_config = upload_config
        self.manager = UploadManager(upload_config, storage_path, credential_resolver=credential_resolver)
        self.event_callbacks: List[Callable] = []
        
        # Lifecycle debugging
        self.logger = logging.getLogger(__name__)
        self.logger.info("=== UploadWorkflow Lifecycle Debug: Initialized ===")
        self.logger.info(f"Upload config keys: {list(upload_config.keys())}")
        self.logger.info(f"Storage path: {storage_path}")
        self.logger.info(f"Manager initialized: {self.manager is not None}")
    
    def add_event_callback(self, callback: Callable[[UploadEvent], None]):
        """
        Register event callback.
        
        Args:
            callback: Function to call on upload events
        """
        self.event_callbacks.append(callback)
        self.manager.add_event_callback(callback)
    
    def queue_video_for_platforms(
        self,
        video_path: str,
        reddit_obj: Dict[str, Any],
        platform_list: Optional[List[str]] = None,
        schedule_offset_minutes: Optional[int] = None,
        force_platforms: Optional[List[str]] = None,
        schedule_time: Optional[datetime] = None,
        account_map: Optional[Dict[str, Dict[str, str]]] = None,
        job_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[UploadJob]:
        """
        Queue a video for upload to specified platforms.
        
        Args:
            video_path: Path to the video file to upload
            reddit_obj: Reddit object with post metadata (thread_title, etc)
            platform_list: Platforms to upload to (if None, uses enabled platforms)
            schedule_offset_minutes: Minutes from now to schedule upload (per-platform defaults if not set)
            force_platforms: Override platform list completely
            
        Returns:
            List of created UploadJob instances
        """
        self.logger.info("=== WORKFLOW QUEUE VIDEO DEBUG ===")
        self.logger.info(f"Queueing video for upload: {video_path}")
        self.logger.info(f"  Video path exists: {Path(video_path).exists()}")
        self.logger.info(f"  Reddit obj keys: {list(reddit_obj.keys()) if reddit_obj else 'None'}")
        self.logger.info(f"  Requested platforms: {platform_list}")
        self.logger.info(f"  Schedule offset: {schedule_offset_minutes}")
        self.logger.info(f"  Force platforms: {force_platforms}")
        
        if not Path(video_path).exists():
            self.logger.error(f"Video file not found: {video_path}")
            return []
        
        # Determine target platforms
        if force_platforms:
            target_platforms = force_platforms
        elif platform_list:
            target_platforms = platform_list
        else:
            # Use enabled platforms from config
            target_platforms = [
                plat for plat, cfg in self.upload_config.items()
                if cfg.get('enabled', False)
            ]
        
        self.logger.info(f"Target platforms determined: {target_platforms}")
        
        if not target_platforms:
            self.logger.warning("No target platforms specified or enabled")
            return []
        
        # Extract metadata
        title = self._extract_title(reddit_obj)
        description = self._extract_description(reddit_obj)
        
        self.logger.info(f"Extracted metadata:")
        self.logger.info(f"  Title: {title}")
        self.logger.info(f"  Description length: {len(description)} chars")
        
        # Create jobs for each platform
        jobs = []
        self.logger.info(f"Creating {len(target_platforms)} job(s)...")
        
        for platform in target_platforms:
            if platform not in self.upload_config:
                self.logger.warning(f"Unknown platform: {platform}")
                continue
            
            platform_cfg = self.upload_config[platform]
            
            # Skip disabled platforms unless force_platforms was used
            if not force_platforms and not platform_cfg.get('enabled', False):
                self.logger.debug(f"Skipping disabled platform: {platform}")
                continue
            
            # Determine schedule time
            platform_schedule_time = schedule_time
            offset_minutes = schedule_offset_minutes or platform_cfg.get('schedule_offset_minutes', 0)
            if platform_schedule_time is None and offset_minutes > 0:
                platform_schedule_time = datetime.now() + timedelta(minutes=offset_minutes)
            
            # Get platform-specific settings
            visibility = platform_cfg.get('visibility', 'private')
            tags = platform_cfg.get('tags', [])
            
            self.logger.info(f"Creating job for {platform}:")
            self.logger.info(f"  Schedule offset: {offset_minutes} minutes")
            self.logger.info(f"  Schedule time: {platform_schedule_time}")
            self.logger.info(f"  Visibility: {visibility}")
            self.logger.info(f"  Tags: {tags}")
            
            try:
                # Create job
                job = self.manager.create_job(
                    platform=platform,
                    video_path=video_path,
                    title=title,
                    description=description,
                    tags=tags,
                    visibility=visibility,
                    metadata={
                        'subreddit': reddit_obj.get('subreddit', 'unknown'),
                        'post_id': reddit_obj.get('thread_id', ''),
                        'original_title': reddit_obj.get('thread_title', ''),
                        'scheduled_for': platform_schedule_time.isoformat() if platform_schedule_time else None,
                        **(job_metadata or {}),
                        **({
                            'account_id': account_map[platform]['id'],
                            'account_name': account_map[platform]['name'],
                        } if account_map and platform in account_map else {}),
                    }
                )
                
                if platform_schedule_time:
                    job.schedule_time = platform_schedule_time
                
                # Queue the job
                self.manager.queue_job(job)
                jobs.append(job)
                
                self.logger.info(f"Successfully queued {platform} upload:")
                self.logger.info(f"  Job ID: {job.job_id}")
                self.logger.info(f"  Job status: {job.status.value}")
                
            except Exception as e:
                self.logger.error(f"Failed to queue {platform} upload: {e}")
                continue
        
        self.logger.info(f"=== WORKFLOW QUEUE COMPLETE ===")
        self.logger.info(f"Created {len(jobs)} job(s) for upload")
        
        return jobs
    
    def _extract_title(self, reddit_obj: Dict[str, Any]) -> str:
        """
        Extract video title from Reddit object.
        
        Args:
            reddit_obj: Reddit object
            
        Returns:
            Clean title string
        """
        title = reddit_obj.get('thread_title', 'Reddit Video')
        
        # Limit title length (platforms have different limits, use conservative)
        max_length = 100
        if len(title) > max_length:
            title = title[:max_length].rsplit(' ', 1)[0] + "..."
        
        return title.strip()
    
    def _extract_description(self, reddit_obj: Dict[str, Any]) -> str:
        """
        Extract video description from Reddit object.
        
        Args:
            reddit_obj: Reddit object
            
        Returns:
            Description string
        """
        subreddit = reddit_obj.get('subreddit', 'Reddit')
        thread_title = reddit_obj.get('thread_title', '')
        post_id = reddit_obj.get('thread_id', '')
        
        # Build description
        lines = [
            "From r/" + subreddit,
            "",
            thread_title,
            "",
            f"Post ID: {post_id}",
            "",
            "Subscribe for more Reddit videos!"
        ]
        
        description = "\n".join(lines)
        
        # Limit description length
        max_length = 5000
        if len(description) > max_length:
            description = description[:max_length]
        
        return description.strip()
    
    def start_upload_workers(self, num_workers: int = 1):
        """
        Start background workers for upload processing.
        
        Args:
            num_workers: Number of worker threads
        """
        self.logger.info("=== WORKFLOW START WORKERS DEBUG ===")
        self.logger.info(f"Starting {num_workers} upload worker(s) via workflow")
        self.logger.info(f"Manager before start - running: {self.manager.running}")
        self.logger.info(f"Manager before start - jobs dict size: {len(self.manager.jobs)}")
        self.logger.info(f"Manager before start - queue size: {self.manager.job_queue.qsize()}")
        self.logger.info(f"Manager before start - cancelled set size: {len(self.manager.cancelled_jobs)}")
        
        self.manager.start_workers(num_workers)
        
        self.logger.info(f"Manager after start - running: {self.manager.running}")
        self.logger.info(f"Manager after start - workers count: {len(self.manager.workers)}")
        self.logger.info("=== WORKFLOW START WORKERS COMPLETE ===")
    
    def stop_upload_workers(self):
        """Stop background workers."""
        self.logger.info("=== WORKFLOW STOP WORKERS DEBUG ===")
        self.logger.info(f"Stopping upload workers via workflow")
        self.logger.info(f"Manager before stop - running: {self.manager.running}")
        self.logger.info(f"Manager before stop - jobs dict size: {len(self.manager.jobs)}")
        self.logger.info(f"Manager before stop - queue size: {self.manager.job_queue.qsize()}")
        self.logger.info(f"Manager before stop - cancelled set size: {len(self.manager.cancelled_jobs)}")
        
        self.manager.stop_workers()
        
        self.logger.info(f"Manager after stop - running: {self.manager.running}")
        self.logger.info(f"Manager after stop - workers count: {len(self.manager.workers)}")
        self.logger.info("=== WORKFLOW STOP WORKERS COMPLETE ===")
    
    def wait_for_completion(self, timeout: Optional[int] = None) -> bool:
        """
        Wait for all queued uploads to complete.
        
        Args:
            timeout: Maximum seconds to wait (None for infinite)
            
        Returns:
            True if all completed successfully, False otherwise
        """
        try:
            self.manager.job_queue.join()
            return True
        except Exception as e:
            logger.error(f"Error waiting for uploads: {e}")
            return False
    
    def get_upload_history(self) -> Dict[str, Any]:
        """Get persistent upload history and basic statistics."""
        entries = self.manager.get_history_entries()

        success = len([e for e in entries if e.get("status") == "success"])
        failed = len([e for e in entries if e.get("status") == "failed"])
        by_platform: Dict[str, Dict[str, int]] = {}
        for entry in entries:
            platform = entry.get("platform")
            if not platform:
                continue
            bucket = by_platform.setdefault(platform, {"success": 0, "failed": 0})
            status = entry.get("status")
            if status == "success":
                bucket["success"] += 1
            elif status == "failed":
                bucket["failed"] += 1

        return {
            "statistics": {
                "total": len(entries),
                "success": success,
                "failed": failed,
                "by_platform": by_platform,
            },
            "entries": entries,
            "last_updated": datetime.now().isoformat(),
        }
    
    def clear_history(self):
        """Clear all upload history."""
        self.manager.clear_history()
        logger.info("Cleared upload history")
    
    def upload_sync(self, job: UploadJob) -> bool:
        """
        Synchronously upload a job (without queue).
        
        Args:
            job: Upload job
            
        Returns:
            True if successful
        """
        return self.manager.upload_sync(job)
