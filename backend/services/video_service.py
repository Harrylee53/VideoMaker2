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
import sqlite3
import threading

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
        self._metadata_semaphore = asyncio.Semaphore(4)
        media_index_override = os.getenv("VIDEOMAKER2_MEDIA_INDEX")
        if media_index_override:
            media_index_path = Path(media_index_override)
        else:
            from backend.utils.user_data import resolve_user_data_paths

            media_index_path = resolve_user_data_paths().media_index_path
        self._media_index_path = Path(
            media_index_path
        ).resolve()
        self._media_index_lock = threading.Lock()
        self._initialize_media_index()
        
        # Initialize history file path
        self._history_file = self._get_history_file_path()
        
        # Load existing history from disk
        self._load_history_from_disk()

    def _initialize_media_index(self) -> None:
        """Create the persistent media metadata index if needed."""
        self._media_index_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._media_index_path) as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS media (
                    path TEXT PRIMARY KEY,
                    video_id TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    modification_time REAL NOT NULL,
                    duration REAL,
                    upload_state TEXT NOT NULL DEFAULT 'never_uploaded',
                    thumbnail_url TEXT,
                    indexed_at TEXT NOT NULL
                )
                """
            )

    def _get_indexed_duration_sync(self, video_path: Path, size: int, mtime: float) -> Optional[float]:
        """Return cached duration, probing only a new or changed file."""
        path_key = str(video_path.resolve())
        with self._media_index_lock, sqlite3.connect(self._media_index_path) as connection:
            row = connection.execute(
                "SELECT duration, size, modification_time FROM media WHERE path = ?",
                (path_key,),
            ).fetchone()
        if row and int(row[1]) == size and float(row[2]) == mtime:
            return row[0]

        duration = get_video_duration(video_path)
        video_id = f"{video_path.parent.name}:{video_path.stem}"
        with self._media_index_lock, sqlite3.connect(self._media_index_path) as connection:
            connection.execute(
                """
                INSERT INTO media (
                    path, video_id, size, modification_time, duration, indexed_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET
                    video_id = excluded.video_id,
                    size = excluded.size,
                    modification_time = excluded.modification_time,
                    duration = excluded.duration,
                    indexed_at = excluded.indexed_at
                """,
                (path_key, video_id, size, mtime, duration, datetime.utcnow().isoformat()),
            )
        return duration

    def _update_index_state(self, video_path: Path, upload_state: str) -> None:
        """Persist the latest derived upload state for indexed media."""
        with self._media_index_lock, sqlite3.connect(self._media_index_path) as connection:
            connection.execute(
                "UPDATE media SET upload_state = ? WHERE path = ?",
                (upload_state, str(video_path.resolve())),
            )

    def _get_cached_media_rows_sync(self) -> Dict[str, Dict[str, Any]]:
        """Load the lightweight portion of the media index in one query."""
        with self._media_index_lock, sqlite3.connect(self._media_index_path) as connection:
            rows = connection.execute(
                "SELECT path, size, modification_time, duration, upload_state FROM media"
            ).fetchall()
        return {
            row[0]: {
                "size": int(row[1]),
                "modification_time": float(row[2]),
                "duration": row[3],
                "upload_state": row[4],
            }
            for row in rows
        }

    def _initialize_results_dir(self) -> Path:
        """Initialize and return the results directory path."""
        override = os.getenv("VIDEOMAKER2_RESULTS_DIR")
        if override:
            path = Path(override).expanduser().resolve()
        else:
            from backend.utils.user_data import resolve_user_data_paths

            path = resolve_user_data_paths().results_dir
        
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
                            "video_path": str(video_file.resolve()),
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
        """Get indexed metadata for one library video."""
        video_path_value = self.get_video_path(video_id)
        if video_path_value is None:
            return None

        video_path = Path(video_path_value)
        metadata = await self.get_video_metadata_with_history(video_path)
        if metadata is None:
            return None
        return {"id": video_id, **metadata}

    async def get_indexed_video(
        self,
        video_id: str,
        upload_history_service: Optional[Any] = None,
    ) -> Optional[Dict[str, Any]]:
        """Return the canonical explorer metadata for one library video."""
        video_path_value = self.get_video_path(video_id)
        if video_path_value is None:
            return None

        history = []
        if upload_history_service is not None:
            history = upload_history_service.get_upload_history(video_id)

        metadata = await self.get_video_metadata_with_history(
            Path(video_path_value),
            history,
        )
        if metadata is None:
            return None
        return {"id": video_id, **metadata}

    def get_video_path(self, video_id: str) -> Optional[str]:
        """Resolve a library video ID without allowing traversal outside results."""
        if not video_id or ":" not in video_id:
            return None
        source_folder, filename_stem = video_id.split(":", 1)
        if any(part in source_folder or part in filename_stem for part in ("..", "\\", "/")):
            return None
        candidate = (self.results_dir / source_folder / f"{filename_stem}.mp4").resolve()
        try:
            candidate.relative_to(self.results_dir)
        except ValueError:
            return None
        return str(candidate) if candidate.is_file() else None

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
        encoding_profile: str = "balanced",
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
                "encoding_profile": encoding_profile,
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
            
            # Ordinary subprocess log lines carry no percentage. Preserve the
            # highest observed value so progress never jumps back to zero.
            previous_percentage = int(entry.get("percentage") or 0)
            entry["percentage"] = max(
                previous_percentage,
                int(max(0, min(100, percentage))),
            )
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

    async def wait_for_generation(self, job_id: str) -> None:
        """Wait for an active generation job and propagate its failure."""
        task = self._jobs.get(job_id)
        if task is None:
            record = self._find_generation(job_id)
            if record and record.get("status") == "success":
                return
            error = record.get("error") if record else None
            raise RuntimeError(error or "Generation job is no longer available")
        await task

    def get_generation_state(self, job_id: str) -> Dict[str, Any]:
        """Return a read-only progress snapshot for workflow orchestration."""
        record = self._find_generation(job_id) or {}
        return {
            "active": job_id in self._jobs,
            "status": record.get("status"),
            "completed_count": int(record.get("completed_count") or 0),
            "error": record.get("error"),
        }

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
            from backend.utils.user_data import resolve_user_data_paths

            data_dir = resolve_user_data_paths().data_dir
        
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

        # Parallel workers tag every line so progress from simultaneous videos
        # is not incorrectly attributed to the first item in the queue.
        tagged_line = re.match(r'^\[VIDEO:(\d+)/(\d+)\]\s?(.*)$', line_str)
        if tagged_line:
            current_video = int(tagged_line.group(1))
            total_videos = int(tagged_line.group(2))
            line_str = tagged_line.group(3)

        stage_start = re.match(r"^STAGE_START:\s*([a-z_]+)$", line_str, re.IGNORECASE)
        stage_timing = re.match(
            r"^STAGE_TIMING:\s*([a-z_]+)\s+(\d+)$",
            line_str,
            re.IGNORECASE,
        )
        stage_labels = {
            "reddit": "Fetching Reddit post",
            "tts": "Generating narration",
            "screenshots": "Creating screenshots",
            "background": "Preparing background",
            "render": "Encoding final video",
        }

        # Match the specific render marker before the generic PROGRESS marker;
        # ``RENDER_PROGRESS`` contains the latter as a substring.
        if stage_start:
            stage = stage_start.group(1).lower()
            message = stage_labels.get(stage, stage.replace("_", " ").title())
        elif stage_timing:
            stage = stage_timing.group(1).lower()
            duration_ms = int(stage_timing.group(2))
            label = stage_labels.get(stage, stage.replace("_", " ").title())
            message = f"{label} finished in {duration_ms / 1000:.1f}s"
        elif "RENDER_PROGRESS:" in line_str:
            try:
                render_percentage = float(line_str.split("RENDER_PROGRESS:", 1)[1].strip())
                percentage = min(
                    99,
                    70 + round(max(0.0, min(100.0, render_percentage)) * 0.29),
                )
                message = f"Rendering video: {render_percentage:.0f}%"
            except (TypeError, ValueError, IndexError):
                message = "Rendering video"

        # Handle intermediate PROGRESS messages (give feedback but don't update percentage)
        elif "PROGRESS:" in line_str:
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

    def _parse_stage_event(
        self,
        line_str: str,
        times_to_run: int,
    ) -> Tuple[int, Optional[str], Optional[int]]:
        """Extract a tagged stage start or completed timing from generator output."""
        current_video = 1
        tagged_line = re.match(r"^\[VIDEO:(\d+)/(\d+)\]\s?(.*)$", line_str)
        if tagged_line:
            current_video = int(tagged_line.group(1))
            line_str = tagged_line.group(3)

        started = re.match(r"^STAGE_START:\s*([a-z_]+)$", line_str, re.IGNORECASE)
        if started:
            return current_video, started.group(1).lower(), None

        completed = re.match(
            r"^STAGE_TIMING:\s*([a-z_]+)\s+(\d+)$",
            line_str,
            re.IGNORECASE,
        )
        if completed:
            return current_video, completed.group(1).lower(), int(completed.group(2))

        return current_video, None, None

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

    async def _create_generation_process(
        self,
        times_to_run: int,
        max_parallel: int = 1,
        subreddit: Optional[str] = None,
        post_id: Optional[str] = None,
        hardware_acceleration: Optional[str] = None,
        encoding_profile: str = "balanced",
    ) -> asyncio.subprocess.Process:
        """Create the video generation subprocess.
        
        Args:
            times_to_run: Number of videos to generate
            max_parallel: Number of videos to generate in parallel
            
        Returns:
            The created subprocess
        """
        # A frozen one-file app cannot execute ``python main.py``. Route the
        # child process back through the launcher's internal generation mode.
        if getattr(sys, "frozen", False):
            args = ["--mode", "generate", "--no-migration-prompt"]
            # Do not run inside PyInstaller's disposable _MEI extraction tree.
            # The active configuration, assets and results live beside the
            # application (or beside an explicitly configured config file).
            config_path_value = getattr(self.config_service, "config_path", None)
            if config_path_value:
                config_path = Path(config_path_value).expanduser().resolve()
                args.extend(["--config", str(config_path)])
                generation_cwd = config_path.parent
            else:
                generation_cwd = Path.cwd().resolve()
        else:
            args = ["-u", "main.py", "--no-migration-prompt"]
            generation_cwd = import_root
        if times_to_run > 1:
            args.extend(["--times-to-run", str(times_to_run)])
        if max_parallel > 1:
            args.extend(["--max-parallel", str(max_parallel)])
            
        # Create environment with UTF-8 encoding to fix Unicode errors on Windows
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        cpu_count = max(1, os.cpu_count() or 1)
        env["VIDEOMAKER2_FFMPEG_THREADS"] = str(
            max(1, cpu_count // max(1, max_parallel))
        )
        if subreddit:
            env["VIDEOMAKER2_SUBREDDIT_OVERRIDE"] = subreddit
        if post_id:
            env["VIDEOMAKER2_POST_ID_OVERRIDE"] = post_id
        if hardware_acceleration:
            env["VIDEOMAKER2_GPU_ENCODER"] = hardware_acceleration
        env["VIDEOMAKER2_ENCODING_PROFILE"] = encoding_profile
        credential_store = getattr(self.config_service, "credential_store", None)
        if credential_store is not None:
            for key, value in credential_store.load_account("reddit").items():
                env[f"VIDEOMAKER2_REDDIT_{key.upper()}"] = value
            tts_credentials = credential_store.load_account("tts_tiktok")
            if not tts_credentials:
                tts_credentials = credential_store.load_account("tiktok")
            session_value = (
                tts_credentials.get("tiktok_sessionid")
                or tts_credentials.get("session_id")
                or tts_credentials.get("sessionid")
            )
            if session_value:
                env["VIDEOMAKER2_TTS_TIKTOK_SESSIONID"] = session_value
        
        logger.info(f"[VideoService] Creating subprocess: {sys.executable} {' '.join(args)}")
        
        return await asyncio.create_subprocess_exec(
            sys.executable,
            *args,
            cwd=str(generation_cwd),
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
                stage_video, stage_name, stage_duration_ms = self._parse_stage_event(
                    line_str,
                    times_to_run,
                )
                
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

                if stage_name:
                    record = self._find_generation(job_id)
                    videos = record.get("videos", []) if record else []
                    if 1 <= stage_video <= len(videos):
                        entry = videos[stage_video - 1]
                        entry["current_stage"] = stage_name
                        if stage_duration_ms is not None:
                            entry.setdefault("stage_timings_ms", {})[stage_name] = stage_duration_ms
                
                # Emit websocket event
                event_payload = {
                    "job_id": job_id,
                    "current": current,
                    "total": total,
                    "percentage": percentage,
                    "message": message,
                }
                if stage_name:
                    event_payload["stage"] = stage_name
                if stage_duration_ms is not None:
                    event_payload["stage_duration_ms"] = stage_duration_ms
                await self.emit_event(
                    "generation:progress",
                    event_payload,
                )
                
                # Check for newly created videos
                if percentage >= 100:
                    await self._check_for_completed_videos(job_id, current, baseline_time)
        except Exception as exc:
            logger.error(f"[VideoService] [{job_id}] Error monitoring stdout: {exc}", exc_info=True)

    async def _monitor_stderr(self, stream: asyncio.StreamReader, job_id: str) -> Optional[str]:
        """Monitor stderr and return the last actionable error line.
        
        Args:
            stream: The stderr stream to monitor
            job_id: Job identifier
        """
        # Increase buffer limit to handle large FFmpeg error output
        stream._limit = 1024 * 1024  # 1MB buffer limit
        
        last_error: Optional[str] = None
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
                    lowered = line_str.lower()
                    if any(
                        marker in lowered
                        for marker in (
                            "error:",
                            "exception:",
                            "modulenotfounderror",
                            "packagenotfounderror",
                            "requestexception",
                        )
                    ):
                        last_error = line_str[-1200:]
        except Exception as exc:
            logger.error(f"[VideoService] [{job_id}] Error monitoring stderr: {exc}", exc_info=True)
            last_error = f"Unable to read generator error output: {exc}"
        return last_error

    async def _run_real_generation(
        self,
        job_id: str,
        video_id: str,
        times_to_run: int,
        subreddit: Optional[str] = None,
        post_id: Optional[str] = None,
        max_parallel: int = 1,
        hardware_acceleration: Optional[str] = None,
        encoding_profile: str = "balanced",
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
            process = await self._create_generation_process(
                times_to_run,
                max_parallel,
                subreddit=subreddit,
                post_id=post_id,
                hardware_acceleration=hardware_acceleration,
                encoding_profile=encoding_profile,
            )
            logger.info(f"[VideoService] [{job_id}] Subprocess started with PID={process.pid}")

            # Run monitors and wait for process
            _, stderr_detail, _ = await asyncio.gather(
                self._monitor_stdout(process.stdout, job_id, times_to_run, baseline_time),
                self._monitor_stderr(process.stderr, job_id),
                process.wait()
            )

            return_code = process.returncode
            if return_code != 0:
                detail = f" Last error: {stderr_detail}" if stderr_detail else ""
                raise RuntimeError(f"main.py failed with return code {return_code}.{detail}")

            generated_paths = [
                path
                for path in self.results_dir.rglob("*.mp4")
                if path.is_file() and path.stat().st_mtime >= baseline_time
            ]
            if len(generated_paths) < times_to_run:
                record = self._find_generation(job_id)
                last_message = ""
                if record and record.get("videos"):
                    last_message = str(record["videos"][-1].get("message", "")).strip()
                detail = f" Last message: {last_message}" if last_message else ""
                raise RuntimeError(
                    f"Generation exited without producing {times_to_run} video file(s).{detail}"
                )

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
                record["error"] = str(exc)
                videos = record.get("videos") or []
                if videos:
                    videos[-1]["status"] = "failed"
                    videos[-1]["message"] = str(exc)
                    videos[-1]["completed_at"] = datetime.now().isoformat()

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
        hardware_acceleration: Optional[str] = None,
        encoding_profile: str = "balanced",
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
            encoding_profile=encoding_profile,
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
                hardware_acceleration=hardware_acceleration,
                encoding_profile=encoding_profile,
            )
        )
        self._jobs[job_id] = task

        response = {
            "status": "generating",
            "job_id": job_id,
            "video_id": video_id,
            "video_count": int(times_to_run),
            "max_parallel": int(max_parallel),
            "encoding_profile": encoding_profile,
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
            
            # FFprobe is used only for new or modified files and never on the event loop.
            async with self._metadata_semaphore:
                duration_seconds = await asyncio.to_thread(
                    self._get_indexed_duration_sync,
                    video_path,
                    file_size_bytes,
                    stat.st_mtime,
                )
            
            # Only replace the indexed state when history was explicitly supplied.
            # Lightweight callers such as queue validation do not load history and
            # must not accidentally reset an existing uploaded/failed state.
            if upload_history is None:
                cached_rows = await asyncio.to_thread(self._get_cached_media_rows_sync)
                cached = cached_rows.get(str(video_path.resolve()), {})
                upload_status = cached.get("upload_state", "never_uploaded")
            else:
                upload_status = "never_uploaded"
                has_success = any(entry.get("status") == "success" for entry in upload_history)
                has_failed = any(entry.get("status") == "failed" for entry in upload_history)
                
                if has_success and has_failed:
                    upload_status = "partially_uploaded"
                elif has_success:
                    upload_status = "uploaded"
                elif has_failed:
                    upload_status = "failed"

                await asyncio.to_thread(self._update_index_state, video_path, upload_status)
            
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
            # Directory walking and stat calls are cheap compared with probing media.
            # Build a lightweight catalogue first, paginate it, and only then run
            # ffprobe for the handful of files that will actually be displayed.
            cached_rows = await asyncio.to_thread(self._get_cached_media_rows_sync)
            all_videos = []
            folder_stats: Dict[str, Dict[str, Any]] = {}
            
            for subreddit_dir in self.results_dir.iterdir():
                if not subreddit_dir.is_dir():
                    continue
                
                # Skip hidden directories
                if subreddit_dir.name.startswith('.'):
                    continue
                
                for video_file in subreddit_dir.glob("*.mp4"):
                    try:
                        stat = video_file.stat()
                    except OSError:
                        continue

                    stats = folder_stats.setdefault(subreddit_dir.name, {
                        "name": subreddit_dir.name,
                        "path": str(subreddit_dir),
                        "video_count": 0,
                        "total_size_bytes": 0,
                        "last_modified": None,
                    })
                    stats["video_count"] += 1
                    stats["total_size_bytes"] += stat.st_size
                    modified_at = datetime.utcfromtimestamp(stat.st_mtime)
                    if stats["last_modified"] is None or modified_at > stats["last_modified"]:
                        stats["last_modified"] = modified_at

                    if filter_folder and subreddit_dir.name != filter_folder:
                        continue

                    # Apply search filter
                    if search and search.lower() not in video_file.name.lower():
                        continue

                    video_id = f"{subreddit_dir.name}:{video_file.stem}"
                    upload_history = []
                    if upload_history_service and filter_status:
                        upload_history = upload_history_service.get_upload_history(video_id)
                    cached = cached_rows.get(str(video_file.resolve()))
                    unchanged = bool(
                        cached
                        and cached["size"] == stat.st_size
                        and cached["modification_time"] == stat.st_mtime
                    )
                    upload_status = cached.get("upload_state", "never_uploaded") if unchanged else "never_uploaded"
                    if upload_history:
                        has_success = any(item.get("status") == "success" for item in upload_history)
                        has_failed = any(item.get("status") == "failed" for item in upload_history)
                        upload_status = (
                            "partially_uploaded" if has_success and has_failed else
                            "uploaded" if has_success else
                            "failed" if has_failed else
                            "never_uploaded"
                        )
                    all_videos.append({
                        "id": video_id,
                        "path": video_file,
                        "filename": video_file.name,
                        "file_size_bytes": stat.st_size,
                        "duration_seconds": cached.get("duration") if unchanged else None,
                        "source_folder": subreddit_dir.name,
                        "created_at": datetime.utcfromtimestamp(stat.st_ctime),
                        "modified_at": modified_at,
                        "upload_status": upload_status,
                    })
            
            # Apply status filter
            if filter_status:
                allowed_statuses = {
                    status.strip() for status in filter_status.split(",") if status.strip()
                }
                all_videos = [
                    video for video in all_videos
                    if video.get("upload_status") in allowed_statuses
                ]
            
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
            
            # Paginate
            total_count = len(all_videos)
            start_idx = (page - 1) * per_page
            end_idx = start_idx + per_page
            page_entries = all_videos[start_idx:end_idx]

            # A library listing must never launch ffprobe. Cached duration is
            # useful when present; otherwise the single click-to-preview player
            # can read media metadata without loading every file in the folder.
            paginated_videos = []
            for entry in page_entries:
                history = []
                if upload_history_service:
                    history = upload_history_service.get_upload_history(entry["id"])
                upload_status = entry["upload_status"]
                if history:
                    has_success = any(item.get("status") == "success" for item in history)
                    has_failed = any(item.get("status") == "failed" for item in history)
                    upload_status = (
                        "partially_uploaded" if has_success and has_failed else
                        "uploaded" if has_success else
                        "failed" if has_failed else
                        "never_uploaded"
                    )
                paginated_videos.append({
                    "id": entry["id"],
                    "filename": entry["filename"],
                    "file_size_bytes": entry["file_size_bytes"],
                    "file_size_formatted": format_file_size(entry["file_size_bytes"]),
                    "duration_seconds": entry["duration_seconds"],
                    "duration_formatted": format_duration(entry["duration_seconds"]),
                    "source_folder": entry["source_folder"],
                    "created_at": entry["created_at"],
                    "modified_at": entry["modified_at"],
                    "upload_status": upload_status,
                    "upload_history": history,
                    "thumbnail_url": None,
                })

            folders = []
            for stats in sorted(folder_stats.values(), key=lambda item: item["name"].lower()):
                folders.append({
                    **stats,
                    "total_size_formatted": format_file_size(stats["total_size_bytes"]),
                })
            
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
