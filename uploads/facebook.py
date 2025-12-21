"""
Facebook Graph API upload adapter.
"""

import time
from pathlib import Path
from typing import Dict, Any, Optional

import requests

from uploads.base import BaseUploadAdapter
from uploads.models import UploadJob, UploadStatus
from uploads.exceptions import (
    AuthenticationError, ValidationError, FileError,
    PlatformError, QuotaExceededError, NetworkError
)


class FacebookAdapter(BaseUploadAdapter):
    """
    Facebook upload adapter using Graph API.
    
    Handles OAuth authentication and resumable video uploads.
    """
    
    # Facebook Graph API endpoints
    GRAPH_API_VERSION = "v18.0"
    BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"
    
    # File size limits
    MAX_FILE_SIZE = 10 * 1024 * 1024 * 1024  # 10 GB
    CHUNK_SIZE = 4 * 1024 * 1024  # 4 MB chunks for resumable upload
    
    def __init__(self, config: Dict[str, Any], event_callback: Optional[callable] = None):
        """
        Initialize Facebook adapter.
        
        Args:
            config: Facebook configuration from UploadConfig
            event_callback: Optional callback for events
        """
        super().__init__(config, event_callback)
        self.page_id = None
    
    @property
    def platform_name(self) -> str:
        """Return platform name."""
        return "facebook"

    def _get_page_access_token_path(self) -> str:
        """Return the configured path for the page access token file."""
        return self.config.get("page_access_token_path") or self.config.get(
            "access_token_path",
            "secrets/facebook_access_token.txt",
        )

    def _get_user_access_token_path(self) -> str:
        """Return the configured path for the user access token file."""
        return self.config.get(
            "user_access_token_path",
            "secrets/facebook_user_access_token.txt",
        )

    def _fetch_page_access_token(self, user_access_token: str) -> str:
        """Fetch a page access token using a long-lived user access token."""
        response = requests.get(
            f"{self.BASE_URL}/{self.page_id}",
            params={
                "fields": "access_token,name,id",
                "access_token": user_access_token,
            },
            timeout=10,
        )
        response.raise_for_status()
        data = response.json() or {}
        return data.get("access_token", "")

    def _verify_page_access(self, page_access_token: str) -> Dict[str, Any]:
        """Verify the page access token can access the configured page."""
        response = requests.get(
            f"{self.BASE_URL}/{self.page_id}",
            params={"access_token": page_access_token, "fields": "id,name"},
            timeout=10,
        )
        response.raise_for_status()
        return response.json() or {}

    def authenticate(self) -> bool:
        """
        Authenticate with Facebook using a page access token.

        Supports cross-account page uploads by optionally using a long-lived user
        token (user_access_token_path) to mint/refresh the page access token.

        Returns:
            True if authentication succeeded

        Raises:
            AuthenticationError: If authentication fails
        """
        try:
            page_id_value = self.config.get("page_id")
            self.page_id = str(page_id_value).strip() if page_id_value is not None else ""
            if not self.page_id:
                raise AuthenticationError(
                    "Facebook page_id not configured",
                    platform="facebook",
                )

            page_token_path = self._get_page_access_token_path()
            page_access_token = self._read_token_file(page_token_path)

            user_token_path = self._get_user_access_token_path()
            user_access_token = self._read_token_file(user_token_path)

            if not page_access_token and user_access_token:
                page_access_token = self._fetch_page_access_token(user_access_token)
                if page_access_token:
                    self._write_token_file(page_token_path, page_access_token)

            if not page_access_token:
                raise AuthenticationError(
                    "Facebook page access token not found. Please configure access_token_path or run credential automation.",
                    platform="facebook",
                )

            self._auth_token = page_access_token

            try:
                page_info = self._verify_page_access(page_access_token)
            except requests.exceptions.RequestException:
                if user_access_token:
                    refreshed_page_token = self._fetch_page_access_token(user_access_token)
                    if refreshed_page_token:
                        self._write_token_file(page_token_path, refreshed_page_token)
                        self._auth_token = refreshed_page_token
                        page_info = self._verify_page_access(refreshed_page_token)
                    else:
                        raise
                else:
                    raise

            if page_info.get("name"):
                self.config["page_name"] = page_info["name"]

            self._authenticated = True
            return True

        except AuthenticationError:
            raise
        except requests.exceptions.RequestException as e:
            raise AuthenticationError(
                f"Facebook authentication failed: {str(e)}",
                platform="facebook",
            ) from e
        except Exception as e:
            raise AuthenticationError(
                f"Facebook authentication error: {str(e)}",
                platform="facebook",
            ) from e
    
    def refresh_token(self) -> bool:
        """Refresh the stored page access token using the long-lived user token."""
        try:
            page_id_value = self.config.get("page_id")
            page_id = str(page_id_value).strip() if page_id_value is not None else ""
            if not page_id:
                return False

            user_access_token = self._read_token_file(self._get_user_access_token_path())
            if not user_access_token:
                return False

            self.page_id = page_id
            refreshed_page_token = self._fetch_page_access_token(user_access_token)
            if not refreshed_page_token:
                return False

            self._auth_token = refreshed_page_token
            self._write_token_file(self._get_page_access_token_path(), refreshed_page_token)
            return True

        except Exception:
            return False
    
    def prepare_payload(self, job: UploadJob) -> Dict[str, Any]:
        """
        Prepare Facebook video metadata payload.
        
        Args:
            job: Upload job
            
        Returns:
            Metadata dictionary for Facebook API
            
        Raises:
            ValidationError: If job data is invalid
        """
        # Validate visibility
        visibility = job.visibility.upper()
        valid_privacy = ["EVERYONE", "ALL_FRIENDS", "FRIENDS_OF_FRIENDS", "SELF", "CUSTOM"]
        if visibility not in valid_privacy:
            # Try to map common values
            privacy_map = {
                "PUBLIC": "EVERYONE",
                "FRIENDS": "ALL_FRIENDS",
                "PRIVATE": "SELF"
            }
            visibility = privacy_map.get(visibility, "EVERYONE")
        
        # Build metadata
        metadata = {
            "title": job.title[:255],  # Facebook title max 255 chars
            "description": job.description[:8000],  # Facebook description max ~8000 chars
            "privacy": {"value": visibility},
            "published": True
        }
        
        # Add tags if supported
        if job.tags:
            metadata["tags"] = ",".join(job.tags[:50])  # Limit tags
        
        return metadata
    
    def _init_resumable_upload(self, job: UploadJob, file_size: int) -> str:
        """
        Initialize resumable upload session.
        
        Args:
            job: Upload job
            file_size: Size of video file in bytes
            
        Returns:
            Upload session ID
        """
        response = requests.post(
            f"{self.BASE_URL}/{self.page_id}/videos",
            data={
                "access_token": self._auth_token,
                "upload_phase": "start",
                "file_size": file_size
            },
            timeout=30
        )
        
        response.raise_for_status()
        data = response.json()
        
        upload_session_id = data.get("upload_session_id")
        if not upload_session_id:
            raise PlatformError(
                "Failed to initialize Facebook upload session",
                platform="facebook"
            )
        
        return upload_session_id
    
    def _upload_chunk(self, upload_session_id: str, chunk_data: bytes, 
                     start_offset: int, file_path: str) -> None:
        """
        Upload a chunk of video data.
        
        Args:
            upload_session_id: Upload session ID
            chunk_data: Chunk data to upload
            start_offset: Starting byte offset
            file_path: Path to video file
        """
        with open(file_path, "rb") as f:
            f.seek(start_offset)
            
            response = requests.post(
                f"{self.BASE_URL}/{self.page_id}/videos",
                data={
                    "access_token": self._auth_token,
                    "upload_phase": "transfer",
                    "start_offset": start_offset,
                    "upload_session_id": upload_session_id
                },
                files={"video_file_chunk": chunk_data},
                timeout=120
            )
            
            response.raise_for_status()
    
    def _finish_upload(self, upload_session_id: str, metadata: Dict) -> Dict[str, Any]:
        """
        Finalize upload and publish video.
        
        Args:
            upload_session_id: Upload session ID
            metadata: Video metadata
            
        Returns:
            Dictionary with video_id and permalink
        """
        finish_data = {
            "access_token": self._auth_token,
            "upload_phase": "finish",
            "upload_session_id": upload_session_id,
            **metadata
        }
        
        response = requests.post(
            f"{self.BASE_URL}/{self.page_id}/videos",
            data=finish_data,
            timeout=60
        )
        
        response.raise_for_status()
        data = response.json()
        
        video_id = data.get("id")
        if not video_id:
            raise PlatformError(
                "Failed to finalize Facebook upload",
                platform="facebook"
            )
        
        # Construct permalink
        permalink = f"https://www.facebook.com/{video_id}"
        
        return {
            "platform_id": video_id,
            "platform_url": permalink
        }
    
    def upload(self, job: UploadJob) -> Dict[str, Any]:
        """
        Upload video to Facebook using resumable upload.
        
        Args:
            job: Upload job
            
        Returns:
            Dictionary with video_id and permalink
            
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
        
        try:
            # Initialize resumable upload
            upload_session_id = self._init_resumable_upload(job, file_size)
            
            job.status = UploadStatus.UPLOADING
            self._emit_event("upload_start", job, {"file_size": file_size})
            
            # Upload in chunks
            bytes_uploaded = 0
            
            with open(job.video_path, "rb") as video_file:
                while bytes_uploaded < file_size:
                    # Read chunk
                    chunk = video_file.read(self.CHUNK_SIZE)
                    if not chunk:
                        break
                    
                    # Upload chunk
                    self._upload_chunk(
                        upload_session_id,
                        chunk,
                        bytes_uploaded,
                        job.video_path
                    )
                    
                    bytes_uploaded += len(chunk)
                    
                    # Update progress
                    progress = (bytes_uploaded / file_size) * 100
                    job.update_progress(
                        bytes_uploaded,
                        file_size,
                        f"Uploading: {progress:.1f}%"
                    )
                    self._emit_event("progress", job, {"percentage": progress})
            
            # Finalize upload
            job.status = UploadStatus.PROCESSING
            self._emit_event("processing", job, {"message": "Finalizing upload..."})
            
            result = self._finish_upload(upload_session_id, metadata)
            
            self._emit_event("upload_complete", job, result)
            
            return result
            
        except requests.exceptions.RequestException as e:
            if isinstance(e, requests.exceptions.HTTPError):
                status_code = e.response.status_code
                
                # Check for authentication errors
                if status_code == 401:
                    raise AuthenticationError(
                        "Facebook authentication expired",
                        platform="facebook"
                    )
                
                # Check for rate limiting
                if status_code == 429:
                    raise QuotaExceededError(
                        "Facebook rate limit exceeded. Try again later."
                    )
                
                # Server errors are retryable
                if status_code >= 500:
                    raise NetworkError(
                        f"Facebook server error: {status_code}",
                        retryable=True
                    )
            
            raise NetworkError(
                f"Network error during Facebook upload: {str(e)}",
                retryable=True
            )
            
        except Exception as e:
            raise PlatformError(
                f"Unexpected error during Facebook upload: {str(e)}",
                platform="facebook"
            )
