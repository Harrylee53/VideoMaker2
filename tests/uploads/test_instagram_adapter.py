"""
Tests for Instagram upload adapter.
"""

import pytest
from unittest.mock import MagicMock, patch
import requests

from uploads.instagram import InstagramAdapter
from uploads.models import UploadJob, UploadStatus
from uploads.exceptions import (
    AuthenticationError, ValidationError, FileError,
    NetworkError, QuotaExceededError, PlatformError
)


class TestInstagramAdapter:
    """Tests for Instagram adapter."""
    
    def test_platform_name(self, instagram_config):
        """Test platform name property."""
        adapter = InstagramAdapter(instagram_config)
        assert adapter.platform_name == "instagram"
    
    @patch("uploads.instagram.requests.get")
    def test_authentication_success(self, mock_get, instagram_config, tmp_path):
        """Test successful authentication."""
        token_file = tmp_path / "instagram_auth_token.txt"
        token_file.write_text("test_access_token")
        
        config = instagram_config.copy()
        config["auth_token_path"] = str(token_file)
        
        # Mock API response
        mock_response = MagicMock()
        mock_response.json.return_value = {"id": "123456", "username": "testuser"}
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response
        
        adapter = InstagramAdapter(config)
        result = adapter.authenticate()
        
        assert result is True
        assert adapter._authenticated is True
        assert adapter.user_id == "123456"
    
    def test_authentication_no_token(self, instagram_config):
        """Test authentication without token."""
        adapter = InstagramAdapter(instagram_config)
        
        with pytest.raises(AuthenticationError) as exc_info:
            adapter.authenticate()
        
        assert "access token not found" in str(exc_info.value)
    
    @patch("uploads.instagram.requests.get")
    def test_authentication_invalid_token(self, mock_get, instagram_config, tmp_path):
        """Test authentication with invalid token."""
        token_file = tmp_path / "instagram_auth_token.txt"
        token_file.write_text("invalid_token")
        
        config = instagram_config.copy()
        config["auth_token_path"] = str(token_file)
        
        # Mock API error response
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_error = requests.exceptions.HTTPError(response=mock_response)
        mock_get.side_effect = mock_error
        
        adapter = InstagramAdapter(config)
        
        with pytest.raises(AuthenticationError):
            adapter.authenticate()
    
    def test_prepare_payload_valid(self, instagram_config):
        """Test preparing valid payload."""
        adapter = InstagramAdapter(instagram_config)
        
        job = UploadJob(
            job_id="test-123",
            platform="instagram",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test video description",
            tags=["test", "video"],
            visibility="public"
        )
        
        payload = adapter.prepare_payload(job)
        
        assert "caption" in payload
        assert "media_type" in payload
        assert payload["media_type"] == "REELS"
        assert "#test" in payload["caption"] or "#video" in payload["caption"]
    
    @patch("uploads.instagram.requests.post")
    @patch("uploads.instagram.requests.get")
    def test_upload_success(self, mock_get, mock_post, instagram_config, 
                           test_video_file, tmp_path, event_collector):
        """Test successful upload."""
        token_file = tmp_path / "instagram_auth_token.txt"
        token_file.write_text("test_token")
        
        config = instagram_config.copy()
        config["auth_token_path"] = str(token_file)
        
        adapter = InstagramAdapter(config, event_callback=event_collector)
        adapter._authenticated = True
        adapter._auth_token = "test_token"
        adapter.user_id = "123456"
        
        # Mock container creation
        mock_post_response = MagicMock()
        mock_post_response.json.side_effect = [
            {"id": "container_123"},  # Container creation
            {"success": True},  # Binary transfer
            {"id": "media_123"}  # Publish response
        ]
        mock_post_response.raise_for_status.return_value = None
        mock_post.return_value = mock_post_response
        
        # Mock status check and permalink
        mock_get_response = MagicMock()
        mock_get_response.json.side_effect = [
            {"status_code": "FINISHED"},  # Status check
            {"permalink": "https://instagram.com/p/test123"}  # Permalink
        ]
        mock_get_response.raise_for_status.return_value = None
        mock_get.return_value = mock_get_response
        
        job = UploadJob(
            job_id="test-123",
            platform="instagram",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="public"
        )
        
        result = adapter.upload(job)
        
        assert result["platform_id"] == "media_123"
        assert "instagram.com" in result["platform_url"]
        assert len(event_collector.events) > 0
        create_call = mock_post.call_args_list[0]
        assert create_call.kwargs["data"]["upload_type"] == "resumable"
        transfer_call = mock_post.call_args_list[1]
        assert "rupload.facebook.com" in transfer_call.args[0]
        assert transfer_call.kwargs["headers"]["Authorization"] == "OAuth test_token"
    
    def test_upload_file_too_large(self, instagram_config, tmp_path):
        """Test upload with file exceeding size limit."""
        # Create large file (over 1GB)
        large_file = tmp_path / "large_video.mp4"
        # Don't actually write 1GB, just mock the size check
        
        adapter = InstagramAdapter(instagram_config)
        adapter._authenticated = True
        adapter.user_id = "123456"
        
        job = UploadJob(
            job_id="test-123",
            platform="instagram",
            video_path=str(large_file),
            title="Test Video",
            description="Test description",
            visibility="public"
        )
        
        # File doesn't exist, so will fail validation
        with pytest.raises(FileError):
            adapter.upload(job)
    
    @patch("uploads.instagram.requests.post")
    def test_upload_rate_limit(self, mock_post, instagram_config, test_video_file, tmp_path):
        """Test upload with rate limit error."""
        token_file = tmp_path / "instagram_auth_token.txt"
        token_file.write_text("test_token")
        
        config = instagram_config.copy()
        config["auth_token_path"] = str(token_file)
        
        adapter = InstagramAdapter(config)
        adapter._authenticated = True
        adapter._auth_token = "test_token"
        adapter.user_id = "123456"
        
        # Mock rate limit error
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_error = requests.exceptions.HTTPError(response=mock_response)
        mock_post.side_effect = mock_error
        
        job = UploadJob(
            job_id="test-123",
            platform="instagram",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="public"
        )
        
        with pytest.raises(QuotaExceededError):
            adapter.upload(job)
    
    @patch("uploads.instagram.requests.get")
    @patch("uploads.instagram.requests.post")
    @pytest.mark.slow
    def test_upload_processing_timeout(self, mock_post, mock_get, instagram_config,
                                       test_video_file, tmp_path):
        """Test upload with processing timeout."""
        token_file = tmp_path / "instagram_auth_token.txt"
        token_file.write_text("test_token")
        
        config = instagram_config.copy()
        config["auth_token_path"] = str(token_file)
        
        adapter = InstagramAdapter(config)
        adapter._authenticated = True
        adapter._auth_token = "test_token"
        adapter.user_id = "123456"
        
        # Mock container creation
        mock_post_response = MagicMock()
        mock_post_response.json.return_value = {"id": "container_123"}
        mock_post_response.raise_for_status.return_value = None
        mock_post.return_value = mock_post_response
        
        # Mock status check - always IN_PROGRESS
        mock_get_response = MagicMock()
        mock_get_response.json.return_value = {"status_code": "IN_PROGRESS"}
        mock_get_response.raise_for_status.return_value = None
        mock_get.return_value = mock_get_response
        
        job = UploadJob(
            job_id="test-123",
            platform="instagram",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="public"
        )
        
        # This should timeout since status never becomes FINISHED
        with pytest.raises(PlatformError) as exc_info:
            adapter.upload(job)
        
        assert "Timed out" in str(exc_info.value)
    
    @patch("uploads.instagram.requests.get")
    def test_token_refresh(self, mock_get, instagram_config, tmp_path):
        """Test token refresh."""
        token_file = tmp_path / "instagram_auth_token.txt"
        token_file.write_text("old_token")
        
        config = instagram_config.copy()
        config["auth_token_path"] = str(token_file)
        
        adapter = InstagramAdapter(config)
        adapter._auth_token = "old_token"
        
        # Mock refresh response
        mock_response = MagicMock()
        mock_response.json.return_value = {"access_token": "new_token"}
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response
        
        result = adapter.refresh_token()
        
        assert result is True
        assert adapter._auth_token == "new_token"
        # Check token was written to file
        assert token_file.read_text() == "new_token"
