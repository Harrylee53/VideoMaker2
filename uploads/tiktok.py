"""
TikTok API upload adapter.
"""

import json
import logging
import time
from pathlib import Path
from typing import Dict, Any, Optional

import requests

logger = logging.getLogger(__name__)

from uploads.base import BaseUploadAdapter
from uploads.models import UploadJob, UploadStatus
from uploads.exceptions import (
    AuthenticationError, ValidationError, FileError,
    PlatformError, QuotaExceededError, NetworkError
)


class TikTokAdapter(BaseUploadAdapter):
    """
    TikTok upload adapter using TikTok for Business API.
    
    Handles session-based authentication and video uploads.
    """
    
    # TikTok API endpoints
    BASE_URL = "https://open-api.tiktok.com"
    UPLOAD_INIT_URL = f"{BASE_URL}/share/video/upload/"
    
    # File size limits
    MAX_FILE_SIZE = 287 * 1024 * 1024  # 287 MB
    
    def __init__(self, config: Dict[str, Any], event_callback: Optional[callable] = None):
        """
        Initialize TikTok adapter.
        
        Args:
            config: TikTok configuration from UploadConfig
            event_callback: Optional callback for events
        """
        super().__init__(config, event_callback)
        self.session = requests.Session()
    
    @property
    def platform_name(self) -> str:
        """Return platform name."""
        return "tiktok"
    
    def authenticate(self) -> bool:
        """
        Authenticate with TikTok using session ID.
        
        Returns:
            True if authentication succeeded
            
        Raises:
            AuthenticationError: If authentication fails
        """
        try:
            # Read session ID from file
            session_id_path = self.config.get("session_id_path", "secrets/tiktok_session.txt")
            session_id = self._read_token_file(session_id_path)
            
            if not session_id:
                raise AuthenticationError(
                    "TikTok session ID not found. Please configure session_id_path.",
                    platform="tiktok"
                )
            
            # Set session cookie
            self.session.cookies.set("sessionid", session_id)
            self._auth_token = session_id
            self._authenticated = True
            
            return True
            
        except Exception as e:
            raise AuthenticationError(
                f"TikTok authentication failed: {str(e)}",
                platform="tiktok"
            )
    
    def refresh_token(self) -> bool:
        """
        Refresh authentication token.
        
        For TikTok, session IDs are long-lived and don't need refreshing.
        
        Returns:
            True (no-op for TikTok)
        """
        logger.warning("TikTok token refresh is not implemented - session IDs are long-lived")
        return True
    
    def prepare_payload(self, job: UploadJob) -> Dict[str, Any]:
        """
        Prepare TikTok video metadata payload.
        
        Args:
            job: Upload job
            
        Returns:
            Metadata dictionary for TikTok API
            
        Raises:
            ValidationError: If job data is invalid
        """
        # Validate visibility
        visibility = job.visibility.lower()
        if visibility not in ["public", "friends", "private"]:
            raise ValidationError(
                f"Invalid visibility: {visibility}. Must be public, friends, or private",
                field="visibility"
            )
        
        # Map visibility to TikTok privacy level
        privacy_map = {
            "public": "PUBLIC_TO_EVERYONE",
            "friends": "MUTUAL_FOLLOW_FRIENDS",
            "private": "SELF_ONLY"
        }
        
        # Prepare hashtags
        max_hashtags = self.config.get("max_hashtags", 8)
        default_hashtags = self.config.get("default_hashtags", [])
        hashtags = (job.tags + default_hashtags)[:max_hashtags]
        
        # Format caption with hashtags
        caption = job.description[:2200]  # TikTok caption max ~2200 chars
        if hashtags:
            hashtag_str = " ".join([f"#{tag}" for tag in hashtags])
            # Ensure total length doesn't exceed limit
            if len(caption) + len(hashtag_str) + 1 > 2200:
                caption = caption[:2200 - len(hashtag_str) - 1]
            caption = f"{caption} {hashtag_str}"
        
        # Build metadata
        metadata = {
            "title": caption,
            "privacy_level": privacy_map[visibility],
            "disable_duet": not self.config.get("duet_enabled", False),
            "disable_stitch": not self.config.get("stitch_enabled", False),
            "disable_comment": False,
            "video_cover_timestamp_ms": 1000  # Use frame at 1 second as cover
        }
        
        return metadata
    
    def upload(self, job: UploadJob) -> Dict[str, Any]:
        """
        Upload video to TikTok.
        
        Args:
            job: Upload job
            
        Returns:
            Dictionary with video_id and video_url (may be empty if processing)
            
        Raises:
            UploadException: If upload fails
        """
        # Validate file
        if not self.validate_file(job.video_path):
            raise FileError(
                f"Video file not found or invalid: {job.video_path}",
                file_path=job.video_path
            )
        
        file_size = self.get_file_size(job.video_path)
        
        # Check file size limit
        if file_size > self.MAX_FILE_SIZE:
            raise ValidationError(
                f"Video file too large: {file_size} bytes. Maximum: {self.MAX_FILE_SIZE} bytes",
                field="video_file"
            )
        
        job.status = UploadStatus.PREPARING
        self._emit_event("preparing", job)
        
        # Prepare metadata
        metadata = self.prepare_payload(job)
        
        job.status = UploadStatus.UPLOADING
        self._emit_event("upload_start", job, {"file_size": file_size})
        
        try:
            # Open video file
            with open(job.video_path, "rb") as video_file:
                # Prepare multipart upload
                files = {
                    "video": (Path(job.video_path).name, video_file, "video/mp4")
                }
                
                # Upload video
                response = self.session.post(
                    self.UPLOAD_INIT_URL,
                    data=metadata,
                    files=files,
                    timeout=300  # 5 minute timeout for upload
                )
                
                response.raise_for_status()
                result = response.json()
                
                # Check response
                if result.get("status_code") != 0:
                    error_msg = result.get("status_msg", "Unknown error")
                    raise PlatformError(
                        f"TikTok upload failed: {error_msg}",
                        platform="tiktok",
                        error_code=str(result.get("status_code"))
                    )
                
                data = result.get("data", {})
                video_id = data.get("share_id", "")
                
                username = self.config.get("username", "")
                if username and video_id:
                    video_url = f"https://www.tiktok.com/@{username}/video/{video_id}"
                else:
                    video_url = ""
                
                job.update_progress(
                    file_size,
                    file_size,
                    "Upload complete, processing..."
                )
                
                job.status = UploadStatus.PROCESSING
                self._emit_event("processing", job, {
                    "message": "Video uploaded successfully, awaiting TikTok processing"
                })
                
                self._emit_event("upload_complete", job, {
                    "video_id": video_id
                })
                
                return {
                    "platform_id": video_id,
                    "platform_url": video_url
                }
                
        except requests.exceptions.Timeout:
            raise NetworkError(
                "TikTok upload timed out",
                retryable=True
            )
            
        except requests.exceptions.RequestException as e:
            if isinstance(e, requests.exceptions.HTTPError):
                status_code = e.response.status_code
                
                # Check for authentication errors
                if status_code == 401:
                    raise AuthenticationError(
                        "TikTok authentication expired",
                        platform="tiktok"
                    )
                
                # Check for rate limiting
                if status_code == 429:
                    raise QuotaExceededError(
                        "TikTok rate limit exceeded. Try again later."
                    )
                
                # Server errors are retryable
                if status_code >= 500:
                    raise NetworkError(
                        f"TikTok server error: {status_code}",
                        retryable=True
                    )
            
            raise NetworkError(
                f"Network error during TikTok upload: {str(e)}",
                retryable=True
            )
            
        except Exception as e:
            raise PlatformError(
                f"Unexpected error during TikTok upload: {str(e)}",
                platform="tiktok"
            )
