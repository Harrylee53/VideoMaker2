"""
Instagram Graph API upload adapter.
"""

import time
from typing import Dict, Any, Optional

import requests

from uploads.base import BaseUploadAdapter
from uploads.models import UploadJob, UploadStatus
from uploads.exceptions import (
    AuthenticationError, ValidationError, FileError,
    PlatformError, QuotaExceededError, NetworkError
)


class InstagramAdapter(BaseUploadAdapter):
    """
    Instagram upload adapter using Graph API for Reels.
    
    Handles OAuth authentication and two-phase upload (container creation + publish).
    """
    
    # Instagram Graph API endpoints
    GRAPH_API_VERSION = "v23.0"
    BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"
    RESUMABLE_BASE_URL = f"https://rupload.facebook.com/ig-api-upload/{GRAPH_API_VERSION}"
    
    # File size limits (Instagram Reels)
    MAX_FILE_SIZE = 1 * 1024 * 1024 * 1024  # 1 GB
    MIN_DURATION = 3  # seconds
    MAX_DURATION = 90  # seconds
    
    def __init__(self, config: Dict[str, Any], event_callback: Optional[callable] = None):
        """
        Initialize Instagram adapter.
        
        Args:
            config: Instagram configuration from UploadConfig
            event_callback: Optional callback for events
        """
        super().__init__(config, event_callback)
        self.user_id = None
    
    @property
    def platform_name(self) -> str:
        """Return platform name."""
        return "instagram"
    
    def authenticate(self) -> bool:
        """
        Authenticate with Instagram using access token.
        
        Returns:
            True if authentication succeeded
            
        Raises:
            AuthenticationError: If authentication fails
        """
        try:
            # Prefer write-only account credentials; retain legacy token files.
            token_path = self.config.get("auth_token_path", "secrets/instagram_auth_token.txt")
            access_token = (
                self.config.get("access_token")
                or self.config.get("auth_token")
                or self._read_token_file(token_path)
            )
            
            if not access_token:
                raise AuthenticationError(
                    "Instagram access token not found. Please configure auth_token_path.",
                    platform="instagram"
                )
            
            self._auth_token = access_token
            
            configured_user_id = self.config.get("business_account_id") or self.config.get("user_id")
            identity_path = str(configured_user_id).strip() if configured_user_id else "me"

            # Verify the exact professional account that will receive the Reel.
            response = requests.get(
                f"{self.BASE_URL}/{identity_path}",
                params={"access_token": access_token, "fields": "id,username"},
                timeout=10
            )
            
            response.raise_for_status()
            data = response.json()
            
            self.user_id = str(data.get("id") or configured_user_id or "").strip()
            if not self.user_id:
                raise AuthenticationError(
                    "Failed to get Instagram user ID",
                    platform="instagram"
                )
            
            self._authenticated = True
            return True
            
        except requests.exceptions.RequestException as e:
            raise AuthenticationError(
                f"Instagram authentication failed: {str(e)}",
                platform="instagram"
            )
        except Exception as e:
            raise AuthenticationError(
                f"Instagram authentication error: {str(e)}",
                platform="instagram"
            )
    
    def refresh_token(self) -> bool:
        """
        Refresh Instagram access token.
        
        Returns:
            True if refresh succeeded
            
        Raises:
            TokenRefreshError: If refresh fails
        """
        try:
            # Instagram long-lived tokens last 60 days
            # Refresh extends them by another 60 days
            response = requests.get(
                f"{self.BASE_URL}/oauth/access_token",
                params={
                    "grant_type": "ig_refresh_token",
                    "access_token": self._auth_token
                },
                timeout=10
            )
            
            response.raise_for_status()
            data = response.json()
            
            new_token = data.get("access_token")
            if new_token:
                self._auth_token = new_token
                token_path = self.config.get(
                    "auth_token_path",
                    "secrets/instagram_auth_token.txt"
                )
                self._write_token_file(token_path, new_token)
                return True
            
            return False
            
        except Exception as e:
            # Token refresh failure is not critical, token might still be valid
            return False
    
    def prepare_payload(self, job: UploadJob) -> Dict[str, Any]:
        """
        Prepare Instagram video metadata payload.
        
        Args:
            job: Upload job
            
        Returns:
            Metadata dictionary for Instagram API
            
        Raises:
            ValidationError: If job data is invalid
        """
        # Prepare hashtags
        hashtags = self.config.get("caption_hashtags", [])
        if job.tags:
            hashtags = job.tags + hashtags
        
        # Format caption with hashtags
        caption = job.description[:2200]  # Instagram caption max 2200 chars
        if hashtags:
            hashtag_str = " ".join([f"#{tag}" for tag in hashtags])
            if len(caption) + len(hashtag_str) + 1 > 2200:
                caption = caption[:2200 - len(hashtag_str) - 1]
            caption = f"{caption} {hashtag_str}"
        
        # Build metadata
        metadata = {
            "caption": caption,
            "media_type": "REELS",
            "share_to_feed": True
        }
        
        return metadata
    
    def upload(self, job: UploadJob) -> Dict[str, Any]:
        """
        Upload video to Instagram as a Reel.
        
        Uses two-phase upload:
        1. Create media container
        2. Publish container
        
        Args:
            job: Upload job
            
        Returns:
            Dictionary with media_id and permalink
            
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
        
        # Phase 1: Create media container
        try:
            job.status = UploadStatus.UPLOADING
            self._emit_event("upload_start", job, {"file_size": file_size})
            
            # Create container
            container_params = {
                "access_token": self._auth_token,
                "media_type": "REELS",
                "caption": metadata["caption"],
                "share_to_feed": metadata["share_to_feed"],
                "upload_type": "resumable",
            }
            
            response = requests.post(
                f"{self.BASE_URL}/{self.user_id}/media",
                data=container_params,
                timeout=60
            )
            
            response.raise_for_status()
            container_data = response.json()
            
            container_id = container_data.get("id")
            if not container_id:
                raise PlatformError(
                    "Failed to create Instagram media container",
                    platform="instagram"
                )

            # Transfer the local video directly to Meta's resumable upload host.
            with open(job.video_path, "rb") as video_file:
                upload_response = requests.post(
                    f"{self.RESUMABLE_BASE_URL}/{container_id}",
                    headers={
                        "Authorization": f"OAuth {self._auth_token}",
                        "offset": "0",
                        "file_size": str(file_size),
                        "Content-Type": "application/octet-stream",
                    },
                    data=video_file,
                    timeout=300,
                )
            upload_response.raise_for_status()
            upload_data = upload_response.json() or {}
            if upload_data.get("success") is False:
                raise PlatformError(
                    f"Instagram rejected the video transfer: {upload_data.get('message', 'unknown error')}",
                    platform="instagram",
                )
            job.update_progress(file_size, file_size, "Video transferred; Instagram is processing it")
            self._emit_event("progress", job, {"percentage": 100})
            
            # Phase 2: Poll container status and publish when ready
            job.status = UploadStatus.PROCESSING
            self._emit_event("processing", job, {
                "container_id": container_id,
                "message": "Waiting for Instagram to process video..."
            })
            
            max_retries = 30  # Max 5 minutes (30 * 10 seconds)
            retry_count = 0
            
            while retry_count < max_retries:
                status_response = requests.get(
                    f"{self.BASE_URL}/{container_id}",
                    params={
                        "access_token": self._auth_token,
                        "fields": "status_code"
                    },
                    timeout=10
                )
                
                status_response.raise_for_status()
                status_data = status_response.json()
                
                status_code = status_data.get("status_code")
                
                if status_code == "FINISHED":
                    # Container is ready, publish it
                    publish_response = requests.post(
                        f"{self.BASE_URL}/{self.user_id}/media_publish",
                        data={
                            "access_token": self._auth_token,
                            "creation_id": container_id
                        },
                        timeout=30
                    )
                    
                    publish_response.raise_for_status()
                    publish_data = publish_response.json()
                    
                    media_id = publish_data.get("id")
                    
                    # Get permalink
                    permalink_response = requests.get(
                        f"{self.BASE_URL}/{media_id}",
                        params={
                            "access_token": self._auth_token,
                            "fields": "permalink"
                        },
                        timeout=10
                    )
                    
                    permalink_response.raise_for_status()
                    permalink_data = permalink_response.json()
                    permalink = permalink_data.get("permalink", "")
                    
                    self._emit_event("upload_complete", job, {
                        "media_id": media_id,
                        "permalink": permalink
                    })
                    
                    return {
                        "platform_id": media_id,
                        "platform_url": permalink
                    }
                    
                elif status_code == "ERROR":
                    raise PlatformError(
                        "Instagram reported an error processing the video",
                        platform="instagram"
                    )
                
                # Still processing, wait and retry
                time.sleep(10)
                retry_count += 1
                
                progress = min((retry_count / max_retries) * 100, 99)
                job.update_progress(
                    int(file_size * progress / 100),
                    file_size,
                    f"Processing: {progress:.0f}%"
                )
            
            # Timed out waiting for processing
            raise PlatformError(
                "Timed out waiting for Instagram to process video",
                platform="instagram"
            )
            
        except requests.exceptions.RequestException as e:
            if isinstance(e, requests.exceptions.HTTPError):
                status_code = e.response.status_code
                
                # Check for authentication errors
                if status_code == 401:
                    raise AuthenticationError(
                        "Instagram authentication expired",
                        platform="instagram"
                    )
                
                # Check for rate limiting
                if status_code == 429:
                    raise QuotaExceededError(
                        "Instagram rate limit exceeded. Try again later."
                    )
                
                # Server errors are retryable
                if status_code >= 500:
                    raise NetworkError(
                        f"Instagram server error: {status_code}",
                        retryable=True
                    )
            
            raise NetworkError(
                f"Network error during Instagram upload: {str(e)}",
                retryable=True
            )
            
        except Exception as e:
            raise PlatformError(
                f"Unexpected error during Instagram upload: {str(e)}",
                platform="instagram"
            )
