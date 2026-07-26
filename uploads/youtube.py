"""
YouTube Data API v3 upload adapter.
"""

import os
from datetime import timezone
from pathlib import Path
from typing import Dict, Any, Optional

from uploads.base import BaseUploadAdapter
from uploads.models import UploadJob, UploadStatus
from uploads.exceptions import (
    AuthenticationError, ValidationError, FileError, 
    PlatformError, QuotaExceededError, NetworkError, TokenRefreshError
)


class YouTubeAdapter(BaseUploadAdapter):
    """
    YouTube upload adapter using Data API v3.
    
    Handles OAuth2 authentication, resumable uploads, and video metadata.
    """
    
    YOUTUBE_UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
    YOUTUBE_API_SERVICE_NAME = "youtube"
    YOUTUBE_API_VERSION = "v3"
    
    # Valid video categories
    VALID_CATEGORIES = [
        "Film & Animation", "Autos & Vehicles", "Music", "Pets & Animals",
        "Sports", "Travel & Events", "Gaming", "People & Blogs",
        "Comedy", "Entertainment", "News & Politics", "Howto & Style",
        "Education", "Science & Technology", "Nonprofits & Activism"
    ]
    
    # Category name to ID mapping
    CATEGORY_IDS = {
        "Film & Animation": "1",
        "Autos & Vehicles": "2",
        "Music": "10",
        "Pets & Animals": "15",
        "Sports": "17",
        "Travel & Events": "19",
        "Gaming": "20",
        "People & Blogs": "22",
        "Comedy": "23",
        "Entertainment": "24",
        "News & Politics": "25",
        "Howto & Style": "26",
        "Education": "27",
        "Science & Technology": "28",
        "Nonprofits & Activism": "29"
    }
    
    def __init__(self, config: Dict[str, Any], event_callback: Optional[callable] = None):
        """
        Initialize YouTube adapter.
        
        Args:
            config: YouTube configuration from UploadConfig
            event_callback: Optional callback for events
        """
        super().__init__(config, event_callback)
        self.youtube_service = None
        self._credentials = None
    
    @property
    def platform_name(self) -> str:
        """Return platform name."""
        return "youtube"
    
    def authenticate(self) -> bool:
        """
        Authenticate with YouTube using OAuth2.
        
        Returns:
            True if authentication succeeded
            
        Raises:
            AuthenticationError: If authentication fails
        """
        try:
            # Import Google API libraries
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            from google_auth_oauthlib.flow import InstalledAppFlow
            
            # Check for existing refresh token
            refresh_token_path = self.config.get("refresh_token_path", "secrets/youtube_refresh_token.txt")
            refresh_token = self.config.get("refresh_token") or self._read_token_file(refresh_token_path)
            
            if refresh_token:
                # Try to use existing refresh token
                try:
                    self._credentials = Credentials(
                        token=None,
                        refresh_token=refresh_token,
                        token_uri="https://oauth2.googleapis.com/token",
                        client_id=self.config.get("client_id"),
                        client_secret=self.config.get("client_secret"),
                        scopes=[self.YOUTUBE_UPLOAD_SCOPE]
                    )
                    
                    # Build service to validate credentials
                    self.youtube_service = build(
                        self.YOUTUBE_API_SERVICE_NAME,
                        self.YOUTUBE_API_VERSION,
                        credentials=self._credentials
                    )
                    
                    self._authenticated = True
                    return True
                    
                except Exception as e:
                    # Refresh token invalid, need to re-authenticate
                    pass
            
            # No valid refresh token, need full OAuth flow
            client_id = self.config.get("client_id")
            client_secret = self.config.get("client_secret")
            
            if not client_id or not client_secret:
                raise AuthenticationError(
                    "YouTube client_id and client_secret are required",
                    platform="youtube"
                )
            
            # For automated systems, we can't do interactive OAuth
            # In production, this would use a web flow or device flow
            raise AuthenticationError(
                "YouTube OAuth requires manual authorization. Please configure refresh_token.",
                platform="youtube"
            )
            
        except ImportError as e:
            raise AuthenticationError(
                f"Required library not found: {e}. Install google-api-python-client.",
                platform="youtube"
            )
        except Exception as e:
            raise AuthenticationError(
                f"YouTube authentication failed: {str(e)}",
                platform="youtube"
            )
    
    def refresh_token(self) -> bool:
        """
        Refresh OAuth2 token.
        
        Returns:
            True if refresh succeeded
            
        Raises:
            TokenRefreshError: If refresh fails
        """
        try:
            if not self._credentials:
                raise TokenRefreshError("No credentials to refresh", platform="youtube")
            
            from google.auth.transport.requests import Request
            
            self._credentials.refresh(Request())
            
            # Save new refresh token if changed
            if self._credentials.refresh_token:
                refresh_token_path = self.config.get(
                    "refresh_token_path",
                    "secrets/youtube_refresh_token.txt"
                )
                self._write_token_file(refresh_token_path, self._credentials.refresh_token)
            
            return True
            
        except Exception as e:
            raise TokenRefreshError(
                f"Failed to refresh YouTube token: {str(e)}",
                platform="youtube"
            )
    
    def prepare_payload(self, job: UploadJob) -> Dict[str, Any]:
        """
        Prepare YouTube video metadata payload.
        
        Args:
            job: Upload job
            
        Returns:
            Metadata dictionary for YouTube API
            
        Raises:
            ValidationError: If job data is invalid
        """
        # Validate visibility
        visibility = job.visibility.lower()
        if visibility not in ["private", "unlisted", "public"]:
            raise ValidationError(
                f"Invalid visibility: {visibility}. Must be private, unlisted, or public",
                field="visibility"
            )
        
        # Get category ID
        category = self.config.get("category", "Entertainment")
        category_id = self.CATEGORY_IDS.get(category, "24")  # Default to Entertainment
        
        # Build metadata
        metadata = {
            "snippet": {
                "title": job.title[:100],  # YouTube title max 100 chars
                "description": job.description[:5000],  # YouTube description max 5000 chars
                "tags": job.tags[:500] if job.tags else [],  # YouTube allows 500 tags
                "categoryId": category_id
            },
            "status": {
                "privacyStatus": visibility,
                "selfDeclaredMadeForKids": False
            }
        }

        if job.schedule_time is not None:
            publish_at = job.schedule_time
            if publish_at.tzinfo is None:
                publish_at = publish_at.replace(tzinfo=timezone.utc)
            metadata["status"]["privacyStatus"] = "private"
            metadata["status"]["publishAt"] = (
                publish_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
            )
        
        # Add to playlist if configured
        playlist_id = self.config.get("playlist_id")
        if playlist_id:
            metadata["playlist_id"] = playlist_id
        
        return metadata
    
    def upload(self, job: UploadJob) -> Dict[str, Any]:
        """
        Upload video to YouTube.
        
        Args:
            job: Upload job
            
        Returns:
            Dictionary with video_id and video_url
            
        Raises:
            UploadException: If upload fails
        """
        from googleapiclient.http import MediaFileUpload
        from googleapiclient.errors import HttpError
        
        # Validate file
        if not self.validate_file(job.video_path):
            raise FileError(
                f"Video file not found or invalid: {job.video_path}",
                file_path=job.video_path
            )
        
        job.status = UploadStatus.PREPARING
        self._emit_event("preparing", job)
        
        # Prepare metadata
        metadata = self.prepare_payload(job)
        
        # Create media upload
        file_size = self.get_file_size(job.video_path)
        media = MediaFileUpload(
            job.video_path,
            mimetype="video/*",
            resumable=True,
            chunksize=1024 * 1024  # 1MB chunks
        )
        
        job.status = UploadStatus.UPLOADING
        self._emit_event("upload_start", job, {"file_size": file_size})
        
        try:
            # Insert video
            request = self.youtube_service.videos().insert(
                part="snippet,status",
                body=metadata,
                media_body=media
            )
            
            # Execute resumable upload with progress tracking
            response = None
            while response is None:
                status, response = request.next_chunk()
                if status:
                    bytes_uploaded = int(status.resumable_progress)
                    job.update_progress(
                        bytes_uploaded,
                        file_size,
                        f"Uploading: {status.progress() * 100:.1f}%"
                    )
                    self._emit_event("progress", job, {
                        "percentage": status.progress() * 100
                    })
            
            video_id = response["id"]
            video_url = f"https://www.youtube.com/watch?v={video_id}"
            
            # Add to playlist if configured
            playlist_id = self.config.get("playlist_id")
            if playlist_id:
                try:
                    self.youtube_service.playlistItems().insert(
                        part="snippet",
                        body={
                            "snippet": {
                                "playlistId": playlist_id,
                                "resourceId": {
                                    "kind": "youtube#video",
                                    "videoId": video_id
                                }
                            }
                        }
                    ).execute()
                except Exception as e:
                    # Non-fatal error, just log it
                    self._emit_event("playlist_error", job, {"error": str(e)})
            
            self._emit_event("upload_complete", job, {
                "video_id": video_id,
                "video_url": video_url
            })
            
            return {
                "platform_id": video_id,
                "platform_url": video_url
            }
            
        except HttpError as e:
            error_content = e.content.decode() if e.content else str(e)
            
            # Check for quota errors
            if e.resp.status == 403 and "quotaExceeded" in error_content:
                raise QuotaExceededError(
                    "YouTube API quota exceeded. Try again tomorrow."
                )
            
            # Check for authentication errors
            if e.resp.status == 401:
                raise AuthenticationError(
                    "YouTube authentication expired",
                    platform="youtube"
                )
            
            # Other HTTP errors
            if e.resp.status >= 500:
                raise NetworkError(
                    f"YouTube server error: {error_content}",
                    retryable=True
                )
            
            raise PlatformError(
                f"YouTube upload failed: {error_content}",
                platform="youtube",
                error_code=str(e.resp.status)
            )
            
        except Exception as e:
            raise PlatformError(
                f"Unexpected error during YouTube upload: {str(e)}",
                platform="youtube"
            )
