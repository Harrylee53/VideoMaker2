"""
Tests for YouTube upload adapter.
"""

from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open

import pytest

from uploads.youtube import YouTubeAdapter
from uploads.models import UploadJob, UploadStatus
from uploads.exceptions import (
    AuthenticationError, ValidationError, FileError,
    PlatformError, QuotaExceededError
)


class TestYouTubeAdapter:
    """Tests for YouTube adapter."""
    
    def test_platform_name(self, youtube_config):
        """Test platform name property."""
        adapter = YouTubeAdapter(youtube_config)
        assert adapter.platform_name == "youtube"
    
    @patch("googleapiclient.discovery.build")
    def test_authentication_missing_credentials(self, mock_build, youtube_config):
        """Test authentication with missing credentials."""
        config = youtube_config.copy()
        config["client_id"] = ""
        config["client_secret"] = ""
        
        adapter = YouTubeAdapter(config)
        
        with pytest.raises(AuthenticationError) as exc_info:
            adapter.authenticate()
        
        assert "client_id and client_secret are required" in str(exc_info.value)
    
    @patch("google.oauth2.credentials.Credentials")
    @patch("googleapiclient.discovery.build")
    def test_authentication_with_refresh_token(self, mock_build, mock_creds, youtube_config, tmp_path):
        """Test authentication with existing refresh token."""
        # Create refresh token file
        token_file = tmp_path / "youtube_refresh_token.txt"
        token_file.write_text("test_refresh_token")
        
        config = youtube_config.copy()
        config["refresh_token_path"] = str(token_file)
        
        adapter = YouTubeAdapter(config)
        
        # Mock credentials and service
        mock_creds_instance = MagicMock()
        mock_creds.return_value = mock_creds_instance
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        
        result = adapter.authenticate()
        
        assert result is True
        assert adapter._authenticated is True
        assert adapter.youtube_service is not None
    
    def test_prepare_payload_valid(self, youtube_config):
        """Test preparing valid payload."""
        adapter = YouTubeAdapter(youtube_config)
        
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path="/path/to/video.mp4",
            title="Test Video Title",
            description="Test video description",
            tags=["test", "video"],
            visibility="public"
        )
        
        payload = adapter.prepare_payload(job)
        
        assert "snippet" in payload
        assert payload["snippet"]["title"] == "Test Video Title"
        assert payload["snippet"]["description"] == "Test video description"
        assert "test" in payload["snippet"]["tags"]
        assert payload["status"]["privacyStatus"] == "public"
    
    def test_prepare_payload_invalid_visibility(self, youtube_config):
        """Test preparing payload with invalid visibility."""
        adapter = YouTubeAdapter(youtube_config)
        
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test description",
            visibility="invalid"
        )
        
        with pytest.raises(ValidationError) as exc_info:
            adapter.prepare_payload(job)
        
        assert "Invalid visibility" in str(exc_info.value)
    
    def test_prepare_payload_with_playlist(self, youtube_config):
        """Test preparing payload with playlist."""
        adapter = YouTubeAdapter(youtube_config)
        
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test description",
            visibility="private"
        )
        
        payload = adapter.prepare_payload(job)
        
        assert payload.get("playlist_id") == "PLtest123"

    def test_prepare_payload_schedules_private_release(self, youtube_config):
        """YouTube owns the timer so publishing survives the desktop app closing."""
        adapter = YouTubeAdapter(youtube_config)
        job = UploadJob(
            job_id="scheduled-123",
            platform="youtube",
            video_path="/path/to/video.mp4",
            title="Scheduled Video",
            description="Scheduled description",
            visibility="public",
            schedule_time=datetime(2026, 7, 21, 17, 0, tzinfo=timezone.utc),
        )

        payload = adapter.prepare_payload(job)

        assert payload["status"]["privacyStatus"] == "private"
        assert payload["status"]["publishAt"] == "2026-07-21T17:00:00Z"
    
    def test_validate_file_not_found(self, youtube_config):
        """Test file validation with missing file."""
        adapter = YouTubeAdapter(youtube_config)
        assert not adapter.validate_file("/nonexistent/file.mp4")
    
    def test_validate_file_exists(self, youtube_config, test_video_file):
        """Test file validation with existing file."""
        adapter = YouTubeAdapter(youtube_config)
        assert adapter.validate_file(test_video_file)
    
    @patch("googleapiclient.discovery.build")
    @patch("googleapiclient.http.MediaFileUpload")
    def test_upload_success(self, mock_media, mock_build, youtube_config, test_video_file, event_collector):
        """Test successful upload."""
        adapter = YouTubeAdapter(youtube_config, event_callback=event_collector)
        adapter._authenticated = True
        
        # Mock service
        mock_service = MagicMock()
        adapter.youtube_service = mock_service
        
        # Mock upload request
        mock_request = MagicMock()
        mock_videos = MagicMock()
        mock_service.videos.return_value = mock_videos
        mock_videos.insert.return_value = mock_request
        
        # Mock upload progress
        mock_status = MagicMock()
        mock_status.resumable_progress = 1000
        mock_status.progress.return_value = 0.5
        
        mock_request.next_chunk.side_effect = [
            (mock_status, None),
            (mock_status, {"id": "test_video_123"})
        ]
        
        # Mock playlist insert
        mock_playlist = MagicMock()
        mock_service.playlistItems.return_value = mock_playlist
        mock_playlist.insert.return_value.execute.return_value = {}
        
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="private"
        )
        
        result = adapter.upload(job)
        
        assert result["platform_id"] == "test_video_123"
        assert "youtube.com/watch?v=" in result["platform_url"]
        assert job.status in [UploadStatus.UPLOADING, UploadStatus.COMPLETED]
        
        # Check events were emitted
        assert len(event_collector.events) > 0
    
    @patch("googleapiclient.discovery.build")
    def test_upload_file_not_found(self, mock_build, youtube_config):
        """Test upload with missing file."""
        adapter = YouTubeAdapter(youtube_config)
        adapter._authenticated = True
        adapter.youtube_service = MagicMock()
        
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path="/nonexistent/video.mp4",
            title="Test Video",
            description="Test description",
            visibility="private"
        )
        
        with pytest.raises(FileError):
            adapter.upload(job)
    
    @patch("googleapiclient.discovery.build")
    @patch("googleapiclient.http.MediaFileUpload")
    def test_upload_quota_exceeded(self, mock_media, mock_build, youtube_config, test_video_file):
        """Test upload with quota exceeded error."""
        from googleapiclient.errors import HttpError
        
        adapter = YouTubeAdapter(youtube_config)
        adapter._authenticated = True
        
        mock_service = MagicMock()
        adapter.youtube_service = mock_service
        
        # Mock quota exceeded error
        mock_resp = MagicMock()
        mock_resp.status = 403
        mock_error = HttpError(mock_resp, b'{"error": {"errors": [{"reason": "quotaExceeded"}]}}')
        
        mock_request = MagicMock()
        mock_videos = MagicMock()
        mock_service.videos.return_value = mock_videos
        mock_videos.insert.return_value = mock_request
        mock_request.next_chunk.side_effect = mock_error
        
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="private"
        )
        
        with pytest.raises(QuotaExceededError):
            adapter.upload(job)
    
    def test_token_refresh(self, youtube_config, tmp_path):
        """Test token refresh."""
        token_file = tmp_path / "youtube_refresh_token.txt"
        token_file.write_text("old_token")
        
        config = youtube_config.copy()
        config["refresh_token_path"] = str(token_file)
        
        adapter = YouTubeAdapter(config)
        
        # Mock credentials
        mock_creds = MagicMock()
        mock_creds.refresh_token = "new_token"
        adapter._credentials = mock_creds
        
        with patch("google.auth.transport.requests.Request") as mock_request:
            mock_creds.refresh.return_value = None
            result = adapter.refresh_token()
        
        assert result is True
        # Check new token was written
        assert token_file.read_text() == "new_token"
