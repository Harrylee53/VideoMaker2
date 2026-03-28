"""Video service - wrapper around existing video creation modules."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
import uuid
from datetime import datetime
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING
import subprocess
import json

if TYPE_CHECKING:
    from backend.services.config_service import ConfigService

from backend.utils.runtime import app_root

import_root = app_root()
sys.path.insert(0, str(import_root))

from backend.services.base_service import BaseService
from backend.utils.video_utils import extract_video_metadata, watch_for_new_videos, get_video_duration

logger = logging.getLogger("backend.video_service")


def format_file_size(size_bytes: int) -> str:
    """Format bytes to human readable string.
    
    Args:
        size_bytes: Size in bytes
        
    Returns:
        Human-readable string like "1.5 MB" or "256 KB"
    """
    if size_bytes < 0:
        return "0 B"
    
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(size_bytes)
    
    for unit in units[:-1]:
        if size < 1024:
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.1f} {unit}"
        size /= 1024
    
    return f"{size:.1f} {units[-1]}"


def format_duration(seconds: Optional[float]) -> Optional[str]:
    """Format seconds to MM:SS or HH:MM:SS string.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        Formatted string like "5:30" or "1:05:30", or None if input is None
    """
    if seconds is None or seconds < 0:
        return None
    
    seconds = int(seconds)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"

# Progress mapping for video generation steps
PROGRESS_STEPS = {
    "GET_THREADS": 10,
    "TTS": 30,
    "SCREENSHOTS": 50,
    "BACKGROUND": 70,
    "VIDEO_COMPLETE": 100
}

# Timeout for video processing subprocess (1 hour)
SUBPROCESS_TIMEOUT_SECONDS = 3600  # 60 minutes

SUBPROCESS_POLL_INTERVAL = 0.1

# Maximum number of videos to keep in history
DEFAULT_MAX_HISTORY_SIZE = 500

# History file name in data directory
HISTORY_FILENAME = "generation_history.json"


class VideoService(BaseService):
    """Service for video operations."""

    def __init__(self, config_service: Optional[ConfigService] = None) -> None:
        """Initialize the VideoService.
        
        Args:
            config_service: Configuration service instance for accessing config
        """
        super().__init__(config_service=config_service)
        logger.info("[VideoService] Initializing VideoService")
        
        if not self.config_service:
            logger.warning("[VideoService] Initialized without config_service")
            
        self.results_dir = self._initialize_results_dir()
        logger.info(f"[VideoService] Results directory: {self.results_dir}")

        self._jobs: Dict[str, asyncio.Task] = {}
        self._generation_history: List[Dict[str, Any]] = []
        self._max_history_size = DEFAULT_MAX_HISTORY_SIZE
        
        # Initialize history file path
        self._history_file = self._get_history_file_path()
        
        # Load existing history from disk
        self._load_history_from_disk()

    def _initialize_results_dir(self) -> Path:
        """Initialize and return the results directory path."""
        override = os.getenv("VIDEOMAKER2_RESULTS_DIR")
        if override:
            path = Path(override).expanduser().resolve()
        else:
            path = (Path.cwd() / "results").resolve()
        
        if not path.exists():
            try:
                path.mkdir(parents=True, exist_ok=True)
            except Exception as exc:
                logger.error(f"[VideoService] Failed to create results directory {path}: {exc}")
        
        return path

    async def list_videos(self) -> List[Dict[str, Any]]:
        """List all videos in the results directory."""

        videos: List[Dict[str, Any]] = []

        if not self.results_dir.exists():
            return videos

        try:
            for subreddit_dir in self.results_dir.iterdir():
                if not subreddit_dir.is_dir():
                    continue

                for video_file in subreddit_dir.glob("*.mp4"):
                    created_at = datetime.utcfromtimestamp(video_file.stat().st_mtime)
                    video_id = f"{subreddit_dir.name}:{video_file.stem}"

                    videos.append(
                        {
                            "id": video_id,
                            "filename": video_file.name,
                            "platforms": [],
                            "caption_mode": "",
                            "scheduled_time": None,
                            "upload_status": "pending",
                            "source_folder": subreddit_dir.name,
                            "created_at": created_at,
                        }
                    )
        except Exception as exc:
            logger.error("Error listing videos: %s", exc)

        return videos

    async def get_video(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Get a single video by ID.
        
        Args:
            video_id: The unique video identifier
            
        Returns:
            The video dictionary if found, None otherwise
        """
        videos = await self.list_videos()
        for video in videos:
            if video.get("id") == video_id:
                return video
        return None

    async def create_video(
        self,
        subreddit: Optional[str] = None,
        post_id: Optional[str] = None,
        filename: Optional[str] = None,
        platforms: Optional[List[str]] = None,
        caption_mode: Optional[str] = None,
        scheduled_time: Optional[datetime] = None,
        source_folder: Optional[str] = None,
        title: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create a new video entry (either from Reddit or upload)."""

        if filename:
            return {
                "id": f"upload_{filename}",
                "filename": filename,
                "status": "created",
                "message": "Video entry created from upload",
            }

        return {
            "id": f"gen_{post_id or 'random'}",
            "task_id": f"task_{post_id or 'random'}",
            "subreddit": subreddit,
            "post_id": post_id,
            "status": "queued",
        }

    def _find_generation(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Find a generation record in history by job ID.
        
        Args:
            job_id: The job identifier to look for
            
        Returns:
            The record dictionary if found, None otherwise
        """
        for record in self._generation_history:
            if record.get("id") == job_id:
                return record
        return None

    def _init_generation_record(
        self,
        job_id: str,
        video_count: int,
        subreddit: Optional[str] = None,
        post_id: Optional[str] = None,
        max_parallel: int = 1,
    ) -> Dict[str, Any]:
        """Initialize a new generation record in history.
        
        Args:
            job_id: Unique job identifier
            video_count: Total number of videos to generate
            subreddit: Target subreddit (optional)
            post_id: Specific post ID (optional)
            max_parallel: Number of videos to generate in parallel
            
        Returns:
            The created record dictionary
        """
        timestamp = datetime.utcnow().isoformat()
        record: Dict[str, Any] = {
            "id": job_id,
            "timestamp": timestamp,
            "created_at": timestamp,  # Keep for backward compatibility
            "video_count": int(video_count),
            "completed_count": 0,  # Atomic counter - only increments, never recalculated
            "duration_ms": None,
            "status": "running",
            "subreddit": subreddit,
            "post_id": post_id,
            # Enhanced fields
            "settings": {
                "video_count": int(video_count),
                "max_parallel": int(max_parallel),
            },
            "source": subreddit or post_id or "unknown",
            # Individual video tracking with timestamps
            "videos": [
                {
                    "id": f"{job_id}:{idx + 1}",
                    "video_index": idx + 1,
                    "percentage": 0,
                    "status": "waiting",
                    "message": "Waiting to start…",
                    "started_at": None,  # Track when video started
                    "completed_at": None,  # Track when video completed
                }
                for idx in range(int(video_count))
            ],
        }

        self._generation_history.insert(0, record)
        self._prune_history()
        # Save to disk after initialization
        self._save_history_to_disk()
        return record

    def _update_generation_video(
        self,
        job_id: str,
        current: int,
        total: int,
        percentage: int,
        message: str,
        status: str,
    ) -> None:
        """Update a specific video entry in a generation record.
        
        Args:
            job_id: The job identifier
            current: Current video index (1-based)
            total: Total number of videos
            percentage: Progress percentage (0-100)
            message: Progress message
            status: Status string (e.g., 'processing', 'completed')
        
        This method uses incremental tracking for completed_count to avoid
        race conditions during parallel video generation.
        """
        logger.debug(f"[VideoService] _update_generation_video: job_id={job_id}, current={current}/{total}, progress={percentage}%, status={status}")
        record = self._find_generation(job_id)
        if record is None:
            logger.debug(f"[VideoService] Record not found for job_id={job_id}, initializing new one")
            record = self._init_generation_record(job_id, total, max_parallel=1)

        record["video_count"] = int(total)
        videos = record.get("videos")
        if not isinstance(videos, list) or len(videos) != int(total):
            logger.debug(f"[VideoService] Re-initializing videos list for record {job_id}")
            record["videos"] = [
                {
                    "id": f"{job_id}:{idx + 1}",
                    "video_index": idx + 1,
                    "percentage": 0,
                    "status": "waiting",
                    "message": "Waiting to start…",
                    "started_at": None,
                    "completed_at": None,
                }
                for idx in range(int(total))
            ]
            videos = record["videos"]

        # Get current timestamp for tracking
        current_timestamp = datetime.utcnow().isoformat()
        
        if 1 <= int(current) <= len(videos):
            entry = videos[int(current) - 1]
            previous_status = entry.get("status")
            
            entry["percentage"] = int(max(0, min(100, percentage)))
            entry["status"] = status
            if message:
                entry["message"] = message
            
            # Track started_at - set when video starts processing (first non-waiting status)
            if status != "waiting" and previous_status == "waiting" and entry.get("started_at") is None:
                entry["started_at"] = current_timestamp
            
            # Track completed_at - set when video completes
            if status == "completed" and previous_status != "completed":
                entry["completed_at"] = current_timestamp
                # Increment completed_count atomically (only count new completions)
                record["completed_count"] = record.get("completed_count", 0) + 1
                logger.debug(f"[VideoService] Video {current} completed. Incremented completed_count to {record['completed_count']}")
        
        # FIX Issue 2: Check if ALL videos are completed, not just current == total
        # This fixes the out-of-order completion bug in parallel mode
        all_completed = record.get("completed_count", 0) >= int(total)
        if status == "completed" and all_completed and record.get("status") != "success":
            logger.info(f"[VideoService] Job {job_id} marked as completed in history (all {total} videos finished)")
            record["status"] = "success"
            # Save to disk on completion
            self._save_history_to_disk()

    async def get_generation_history(self, limit: int = 10, offset: int = 0) -> Dict[str, Any]:
        """Get paginated generation history.
        
        Args:
            limit: Maximum number of records to return
            offset: Number of records to skip
            
        Returns:
            Dictionary with 'total' and 'generations' (list of records)
        """
        total = len(self._generation_history)
        safe_limit = max(1, min(50, int(limit)))
        safe_offset = max(0, int(offset))
        return {
            "total": total,
            "generations": self._generation_history[safe_offset : safe_offset + safe_limit],
        }

    async def cancel_generation(self, job_id: str) -> bool:
        """Cancel an ongoing generation job.
        
        Args:
            job_id: The job identifier to cancel
            
        Returns:
            True if cancelled successfully, False otherwise
        """
        logger.info(f"[VideoService] cancel_generation() called for job_id={job_id}")
        task = self._jobs.get(job_id)
        if task is None:
            logger.warning(f"[VideoService] No active job found with job_id={job_id}")
            return False

        logger.info(f"[VideoService] Found job in _jobs dict, cancelling task...")
        task.cancel()

        try:
            # Wait for task cancellation to propagate with timeout
            await asyncio.wait_for(task, timeout=30.0)
            logger.info(f"[VideoService] Task {job_id} cancelled successfully")
            return True
        except asyncio.CancelledError:
            # Expected outcome - task was successfully cancelled
            logger.info(f"[VideoService] Task {job_id} cancellation confirmed via CancelledError")
            return True
        except asyncio.TimeoutError:
            # Task didn't complete cancellation within timeout
            logger.warning(f"[VideoService] Task {job_id} cancellation timed out after 30 seconds")
            return False
        except Exception as exc:
            # Log any other unexpected errors during cancellation
            logger.error(f"[VideoService] Error during task {job_id} cancellation: {exc}", exc_info=True)
            return False
        finally:
            # Ensure task is removed from jobs dict regardless of outcome
            self._jobs.pop(job_id, None)

    async def clear_generation_history(self) -> Dict[str, Any]:
        """Clear all generation history."""
        logger.info("[VideoService] Clearing generation history")
        count = len(self._generation_history)
        self._generation_history = []
        # Clear the persisted file as well
        self._save_history_to_disk()
        return {"success": True, "message": f"Cleared {count} history entries"}

    def _prune_history(self) -> None:
        """Prune generation history to prevent unbounded growth."""
        if len(self._generation_history) > self._max_history_size:
            logger.debug(f"[VideoService] Pruning history from {len(self._generation_history)} to {self._max_history_size}")
            self._generation_history = self._generation_history[:self._max_history_size]

    def _get_history_file_path(self) -> Path:
        """Get the path to the history JSON file.
        
        Returns:
            Path to the history file
        """
        override = os.getenv("VIDEOMAKER2_DATA_DIR")
        if override:
            data_dir = Path(override).expanduser().resolve()
        else:
            data_dir = (Path.cwd() / "data").resolve()
        
        # Ensure data directory exists
        try:
            data_dir.mkdir(parents=True, exist_ok=True)
        except Exception as exc:
            logger.warning(f"[VideoService] Failed to create data directory {data_dir}: {exc}")
        
        return data_dir / HISTORY_FILENAME

    def _load_history_from_disk(self) -> None:
        """Load generation history from JSON file on disk.
        
        Handles file not found and corrupted JSON gracefully.
        """
        try:
            if not self._history_file.exists():
                logger.debug(f"[VideoService] History file does not exist, starting fresh: {self._history_file}")
                return
            
            with open(self._history_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Validate structure - expect list or dict with 'entries'
            if isinstance(data, list):
                self._generation_history = data
            elif isinstance(data, dict) and 'entries' in data:
                self._generation_history = data.get('entries', [])
            else:
                logger.warning("[VideoService] Invalid history file format, starting fresh")
                self._generation_history = []
            
            # Ensure all entries have required fields for backward compatibility
            for record in self._generation_history:
                self._ensure_record_compatibility(record)
            
            logger.info(f"[VideoService] Loaded {len(self._generation_history)} history entries from disk")
            
        except json.JSONDecodeError as exc:
            logger.error(f"[VideoService] Corrupted history file, starting fresh: {exc}")
            self._generation_history = []
        except Exception as exc:
            logger.error(f"[VideoService] Failed to load history from disk: {exc}")
            self._generation_history = []

    def _ensure_record_compatibility(self, record: Dict[str, Any]) -> None:
        """Ensure a history record has all required fields for backward compatibility.
        
        Args:
            record: The history record to validate/update
        """
        # Ensure timestamp field exists (rename created_at if needed)
        if 'timestamp' not in record and 'created_at' in record:
            record['timestamp'] = record['created_at']
        
        # Ensure status field exists
        if 'status' not in record:
            if record.get('completed_count', 0) > 0:
                record['status'] = 'success'
            else:
                record['status'] = 'unknown'
        
        # Ensure settings field exists
        if 'settings' not in record:
            record['settings'] = {
                'video_count': record.get('video_count', 1),
                'max_parallel': 1,
            }
        
        # Ensure source field exists
        if 'source' not in record:
            record['source'] = record.get('subreddit', '')

    def _save_history_to_disk(self) -> None:
        """Save generation history to JSON file on disk.
        
        Uses async-safe file operations.
        """
        try:
            # Ensure parent directory exists
            self._history_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Prepare data with metadata
            data = {
                'version': 1,
                'last_updated': datetime.utcnow().isoformat(),
                'entries': self._generation_history
            }
            
            # Write atomically using temp file
            temp_file = self._history_file.with_suffix('.json.tmp')
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, default=str)
            
            # Replace original file
            temp_file.replace(self._history_file)
            
            logger.debug(f"[VideoService] Saved {len(self._generation_history)} history entries to disk")
            
        except Exception as exc:
            logger.error(f"[VideoService] Failed to save history to disk: {exc}")

    def _parse_progress_line(self, line_str: str, times_to_run: int) -> Tuple[int, int, int, str]:
        """Parse progress information from a line of output.
        
        Returns:
            Tuple of (current_video, total_videos, percentage, message)
        
        Supports parallel mode patterns:
        - VIDEO_COMPLETE:X - Video X completed (parallel mode)
        - Starting video X/Y - Video X of Y started
        """
        current_video = 1
        total_videos = times_to_run
        percentage = 0
        message = line_str

        # DEBUG: Log all progress lines for diagnosis
        logger.debug(f"[VideoService] [PARSE_DEBUG] Raw line: {line_str[:100]}")

        # Handle intermediate PROGRESS messages (give feedback but don't update percentage)
        if "PROGRESS:" in line_str:
            # Extract progress message but keep percentage at current level
            progress_msg = line_str.replace("PROGRESS:", "").strip()
            message = progress_msg if progress_msg else "Processing..."
            # Don't change percentage for intermediate progress - just update message
            logger.debug(f"[VideoService] Intermediate progress: {message}")
        
        # Try to extract progress from known patterns
        elif "STEP_COMPLETE:" in line_str:
            parts = line_str.split()
            if len(parts) >= 3:
                step_name = parts[1]
                if step_name in PROGRESS_STEPS:
                    percentage = PROGRESS_STEPS[step_name]
                    message = f"{step_name.replace('_', ' ').title()}"
        
        elif "BATCH_START:" in line_str:
            message = "Starting batch generation"
            
        # NEW: Handle parallel mode "Starting video" pattern
        # Example: [Thread-ThreadPoolExecutor-0_0] Starting video 1/3
        elif "Starting video" in line_str and "/" in line_str:
            try:
                # Extract video number from pattern like "Starting video 1/3"
                match = re.search(r'Starting video (\d+)/(\d+)', line_str)
                if match:
                    current_video = int(match.group(1))
                    total_videos = int(match.group(2))
                    logger.debug(f"[VideoService] Parallel mode: Starting video {current_video}/{total_videos}")
                    message = f"Generating video {current_video}/{total_videos}"
            except (ValueError, IndexError, AttributeError) as e:
                logger.warning(f"[VideoService] Failed to parse parallel start line: {e}")
        
        elif "On the" in line_str and "iteration of" in line_str:
            iteration = self._parse_iteration_number(line_str)
            if iteration is not None:
                current_video = iteration
                logger.debug(f"[VideoService] Sequential mode: Generating video {current_video}/{total_videos}")
                message = f"Generating video {current_video}/{total_videos}"
                
        # NEW: Handle parallel mode VIDEO_COMPLETE:X pattern
        # Example: VIDEO_COMPLETE:2 means video 2 completed
        elif "VIDEO_COMPLETE:" in line_str:
            try:
                # Extract video number from pattern like "VIDEO_COMPLETE:2"
                match = re.search(r'VIDEO_COMPLETE:(\d+)', line_str)
                if match:
                    current_video = int(match.group(1))
                    total_videos = times_to_run  # Use the original times_to_run
                    percentage = 100
                    message = f"Video {current_video} completed"
                    logger.debug(f"[VideoService] Parallel mode: VIDEO_COMPLETE:{current_video}")
                else:
                    # Fallback: try to get last number
                    current_video = int(line_str.split()[-1])
                    percentage = 100
                    message = f"Video {current_video} completed"
            except (ValueError, IndexError, AttributeError) as e:
                logger.warning(f"[VideoService] Failed to parse VIDEO_COMPLETE line: {e}")
                
        elif "VIDEO_COMPLETE:" in line_str and not re.search(r'VIDEO_COMPLETE:(\d+)', line_str):
            # Fallback: try to get video number from end of line
            try:
                current_video = int(line_str.split()[-1])
            except (ValueError, IndexError):
                current_video = 1
            percentage = 100
            message = f"Video {current_video} completed"
            logger.debug(f"[VideoService] Video complete: {current_video}")
            
        return current_video, total_videos, percentage, message

    def _parse_iteration_number(self, line_str: str) -> Optional[int]:
        """Extract current iteration from progress line.
        
        Handles: "On the 1st iteration", "On the 2nd iteration", etc.
        """
        try:
            # Use regex instead of fragile string manipulation
            match = re.search(r'On the (\d+)(?:st|nd|rd|th) iteration', line_str)
            if match:
                return int(match.group(1))
        except (AttributeError, ValueError, TypeError):
            pass
        return None

    async def _create_generation_process(self, times_to_run: int, max_parallel: int = 1) -> asyncio.subprocess.Process:
        """Create the video generation subprocess.
        
        Args:
            times_to_run: Number of videos to generate
            max_parallel: Number of videos to generate in parallel
            
        Returns:
            The created subprocess
        """
        # Use -u flag for unbuffered output so progress updates are immediate
        args = ["-u", "main.py", "--no-migration-prompt"]
        if times_to_run > 1:
            args.extend(["--times-to-run", str(times_to_run)])
        if max_parallel > 1:
            args.extend(["--max-parallel", str(max_parallel)])
            
        # Create environment with UTF-8 encoding to fix Unicode errors on Windows
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        
        logger.info(f"[VideoService] Creating subprocess: {sys.executable} {' '.join(args)}")
        
        return await asyncio.create_subprocess_exec(
            sys.executable,
            *args,
            cwd=str(import_root),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env
        )

    async def _monitor_stdout(self, stream: asyncio.StreamReader, job_id: str, times_to_run: int, baseline_time: float) -> None:
        """Monitor stdout of the generation process.
        
        Args:
            stream: The stdout stream to monitor
            job_id: Job identifier
            times_to_run: Total number of videos
            baseline_time: Baseline time for new file detection
        """
        # Increase buffer limit to handle large FFmpeg output lines
        # Default limit is 64KB, increase to 1MB to handle verbose FFmpeg output
        stream._limit = 1024 * 1024  # 1MB buffer limit
        
        try:
            while True:
                line = await stream.readline()
                if not line:
                    break
                    
                line_str = line.decode('utf-8', errors='replace').strip()
                if not line_str:
                    continue
                    
                logger.debug(f"[VideoService] [{job_id}] [main.py] {line_str}")
                
                current, total, percentage, message = self._parse_progress_line(line_str, times_to_run)
                
                # Update progress in state
                status = "completed" if percentage >= 100 else "processing"
                self._update_generation_video(
                    job_id=job_id,
                    current=current,
                    total=total,
                    percentage=percentage,
                    message=message,
                    status=status
                )
                
                # Emit websocket event
                await self.emit_event(
                    "generation:progress",
                    {
                        "job_id": job_id,
                        "current": current,
                        "total": total,
                        "percentage": percentage,
                        "message": message,
                    }
                )
                
                # Check for newly created videos
                if percentage >= 100:
                    await self._check_for_completed_videos(job_id, current, baseline_time)
        except Exception as exc:
            logger.error(f"[VideoService] [{job_id}] Error monitoring stdout: {exc}", exc_info=True)

    async def _monitor_stderr(self, stream: asyncio.StreamReader, job_id: str) -> None:
        """Monitor stderr of the generation process.
        
        Args:
            stream: The stderr stream to monitor
            job_id: Job identifier
        """
        # Increase buffer limit to handle large FFmpeg error output
        stream._limit = 1024 * 1024  # 1MB buffer limit
        
        try:
            while True:
                line = await stream.readline()
                if not line:
                    break
                line_str = line.decode('utf-8', errors='replace').strip()
                if line_str:
                    # Filter out common FFmpeg DTS warnings that don't affect output
                    if 'non monotonically increasing dts' in line_str.lower():
                        logger.warning(f"[VideoService] [{job_id}] FFmpeg DTS warning (non-critical): {line_str[:200]}...")
                        continue
                    logger.error(f"[VideoService] [{job_id}] [main.py Error] {line_str}")
        except Exception as exc:
            logger.error(f"[VideoService] [{job_id}] Error monitoring stderr: {exc}", exc_info=True)

    async def _run_real_generation(
        self,
        job_id: str,
        video_id: str,
        times_to_run: int,
        subreddit: Optional[str] = None,
        post_id: Optional[str] = None,
        max_parallel: int = 1,
    ) -> None:
        """Run real video generation using main.py.

        Args:
            job_id: Unique job identifier
            video_id: Video identifier
            times_to_run: Number of videos to generate
            subreddit: Target subreddit
            post_id: Specific post ID
            max_parallel: Number of videos to generate in parallel
        """
        start_time = time.perf_counter()
        baseline_time = time.time()  # Track files created after this time

        logger.info(f"[VideoService] [{job_id}] Starting generation: subreddit={subreddit}, post_id={post_id}, times_to_run={times_to_run}, max_parallel={max_parallel}")

        process = None
        try:
            # Validate config_service
            if not self.config_service:
                raise RuntimeError("[VideoService] config_service not initialized")

            # Get configuration and validate structure
            config_data = await self.config_service.get_config()
            if not isinstance(config_data, dict) or "settings" not in config_data:
                logger.warning(f"[VideoService] [{job_id}] Invalid or missing 'settings' in config")

            # Start the subprocess
            process = await self._create_generation_process(times_to_run, max_parallel)
            logger.info(f"[VideoService] [{job_id}] Subprocess started with PID={process.pid}")

            # Run monitors and wait for process
            await asyncio.gather(
                self._monitor_stdout(process.stdout, job_id, times_to_run, baseline_time),
                self._monitor_stderr(process.stderr, job_id),
                process.wait()
            )

            return_code = process.returncode
            if return_code != 0:
                raise RuntimeError(f"main.py failed with return code {return_code}")

            # Final completion
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.info(f"[VideoService] [{job_id}] Generation completed successfully in {duration_ms}ms")

            record = self._find_generation(job_id)
            if record is not None:
                record["status"] = "success"
                record["duration_ms"] = duration_ms
                # Use the atomic completed_count that was incrementally updated
                # This is more reliable than recalculating from the videos list
                if record.get("completed_count", 0) < record.get("video_count", times_to_run):
                    # Fallback: if count is less than expected, recalculate (for backward compatibility)
                    record["completed_count"] = record.get("video_count", times_to_run)
            
            # Save history to disk
            self._save_history_to_disk()

            await self.emit_event(
                "generation:completed",
                {
                    "job_id": job_id,
                    "success": True,
                    "total_time_ms": duration_ms,
                    "video_id": video_id,
                },
            )

        except asyncio.CancelledError:
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.info(f"[VideoService] [{job_id}] Generation cancelled after {duration_ms}ms")

            record = self._find_generation(job_id)
            if record is not None:
                record["status"] = "cancelled"
                record["duration_ms"] = duration_ms

            # Save history to disk
            self._save_history_to_disk()

            # Terminate process if it's still running
            if process and process.returncode is None:
                try:
                    logger.info(f"[VideoService] [{job_id}] Terminating subprocess PID={process.pid}")
                    process.terminate()
                    await asyncio.wait_for(process.wait(), timeout=5.0)
                except Exception as e:
                    logger.warning(f"[VideoService] [{job_id}] Error terminating process: {e}")
                    try:
                        process.kill()
                    except (OSError, ProcessLookupError):
                        pass

            await self.emit_event(
                "generation:cancelled",
                {"job_id": job_id, "total_time_ms": duration_ms},
            )
            raise

        except Exception as exc:
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.error(
                f"[VideoService] [{job_id}] Generation failed after {duration_ms}ms: "
                f"{type(exc).__name__}: {exc}",
                exc_info=True
            )

            record = self._find_generation(job_id)
            if record is not None:
                record["status"] = "failed"
                record["duration_ms"] = duration_ms

            # Save history to disk
            self._save_history_to_disk()

            await self.emit_event(
                "generation:error",
                {"job_id": job_id, "error_message": str(exc)},
            )

            # Cleanup process on error
            if process and process.returncode is None:
                try:
                    process.terminate()
                except (OSError, ProcessLookupError):
                    pass
            raise

        finally:
            logger.debug(f"[VideoService] [cleanup] Removing job {job_id} from _jobs dict")
            self._jobs.pop(job_id, None)

    async def _check_for_completed_videos(
        self, job_id: str, video_index: int, baseline_time: float
    ) -> None:
        """Check for newly completed video files and update metadata.
        
        Args:
            job_id: Job identifier
            video_index: Index of the video that just completed
            baseline_time: Only consider files created after this time
        """
        try:
            # Look for new video files in the results directory
            new_videos = watch_for_new_videos(self.results_dir, baseline_time, timeout=5)
            
            if new_videos:
                # Sort by creation time to get the most recent
                new_videos.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                latest_video = new_videos[0]
                
                # Extract metadata
                metadata = extract_video_metadata(latest_video)
                if metadata:
                    # Update the generation record with video metadata
                    record = self._find_generation(job_id)
                    if record and "videos" in record:
                        videos = record["videos"]
                        if video_index > 0 and video_index <= len(videos):
                            video_entry = videos[video_index - 1]
                            video_entry.update({
                                "filename": metadata.get("filename"),
                                "file_size_mb": metadata.get("file_size_mb"),
                                "duration_seconds": metadata.get("duration_seconds"),
                                "path": metadata.get("path"),
                                "status": "completed",
                                "percentage": 100,
                                "message": f"Video completed: {metadata.get('filename')}"
                            })
                            
                            # Save to disk after video completion
                            self._save_history_to_disk()
                            
                            # Update the message to include metadata
                            await self.emit_event(
                                "generation:progress",
                                {
                                    "job_id": job_id,
                                    "current": video_index,
                                    "total": len(videos),
                                    "percentage": 100,
                                    "message": f"Video {video_index} completed: {metadata.get('filename')} ({metadata.get('file_size_mb')} MB, {metadata.get('duration_seconds')}s)",
                                },
                            )
        
        except Exception as e:
            logger.error(f"Error checking for completed videos: {e}")

    async def generate_video(
        self,
        video_id: str,
        force_rerender: bool = False,
        subreddit: Optional[str] = None,
        post_id: Optional[str] = None,
        times_to_run: int = 1,
        max_parallel: int = 1,
    ) -> Dict[str, Any]:
        """Trigger video generation.

        Uses real video generation via main.py with WebSocket progress events.
        
        Args:
            video_id: Target video identifier
            force_rerender: Whether to force re-rendering
            subreddit: Target subreddit
            post_id: Specific post ID
            times_to_run: Number of videos to generate
            max_parallel: Number of videos to generate in parallel
            
        Returns:
            Dictionary with job information
        """
        logger.info(f"[VideoService] generate_video() called with subreddit='{subreddit}', post_id='{post_id}', times_to_run={times_to_run}, max_parallel={max_parallel}")

        job_id = str(uuid.uuid4())
        logger.debug(f"[VideoService] Initializing generation record: job_id={job_id}, video_count={times_to_run}")

        self._init_generation_record(
            job_id,
            int(times_to_run),
            subreddit=subreddit,
            post_id=post_id,
            max_parallel=max_parallel,
        )

        await self.emit_event(
            "generation:started",
            {"job_id": job_id, "video_count": int(times_to_run)},
        )

        logger.debug(f"[VideoService] Starting _run_real_generation() task for job_id={job_id}")
        task = asyncio.create_task(
            self._run_real_generation(
                job_id, 
                video_id, 
                int(times_to_run),
                subreddit=subreddit,
                post_id=post_id,
                max_parallel=max_parallel,
            )
        )
        self._jobs[job_id] = task

        response = {
            "status": "generating",
            "job_id": job_id,
            "video_id": video_id,
            "video_count": int(times_to_run),
            "max_parallel": int(max_parallel),
            "message": "Video generation started",
        }
        logger.info(f"[VideoService] generate_video() returning: {response}")
        return response

    async def delete_video(self, video_id: str) -> bool:
        """Delete a video file and its directory if empty.
        
        Args:
            video_id: The unique video identifier (format "subreddit:filename")
            
        Returns:
            True if deleted, False if not found or error
        """
        try:
            video = await self.get_video(video_id)
            if not video:
                return False

            source_folder = video.get("source_folder")
            filename = video.get("filename")
            if not source_folder or not filename:
                return False

            video_path = self.results_dir / str(source_folder) / str(filename)
            if video_path.exists():
                video_path.unlink()
                # Optionally check if directory is empty and delete it
                parent_dir = video_path.parent
                try:
                    if parent_dir.is_dir() and not any(parent_dir.iterdir()):
                        parent_dir.rmdir()
                except Exception:
                    pass
                return True
        except Exception as exc:
            logger.error("Error deleting video: %s", exc)

        return False

    async def get_video_metadata_with_history(
        self,
        video_path: Path,
        upload_history: Optional[List[Dict[str, Any]]] = None
    ) -> Optional[Dict[str, Any]]:
        """Get full metadata for a video file including duration and upload history.
        
        Args:
            video_path: Path to the video file
            upload_history: Optional list of upload history entries
            
        Returns:
            Dictionary with full video metadata or None if file doesn't exist
        """
        if not video_path.exists():
            return None
        
        try:
            stat = video_path.stat()
            file_size_bytes = stat.st_size
            created_at = datetime.utcfromtimestamp(stat.st_ctime)
            modified_at = datetime.utcfromtimestamp(stat.st_mtime)
            
            # Get video duration using ffprobe
            duration_seconds = get_video_duration(video_path)
            
            # Determine upload status from history
            upload_status = "never_uploaded"
            if upload_history:
                has_success = any(entry.get("status") == "success" for entry in upload_history)
                has_failed = any(entry.get("status") == "failed" for entry in upload_history)
                
                if has_success and has_failed:
                    upload_status = "partially_uploaded"
                elif has_success:
                    upload_status = "uploaded"
                elif has_failed:
                    upload_status = "failed"
            
            return {
                "filename": video_path.name,
                "file_size_bytes": file_size_bytes,
                "file_size_formatted": format_file_size(file_size_bytes),
                "duration_seconds": duration_seconds,
                "duration_formatted": format_duration(duration_seconds),
                "source_folder": video_path.parent.name,
                "created_at": created_at,
                "modified_at": modified_at,
                "upload_status": upload_status,
                "upload_history": upload_history or [],
                "thumbnail_url": None  # Thumbnails not implemented yet
            }
        except Exception as exc:
            logger.error(f"Error getting video metadata for {video_path}: {exc}")
            return None

    async def get_folders_with_stats(self) -> List[Dict[str, Any]]:
        """Get all folders with video counts and total sizes.
        
        Returns:
            List of folder dictionaries with statistics
        """
        folders = []
        
        if not self.results_dir.exists():
            return folders
        
        try:
            for subreddit_dir in self.results_dir.iterdir():
                if not subreddit_dir.is_dir():
                    continue
                
                # Skip hidden directories
                if subreddit_dir.name.startswith('.'):
                    continue
                
                video_files = list(subreddit_dir.glob("*.mp4"))
                if not video_files:
                    continue
                
                total_size = 0
                last_modified = None
                
                for video_file in video_files:
                    try:
                        stat = video_file.stat()
                        total_size += stat.st_size
                        file_modified = datetime.utcfromtimestamp(stat.st_mtime)
                        if last_modified is None or file_modified > last_modified:
                            last_modified = file_modified
                    except Exception:
                        continue
                
                folders.append({
                    "name": subreddit_dir.name,
                    "path": str(subreddit_dir),
                    "video_count": len(video_files),
                    "total_size_bytes": total_size,
                    "total_size_formatted": format_file_size(total_size),
                    "last_modified": last_modified
                })
            
            # Sort by name
            folders.sort(key=lambda x: x["name"])
            
        except Exception as exc:
            logger.error(f"Error getting folders with stats: {exc}")
        
        return folders

    async def get_explorer_videos(
        self,
        sort_by: str = "modified_at",
        sort_order: str = "desc",
        filter_folder: Optional[str] = None,
        filter_status: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        per_page: int = 50,
        upload_history_service: Optional[Any] = None
    ) -> Dict[str, Any]:
        """Get paginated list of videos with extended metadata for explorer view.
        
        Args:
            sort_by: Field to sort by (filename, file_size_bytes, duration_seconds, created_at, modified_at)
            sort_order: Sort order ('asc' or 'desc')
            filter_folder: Filter by source folder name
            filter_status: Filter by upload status
            search: Search string for filename
            page: Page number (1-based)
            per_page: Items per page
            upload_history_service: Upload history service instance
            
        Returns:
            Dictionary with videos list, pagination info, and folders list
        """
        videos = []
        
        if not self.results_dir.exists():
            return {
                "videos": [],
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total_pages": 0,
                    "total_count": 0
                },
                "folders": [],
                "total_count": 0,
                "filtered_count": 0
            }
        
        try:
            # Collect all videos
            all_videos = []
            
            for subreddit_dir in self.results_dir.iterdir():
                if not subreddit_dir.is_dir():
                    continue
                
                # Skip hidden directories
                if subreddit_dir.name.startswith('.'):
                    continue
                
                # Apply folder filter
                if filter_folder and subreddit_dir.name != filter_folder:
                    continue
                
                for video_file in subreddit_dir.glob("*.mp4"):
                    # Apply search filter
                    if search and search.lower() not in video_file.name.lower():
                        continue
                    
                    video_id = f"{subreddit_dir.name}:{video_file.stem}"
                    
                    # Get upload history
                    upload_history = []
                    if upload_history_service:
                        upload_history = upload_history_service.get_upload_history(video_id)
                    
                    # Get metadata
                    metadata = await self.get_video_metadata_with_history(video_file, upload_history)
                    if metadata:
                        metadata["id"] = video_id
                        all_videos.append(metadata)
            
            # Apply status filter
            if filter_status:
                all_videos = [v for v in all_videos if v.get("upload_status") == filter_status]
            
            # Sort videos
            reverse = sort_order.lower() == "desc"
            sort_field = sort_by
            
            # Handle None values in sorting
            def sort_key(video):
                val = video.get(sort_field)
                if val is None:
                    # Put None values at the end
                    return (1, "")
                return (0, val)
            
            all_videos.sort(key=sort_key, reverse=reverse)
            
            # Get folders for response
            folders = await self.get_folders_with_stats()
            
            # Paginate
            total_count = len(all_videos)
            start_idx = (page - 1) * per_page
            end_idx = start_idx + per_page
            paginated_videos = all_videos[start_idx:end_idx]
            
            total_pages = (total_count + per_page - 1) // per_page if per_page > 0 else 0
            
            return {
                "videos": paginated_videos,
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total_pages": total_pages,
                    "total_count": total_count
                },
                "folders": folders,
                "total_count": total_count,
                "filtered_count": total_count
            }
            
        except Exception as exc:
            logger.error(f"Error getting explorer videos: {exc}")
            return {
                "videos": [],
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total_pages": 0,
                    "total_count": 0
                },
                "folders": [],
                "total_count": 0,
                "filtered_count": 0
            }
