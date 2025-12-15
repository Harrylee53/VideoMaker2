"""
Tests for Facebook upload adapter.
"""

import pytest
from unittest.mock import MagicMock, patch
import requests

from uploads.facebook import FacebookAdapter
from uploads.models import UploadJob, UploadStatus
from uploads.exceptions import (
    AuthenticationError, ValidationError, FileError,
    NetworkError, QuotaExceededError, PlatformError
)


class TestFacebookAdapter:
    """Tests for Facebook adapter."""
    
    def test_platform_name(self, facebook_config):
        """Test platform name property."""
        adapter = FacebookAdapter(facebook_config)
        assert adapter.platform_name == "facebook"
    
    @patch("uploads.facebook.requests.get")
    def test_authentication_success(self, mock_get, facebook_config, tmp_path):
        """Test successful authentication."""
        token_file = tmp_path / "facebook_access_token.txt"
        token_file.write_text("test_access_token")
        
        config = facebook_config.copy()
        config["access_token_path"] = str(token_file)
        
        # Mock API response
        mock_response = MagicMock()
        mock_response.json.return_value = {"id": "page_123", "name": "Test Page"}
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response
        
        adapter = FacebookAdapter(config)
        result = adapter.authenticate()
        
        assert result is True
        assert adapter._authenticated is True
        assert adapter.page_id == "test_page_123"

    @patch("uploads.facebook.requests.get")
    def test_authentication_mints_page_token_from_user_token(self, mock_get, facebook_config, tmp_path):
        """Test authentication can mint a page token using the stored long-lived user token."""
        page_token_file = tmp_path / "facebook_access_token.txt"

        user_token_file = tmp_path / "facebook_user_access_token.txt"
        user_token_file.write_text("test_user_token")

        config = facebook_config.copy()
        config["access_token_path"] = str(page_token_file)
        config["user_access_token_path"] = str(user_token_file)

        # First call mints page token; second call verifies page access
        mock_mint_response = MagicMock()
        mock_mint_response.json.return_value = {"access_token": "minted_page_token"}
        mock_mint_response.raise_for_status.return_value = None

        mock_verify_response = MagicMock()
        mock_verify_response.json.return_value = {"id": "page_123", "name": "Test Page"}
        mock_verify_response.raise_for_status.return_value = None

        mock_get.side_effect = [mock_mint_response, mock_verify_response]

        adapter = FacebookAdapter(config)
        result = adapter.authenticate()

        assert result is True
        assert adapter._authenticated is True
        assert adapter._auth_token == "minted_page_token"
        assert page_token_file.read_text() == "minted_page_token"
    
    def test_authentication_no_token(self, facebook_config):
        """Test authentication without token."""
        adapter = FacebookAdapter(facebook_config)
        
        with pytest.raises(AuthenticationError) as exc_info:
            adapter.authenticate()
        
        assert "access token not found" in str(exc_info.value)
    
    def test_authentication_no_page_id(self, facebook_config, tmp_path):
        """Test authentication without page ID configured."""
        token_file = tmp_path / "facebook_access_token.txt"
        token_file.write_text("test_token")
        
        config = facebook_config.copy()
        config["access_token_path"] = str(token_file)
        config["page_id"] = ""
        
        adapter = FacebookAdapter(config)
        
        with pytest.raises(AuthenticationError) as exc_info:
            adapter.authenticate()
        
        assert "page_id not configured" in str(exc_info.value)
    
    def test_prepare_payload_valid(self, facebook_config):
        """Test preparing valid payload."""
        adapter = FacebookAdapter(facebook_config)
        
        job = UploadJob(
            job_id="test-123",
            platform="facebook",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test video description",
            tags=["test", "video"],
            visibility="EVERYONE"
        )
        
        payload = adapter.prepare_payload(job)
        
        assert "title" in payload
        assert "description" in payload
        assert "privacy" in payload
        assert payload["privacy"]["value"] == "EVERYONE"
        assert payload["published"] is True
    
    def test_prepare_payload_visibility_mapping(self, facebook_config):
        """Test visibility mapping in payload."""
        adapter = FacebookAdapter(facebook_config)
        
        job = UploadJob(
            job_id="test-123",
            platform="facebook",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test description",
            visibility="PUBLIC"  # Should map to EVERYONE
        )
        
        payload = adapter.prepare_payload(job)
        
        assert payload["privacy"]["value"] == "EVERYONE"
    
    @patch("uploads.facebook.requests.post")
    def test_upload_success(self, mock_post, facebook_config, test_video_file, 
                           tmp_path, event_collector):
        """Test successful upload."""
        token_file = tmp_path / "facebook_access_token.txt"
        token_file.write_text("test_token")
        
        config = facebook_config.copy()
        config["access_token_path"] = str(token_file)
        
        adapter = FacebookAdapter(config, event_callback=event_collector)
        adapter._authenticated = True
        adapter._auth_token = "test_token"
        adapter.page_id = "test_page_123"
        
        # Mock responses for init, chunks, and finish
        mock_response = MagicMock()
        mock_response.json.side_effect = [
            {"upload_session_id": "session_123"},  # Init
            {},  # Chunk upload (can be multiple)
            {"id": "video_123"}  # Finish
        ]
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response
        
        job = UploadJob(
            job_id="test-123",
            platform="facebook",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="EVERYONE"
        )
        
        result = adapter.upload(job)
        
        assert result["platform_id"] == "video_123"
        assert "facebook.com" in result["platform_url"]
        assert len(event_collector.events) > 0
    
    def test_upload_file_not_found(self, facebook_config):
        """Test upload with missing file."""
        adapter = FacebookAdapter(facebook_config)
        adapter._authenticated = True
        adapter.page_id = "test_page_123"
        
        job = UploadJob(
            job_id="test-123",
            platform="facebook",
            video_path="/nonexistent/video.mp4",
            title="Test Video",
            description="Test description",
            visibility="EVERYONE"
        )
        
        with pytest.raises(FileError):
            adapter.upload(job)
    
    @patch("uploads.facebook.requests.post")
    def test_upload_rate_limit(self, mock_post, facebook_config, test_video_file, tmp_path):
        """Test upload with rate limit error."""
        token_file = tmp_path / "facebook_access_token.txt"
        token_file.write_text("test_token")
        
        config = facebook_config.copy()
        config["access_token_path"] = str(token_file)
        
        adapter = FacebookAdapter(config)
        adapter._authenticated = True
        adapter._auth_token = "test_token"
        adapter.page_id = "test_page_123"
        
        # Mock rate limit error on init
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_error = requests.exceptions.HTTPError(response=mock_response)
        mock_post.side_effect = mock_error
        
        job = UploadJob(
            job_id="test-123",
            platform="facebook",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="EVERYONE"
        )
        
        with pytest.raises(QuotaExceededError):
            adapter.upload(job)
    
    @patch("uploads.facebook.requests.post")
    def test_upload_auth_error(self, mock_post, facebook_config, test_video_file, tmp_path):
        """Test upload with authentication error."""
        token_file = tmp_path / "facebook_access_token.txt"
        token_file.write_text("test_token")
        
        config = facebook_config.copy()
        config["access_token_path"] = str(token_file)
        
        adapter = FacebookAdapter(config)
        adapter._authenticated = True
        adapter._auth_token = "test_token"
        adapter.page_id = "test_page_123"
        
        # Mock auth error
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_error = requests.exceptions.HTTPError(response=mock_response)
        mock_post.side_effect = mock_error
        
        job = UploadJob(
            job_id="test-123",
            platform="facebook",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            visibility="EVERYONE"
        )
        
        with pytest.raises(AuthenticationError):
            adapter.upload(job)
    
    @patch("uploads.facebook.requests.get")
    def test_token_refresh(self, mock_get, facebook_config, tmp_path):
        """Test token refresh uses the long-lived user token to mint a new page token."""
        page_token_file = tmp_path / "facebook_access_token.txt"
        page_token_file.write_text("old_page_token")

        user_token_file = tmp_path / "facebook_user_access_token.txt"
        user_token_file.write_text("user_token")

        config = facebook_config.copy()
        config["access_token_path"] = str(page_token_file)
        config["user_access_token_path"] = str(user_token_file)

        adapter = FacebookAdapter(config)
        adapter._auth_token = "old_page_token"

        # Mock Graph API page token response
        mock_response = MagicMock()
        mock_response.json.return_value = {"access_token": "new_page_token"}
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = adapter.refresh_token()

        assert result is True
        assert adapter._auth_token == "new_page_token"
        assert page_token_file.read_text() == "new_page_token"

    def test_token_refresh_no_user_token(self, facebook_config, tmp_path):
        """Test token refresh returns False when user token is missing."""
        page_token_file = tmp_path / "facebook_access_token.txt"
        page_token_file.write_text("old_page_token")

        config = facebook_config.copy()
        config["access_token_path"] = str(page_token_file)
        config["user_access_token_path"] = str(tmp_path / "missing_user_token.txt")

        adapter = FacebookAdapter(config)
        adapter._auth_token = "old_page_token"

        result = adapter.refresh_token()

        assert result is False
