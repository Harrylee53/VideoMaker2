"""Upload history service - JSON-based storage for video upload tracking."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, TYPE_CHECKING
import asyncio
from threading import Lock

if TYPE_CHECKING:
    from backend.services.config_service import ConfigService

from backend.services.base_service import BaseService

logger = logging.getLogger("backend.upload_history_service")


class UploadHistoryService(BaseService):
    """Service for tracking video upload history using JSON storage."""

    def __init__(self, config_service: Optional[ConfigService] = None, results_dir: Optional[Path] = None) -> None:
        """Initialize the UploadHistoryService.
        
        Args:
            config_service: Configuration service instance
            results_dir: Optional results directory path (defaults to cwd/results)
        """
        super().__init__(config_service=config_service)
        logger.info("[UploadHistoryService] Initializing UploadHistoryService")
        
        # Determine results directory
        if results_dir:
            self.results_dir = results_dir
        else:
            override = os.getenv("VIDEOMAKER2_RESULTS_DIR")
            if override:
                self.results_dir = Path(override).expanduser().resolve()
            else:
                from backend.utils.user_data import resolve_user_data_paths

                self.results_dir = resolve_user_data_paths().results_dir
        
        # History file path
        self.history_file = self.results_dir / ".upload_history.json"
        
        # Thread lock for file operations
        self._lock = Lock()
        
        # In-memory cache
        self._history_cache: Dict[str, List[Dict[str, Any]]] = {}
        self._cache_loaded = False
        
        logger.info(f"[UploadHistoryService] History file: {self.history_file}")

    def _ensure_history_file(self) -> None:
        """Ensure the history file exists with proper structure."""
        if not self.history_file.exists():
            # Ensure parent directory exists
            self.history_file.parent.mkdir(parents=True, exist_ok=True)
            self._write_history({})

    def _read_history(self) -> Dict[str, List[Dict[str, Any]]]:
        """Read upload history from JSON file.
        
        Returns:
            Dictionary mapping video IDs to list of upload entries
        """
        try:
            if not self.history_file.exists():
                return {}
            
            with open(self.history_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except json.JSONDecodeError as e:
            logger.error(f"[UploadHistoryService] Error decoding history file: {e}")
            return {}
        except Exception as e:
            logger.error(f"[UploadHistoryService] Error reading history file: {e}")
            return {}

    def _write_history(self, data: Dict[str, List[Dict[str, Any]]]) -> None:
        """Write upload history to JSON file.
        
        Args:
            data: Dictionary mapping video IDs to list of upload entries
        """
        try:
            # Ensure parent directory exists
            self.history_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"[UploadHistoryService] Error writing history file: {e}")

    def _load_cache(self) -> None:
        """Load history into memory cache if not already loaded."""
        if not self._cache_loaded:
            with self._lock:
                if not self._cache_loaded:
                    self._history_cache = self._read_history()
                    self._cache_loaded = True

    def get_upload_history(self, video_id: str) -> List[Dict[str, Any]]:
        """Get upload history for a specific video.
        
        Args:
            video_id: The unique video identifier
            
        Returns:
            List of upload history entries for the video
        """
        self._load_cache()
        return self._history_cache.get(video_id, [])

    def record_upload(
        self,
        video_id: str,
        platform: str,
        status: str,
        error_message: Optional[str] = None
    ) -> Dict[str, Any]:
        """Record an upload attempt for a video.
        
        Args:
            video_id: The unique video identifier
            platform: Target platform (e.g., 'youtube', 'tiktok')
            status: Upload status ('success', 'failed', 'pending')
            error_message: Optional error message if upload failed
            
        Returns:
            The created upload history entry
        """
        with self._lock:
            # Ensure cache is loaded
            self._load_cache()
            
            # Create new entry
            entry = {
                "platform": platform,
                "uploaded_at": datetime.utcnow().isoformat(),
                "status": status,
                "error_message": error_message
            }
            
            # Add to history
            if video_id not in self._history_cache:
                self._history_cache[video_id] = []
            
            self._history_cache[video_id].append(entry)
            
            # Persist to file
            self._write_history(self._history_cache)
            
            logger.info(f"[UploadHistoryService] Recorded upload for {video_id}: {platform} - {status}")
            
            return entry

    def get_videos_with_upload_status(self, video_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        """Get upload status for multiple videos.
        
        Args:
            video_ids: List of video identifiers
            
        Returns:
            Dictionary mapping video IDs to upload status info
        """
        self._load_cache()
        
        result = {}
        for video_id in video_ids:
            history = self._history_cache.get(video_id, [])
            result[video_id] = self._compute_upload_status(history)
        
        return result

    def _compute_upload_status(self, history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Compute overall upload status from history.
        
        Args:
            history: List of upload history entries
            
        Returns:
            Dictionary with 'status' and 'platforms' keys
        """
        if not history:
            return {
                "status": "never_uploaded",
                "platforms": []
            }
        
        # Get unique platforms
        platforms = list(set(entry.get("platform") for entry in history if entry.get("platform")))
        
        # Determine overall status
        has_success = any(entry.get("status") == "success" for entry in history)
        has_failed = any(entry.get("status") == "failed" for entry in history)
        has_pending = any(entry.get("status") == "pending" for entry in history)
        
        if has_pending:
            status = "pending"
        elif has_success and has_failed:
            status = "partially_uploaded"
        elif has_success:
            status = "uploaded"
        elif has_failed:
            status = "failed"
        else:
            status = "never_uploaded"
        
        return {
            "status": status,
            "platforms": platforms
        }

    def get_upload_status_enum(self, video_id: str) -> str:
        """Get the upload status enum value for a video.
        
        Args:
            video_id: The unique video identifier
            
        Returns:
            Upload status string: 'never_uploaded', 'uploaded', 'partially_uploaded', or 'failed'
        """
        history = self.get_upload_history(video_id)
        status_info = self._compute_upload_status(history)
        return status_info["status"]

    def clear_history(self, video_id: Optional[str] = None) -> Dict[str, Any]:
        """Clear upload history.
        
        Args:
            video_id: Optional specific video ID to clear. If None, clears all history.
            
        Returns:
            Dictionary with success status and count of cleared entries
        """
        with self._lock:
            self._load_cache()
            
            if video_id:
                # Clear specific video
                count = len(self._history_cache.get(video_id, []))
                if video_id in self._history_cache:
                    del self._history_cache[video_id]
                self._write_history(self._history_cache)
                logger.info(f"[UploadHistoryService] Cleared history for {video_id}: {count} entries")
                return {"success": True, "cleared_count": count}
            else:
                # Clear all
                count = sum(len(entries) for entries in self._history_cache.values())
                self._history_cache = {}
                self._write_history(self._history_cache)
                logger.info(f"[UploadHistoryService] Cleared all history: {count} entries")
                return {"success": True, "cleared_count": count}

    def get_successful_platforms(self, video_id: str) -> List[str]:
        """Get list of platforms where video was successfully uploaded.
        
        Args:
            video_id: The unique video identifier
            
        Returns:
            List of platform names with successful uploads
        """
        history = self.get_upload_history(video_id)
        return list(set(
            entry.get("platform") 
            for entry in history 
            if entry.get("status") == "success" and entry.get("platform")
        ))

    def get_failed_platforms(self, video_id: str) -> List[str]:
        """Get list of platforms where video upload failed.
        
        Args:
            video_id: The unique video identifier
            
        Returns:
            List of platform names with failed uploads
        """
        history = self.get_upload_history(video_id)
        return list(set(
            entry.get("platform") 
            for entry in history 
            if entry.get("status") == "failed" and entry.get("platform")
        ))
