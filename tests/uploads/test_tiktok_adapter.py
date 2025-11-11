"""
Tests for TikTok upload adapter.
"""

import pytest
from unittest.mock import MagicMock, patch
import requests

from uploads.tiktok import TikTokAdapter
from uploads.models import UploadJob, UploadStatus
from uploads.exceptions import (
    AuthenticationError, ValidationError, FileError,
    NetworkError, QuotaExceededError
)


class TestTikTokAdapter:
    """Tests for TikTok adapter."""
    
    def test_platform_name(self, tiktok_config):
        """Test platform name property."""
        adapter = TikTokAdapter(tiktok_config)
        assert adapter.platform_name == "tiktok"
    
    def test_authentication_no_session_id(self, tiktok_config):
        """Test authentication without session ID."""
        adapter = TikTokAdapter(tiktok_config)
        
        with pytest.raises(AuthenticationError) as exc_info:
            adapter.authenticate()
        
        assert "session ID not found" in str(exc_info.value)
    
    def test_authentication_with_session_id(self, tiktok_config, tmp_path):
        """Test authentication with session ID."""
        session_file = tmp_path / "tiktok_session.txt"
        session_file.write_text("test_session_id_123")
        
        config = tiktok_config.copy()
        config["session_id_path"] = str(session_file)
        
        adapter = TikTokAdapter(config)
        result = adapter.authenticate()
        
        assert result is True
        assert adapter._authenticated is True
        assert adapter._auth_token == "test_session_id_123"
    
    def test_prepare_payload_valid(self, tiktok_config):
        """Test preparing valid payload."""
        adapter = TikTokAdapter(tiktok_config)
        
        job = UploadJob(
            job_id="test-123",
            platform="tiktok",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test video description",
            tags=["test", "video"],
            visibility="public"
        )
        
        payload = adapter.prepare_payload(job)
        
        assert "title" in payload
        assert "privacy_level" in payload
        assert payload["privacy_level"] == "PUBLIC_TO_EVERYONE"
        assert "#test" in payload["title"] or "#video" in payload["title"]
    
    def test_prepare_payload_invalid_visibility(self, tiktok_config):
        """Test preparing payload with invalid visibility."""
        adapter = TikTokAdapter(tiktok_config)
        
        job = UploadJob(
            job_id="test-123",
            platform="tiktok",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test description",
            visibility="invalid"
        )
        
        with pytest.raises(ValidationError) as exc_info:
            adapter.prepare_payload(job)
        
        assert "Invalid visibility" in str(exc_info.value)
    
    def test_prepare_payload_hashtag_limit(self, tiktok_config):
        """Test hashtag limit in payload."""
        adapter = TikTokAdapter(tiktok_config)
        
        # Create job with many tags
        many_tags = [f"tag{i}" for i in range(20)]
        
        job = UploadJob(
            job_id="test-123",
            platform="tiktok",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test description",
            tags=many_tags,
            visibility="public"
        )
        
        payload = adapter.prepare_payload(job)
        
        # Count hashtags in title
        hashtag_count = payload["title"].count("#")
        # Should not exceed max_hashtags (8)
        assert hashtag_count <= 8
    
    @patch("uploads.tiktok.requests.Session")
    def test_upload_success(self, mock_session_class, tiktok_config, test_video_file, 
                           tmp_path, event_collector):
        """Test successful upload."""
        # Setup session file
        session_file = tmp_path / "tiktok_session.txt"
        session_file.write_text("test_session_id")
        
        config = tiktok_config.copy()
        config["session_id_path"] = str(session_file)
        
        adapter = TikTokAdapter(config, event_callback=event_collector)
        
        # Mock session
        mock_session = MagicMock()
        adapter.session = mock_session
        adapter._authenticated = True
        adapter._auth_token = "test_session_id"
        
        # Mock successful response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "status_code": 0,
            "status_msg": "success",
            "data": {"share_id": "tiktok_123"}
        }
        mock_response.raise_for_status.return_value = None
        mock_session.post.return_value = mock_response
        
        job = UploadJob(
            job_id="test-123",
            platform="tiktok",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="public"
        )
        
        result = adapter.upload(job)
        
        assert result["platform_id"] == "tiktok_123"
        assert job.status == UploadStatus.PROCESSING
        assert len(event_collector.events) > 0
    
    def test_upload_file_too_large(self, tiktok_config, tmp_path):
        """Test upload with file exceeding size limit."""
        # Create large file
        large_file = tmp_path / "large_video.mp4"
        large_file.write_bytes(b"x" * (300 * 1024 * 1024))  # 300 MB
        
        adapter = TikTokAdapter(tiktok_config)
        adapter._authenticated = True
        
        job = UploadJob(
            job_id="test-123",
            platform="tiktok",
            video_path=str(large_file),
            title="Test Video",
            description="Test description",
            visibility="public"
        )
        
        with pytest.raises(ValidationError) as exc_info:
            adapter.upload(job)
        
        assert "too large" in str(exc_info.value)
    
    @patch("uploads.tiktok.requests.Session")
    def test_upload_rate_limit(self, mock_session_class, tiktok_config, test_video_file, tmp_path):
        """Test upload with rate limit error."""
        session_file = tmp_path / "tiktok_session.txt"
        session_file.write_text("test_session_id")
        
        config = tiktok_config.copy()
        config["session_id_path"] = str(session_file)
        
        adapter = TikTokAdapter(config)
        adapter._authenticated = True
        
        # Mock session
        mock_session = MagicMock()
        adapter.session = mock_session
        
        # Mock rate limit error
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_error = requests.exceptions.HTTPError(response=mock_response)
        mock_session.post.side_effect = mock_error
        
        job = UploadJob(
            job_id="test-123",
            platform="tiktok",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="public"
        )
        
        with pytest.raises(QuotaExceededError):
            adapter.upload(job)
    
    @patch("uploads.tiktok.requests.Session")
    def test_upload_network_error(self, mock_session_class, tiktok_config, test_video_file, tmp_path):
        """Test upload with network error."""
        session_file = tmp_path / "tiktok_session.txt"
        session_file.write_text("test_session_id")
        
        config = tiktok_config.copy()
        config["session_id_path"] = str(session_file)
        
        adapter = TikTokAdapter(config)
        adapter._authenticated = True
        
        # Mock session
        mock_session = MagicMock()
        adapter.session = mock_session
        
        # Mock network timeout
        mock_session.post.side_effect = requests.exceptions.Timeout()
        
        job = UploadJob(
            job_id="test-123",
            platform="tiktok",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="public"
        )
        
        with pytest.raises(NetworkError):
            adapter.upload(job)
    
    def test_refresh_token(self, tiktok_config):
        """Test token refresh (no-op for TikTok)."""
        adapter = TikTokAdapter(tiktok_config)
        result = adapter.refresh_token()
        assert result is True
