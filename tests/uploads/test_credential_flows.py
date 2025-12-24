"""
Integration tests for example credential flows.

These tests verify that the example credential flows work correctly
with mocked browser interactions and real persistence logic.
"""

import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from uploads.credential_flows import (
    YouTubeOAuthFlow,
    TikTokCredentialFlow,
    FacebookCredentialFlow,
    InstagramCredentialFlow
)
from uploads.credential_automation import atomic_write_file


class TestYouTubeOAuthFlow:
    """Test YouTube OAuth credential flow with enhanced implementation."""
    
    def test_flow_initialization(self):
        """Test YouTube flow initialization."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        
        assert flow.platform == "youtube"
        assert flow.config == config
        assert flow.auth_url == "https://accounts.google.com/o/oauth2/auth"
        assert flow.scope == "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
        assert flow.callback_port == 8080
        assert flow.redirect_uri == "http://localhost:8080/oauth/youtube"
    
    def test_prepare_success(self):
        """Test successful preparation."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        
        result = flow.prepare()
        
        assert result is True
        assert flow.prepare_called
    
    def test_prepare_missing_config(self):
        """Test preparation with missing configuration."""
        config = {
            "client_id": "test_client_id"
            # Missing client_secret
        }
        flow = YouTubeOAuthFlow(config)
        
        result = flow.prepare()
        
        assert result is False
        assert flow.result.error_message == "Missing required field: client_secret"
        assert flow.result.error_category == "validation"
    
    def test_is_port_available(self):
        """Test port availability check."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        
        # Port 8080 should typically be available in tests
        assert flow._is_port_available(8080) is True
        
        # Test that port availability check returns boolean
        result = flow._is_port_available(9999)
        assert isinstance(result, bool)
    
    @patch('requests.get')
    @patch('requests.post')
    def test_run_success_with_channel_info(self, mock_post, mock_get):
        """Test successful OAuth flow with channel info fetch."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        flow.prepare()
        
        # Mock browser page and context
        mock_page = Mock()
        mock_context = Mock()
        mock_page.wait_for_load_state = Mock()
        
        # Mock token exchange response
        token_response = Mock()
        token_response.json.return_value = {
            "refresh_token": "test_refresh_token",
            "access_token": "test_access_token",
            "expires_in": 3600,
            "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
        }
        token_response.raise_for_status = Mock()
        
        # Mock channel info response
        channel_response = Mock()
        channel_response.json.return_value = {
            "items": [{
                "id": "UCtest_channel_id",
                "snippet": {"title": "Test Channel"}
            }]
        }
        channel_response.raise_for_status = Mock()
        
        mock_post.return_value = token_response
        mock_get.return_value = channel_response
        
        # Simulate callback
        from uploads.credential_flows import YouTubeCallbackHandler
        YouTubeCallbackHandler.oauth_code = "test_auth_code"
        
        result = flow.run(mock_page, mock_context)
        
        assert result["refresh_token"] == "test_refresh_token"
        assert result["access_token"] == "test_access_token"
        assert result["channel_id"] == "UCtest_channel_id"
        assert result["channel_title"] == "Test Channel"
        assert result["client_id"] == "test_client_id"
        assert result["client_secret"] == "test_client_secret"
    
    @patch('requests.post')
    def test_run_token_exchange_failure(self, mock_post):
        """Test OAuth flow with token exchange failure."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        flow.prepare()
        
        # Mock browser page and context
        mock_page = Mock()
        mock_context = Mock()
        mock_page.wait_for_load_state = Mock()
        
        # Mock token exchange failure
        mock_post.side_effect = Exception("Token exchange failed")
        
        # Simulate callback
        from uploads.credential_flows import YouTubeCallbackHandler
        YouTubeCallbackHandler.oauth_code = "invalid_code"
        
        with pytest.raises(RuntimeError, match="OAuth flow failed"):
            flow.run(mock_page, mock_context)
    
    def test_persist_success_with_channel_metadata(self):
        """Test successful credential persistence with channel metadata."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        
        credentials = {
            "refresh_token": "test_refresh_token",
            "access_token": "test_access_token",
            "expires_in": 3600,
            "client_id": "test_client_id",
            "client_secret": "test_client_secret",
            "channel_id": "UCtest_channel_id",
            "channel_title": "Test Channel"
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            # Mock atomic_write_file to capture writes
            written_files = {}
            
            def mock_atomic_write(file_path, content):
                written_files[file_path] = content
                return True
            
            with patch('uploads.credential_flows.atomic_write_file', side_effect=mock_atomic_write):
                result = flow.persist(credentials)
                
                # Verify config updates
                assert "upload" in result
                assert "youtube" in result["upload"]
                assert result["upload"]["youtube"]["enabled"] is True
                assert result["upload"]["youtube"]["client_id"] == "test_client_id"
                assert result["upload"]["youtube"]["channel_id"] == "UCtest_channel_id"
                assert result["upload"]["youtube"]["channel_title"] == "Test Channel"
                
                # Verify atomic_write_file was called correctly
                assert len(written_files) == 1
                token_path, token_content = list(written_files.items())[0]
                assert "youtube_refresh_token.txt" in token_path
                assert token_content == "test_refresh_token"
                
                # Verify result tracks secret files
                assert token_path in flow.result.secret_files
    
    def test_persist_missing_refresh_token(self):
        """Test persistence with missing refresh token."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        
        credentials = {
            "access_token": "test_access_token",
            "expires_in": 3600,
            # Missing refresh_token
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        
        with pytest.raises(RuntimeError, match="No refresh token in credentials"):
            flow.persist(credentials)


class TestTikTokCredentialFlow:
    """Test TikTok credential flow for consumer login with cookie capture."""
    
    def test_flow_initialization(self):
        """Test TikTok flow initialization."""
        config = {"username": "test_user"}
        flow = TikTokCredentialFlow(config)
        
        assert flow.platform == "tiktok"
        assert flow.config == config
        assert flow.login_url == "https://www.tiktok.com/login"
    
    def test_prepare_success(self, tmp_path):
        """Test successful preparation."""
        config = {
            "username": "test_user",
            "session_id_path": str(tmp_path / "secrets" / "tiktok_session.txt"),
            "profile_dir": str(tmp_path / "profiles" / "tiktok")
        }
        flow = TikTokCredentialFlow(config)
        
        result = flow.prepare()
        
        assert result is True
        assert flow.prepare_called
        assert flow.session_file == Path(config["session_id_path"])
        assert flow.profile_directory == Path(config["profile_dir"])
    
    def test_prepare_creates_directories(self, tmp_path):
        """Test preparation creates required directories."""
        session_path = tmp_path / "nested" / "secrets" / "tiktok_session.txt"
        profile_dir = tmp_path / "profiles" / "tiktok" / "user"
        config = {
            "session_id_path": str(session_path),
            "profile_dir": str(profile_dir)
        }
        flow = TikTokCredentialFlow(config)
        
        result = flow.prepare()
        
        assert result is True
        assert session_path.parent.exists()
        assert profile_dir.exists()
    
    def test_run_success_with_cookies(self, tmp_path):
        """Test successful login with cookie extraction."""
        config = {
            "username": "test_user",
            "session_id_path": str(tmp_path / "secrets" / "tiktok_session.txt"),
            "profile_dir": str(tmp_path / "profiles" / "tiktok")
        }
        flow = TikTokCredentialFlow(config)
        flow.prepare()
        
        # Mock browser page and context
        mock_page = Mock()
        mock_context = Mock()
        
        # Mock navigation and login detection
        mock_page.goto = Mock()
        mock_page.wait_for_load_state = Mock()
        mock_page.wait_for_timeout = Mock()
        mock_page.url = "https://www.tiktok.com/foryou"
        
        # Mock successful login detection
        mock_page.wait_for_selector = Mock()
        
        # Mock cookie extraction
        mock_cookies = [
            {"name": "sessionid", "value": "test_session_123", "domain": ".tiktok.com"},
            {"name": "tt_chain_token", "value": "test_token_456", "domain": ".tiktok.com"},
            {"name": "other_cookie", "value": "other_value", "domain": ".tiktok.com"}
        ]
        mock_context.cookies.return_value = mock_cookies
        
        # Mock storage state
        mock_storage_state = {
            "cookies": mock_cookies,
            "origins": []
        }
        mock_context.storage_state.return_value = mock_storage_state
        
        # Mock username extraction
        mock_username_element = Mock()
        mock_username_element.get_attribute.return_value = "/@test_user?lang=en"
        mock_page.locator.return_value.first = mock_username_element
        
        result = flow.run(mock_page, mock_context)
        
        assert result["sessionid"] == "test_session_123"
        assert result["tt_chain_token"] == "test_token_456"
        assert result["username"] == "test_user"
        assert "cookies" in result
        assert "storage_state" in result
        assert result["cookies"]["sessionid"] == "test_session_123"
    
    def test_run_missing_sessionid(self, tmp_path):
        """Test run fails when sessionid cookie is missing."""
        config = {
            "session_id_path": str(tmp_path / "secrets" / "tiktok_session.txt"),
            "profile_dir": str(tmp_path / "profiles" / "tiktok")
        }
        flow = TikTokCredentialFlow(config)
        flow.prepare()
        
        # Mock browser page and context
        mock_page = Mock()
        mock_context = Mock()
        
        # Mock navigation and login
        mock_page.goto = Mock()
        mock_page.wait_for_load_state = Mock()
        mock_page.wait_for_selector = Mock()
        mock_page.wait_for_timeout = Mock()
        
        # Mock cookies without sessionid
        mock_cookies = [
            {"name": "other_cookie", "value": "other_value", "domain": ".tiktok.com"}
        ]
        mock_context.cookies.return_value = mock_cookies
        
        with pytest.raises(RuntimeError, match="Failed to extract sessionid cookie"):
            flow.run(mock_page, mock_context)
    
    def test_run_login_timeout(self, tmp_path):
        """Test run fails on login timeout."""
        config = {
            "session_id_path": str(tmp_path / "secrets" / "tiktok_session.txt"),
            "profile_dir": str(tmp_path / "profiles" / "tiktok")
        }
        flow = TikTokCredentialFlow(config)
        flow.prepare()
        
        # Mock browser page and context
        mock_page = Mock()
        mock_context = Mock()
        
        # Mock navigation
        mock_page.goto = Mock()
        mock_page.wait_for_load_state = Mock()
        mock_page.url = "https://www.tiktok.com/login"
        
        # Mock login timeout - selector never appears
        mock_page.wait_for_selector.side_effect = Exception("Timeout")
        
        with pytest.raises(RuntimeError, match="Login timeout"):
            flow.run(mock_page, mock_context)
    
    @patch('uploads.credential_flows.atomic_write_file')
    @patch('requests.get')
    def test_persist_success(self, mock_get, mock_atomic_write):
        """Test successful credential persistence."""
        config = {
            "session_id_path": "secrets/tiktok_session.txt",
            "profile_dir": "profiles/tiktok/test_user"
        }
        flow = TikTokCredentialFlow(config)
        
        credentials = {
            "sessionid": "test_session_123",
            "tt_chain_token": "test_token_456",
            "cookies": {
                "sessionid": "test_session_123",
                "tt_chain_token": "test_token_456"
            },
            "storage_state": {
                "cookies": [],
                "origins": []
            },
            "username": "test_user"
        }
        
        # Mock atomic_write_file to always succeed
        mock_atomic_write.return_value = True
        
        # Mock cookie validation
        mock_response = Mock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response
        
        result = flow.persist(credentials)
        
        # Verify config updates
        assert "upload" in result
        assert "tiktok" in result["upload"]
        assert result["upload"]["tiktok"]["enabled"] is True
        assert result["upload"]["tiktok"]["username"] == "test_user"
        assert result["upload"]["tiktok"]["session_id_path"] == "secrets/tiktok_session.txt"
        assert result["upload"]["tiktok"]["profile_dir"] == "profiles/tiktok/test_user"
        assert result["upload"]["tiktok"]["password"] == ""
        
        # Verify atomic_write_file was called for each secret/storage file
        assert mock_atomic_write.call_count >= 4  # sessionid, tt_chain_token, cookies.json, storage state
        
        # Verify secret files were tracked
        assert config["session_id_path"] in flow.result.secret_files
    
    @patch('uploads.credential_flows.atomic_write_file')
    def test_persist_missing_sessionid(self, mock_atomic_write, tmp_path):
        """Test persistence fails with missing sessionid."""
        config = {
            "session_id_path": str(tmp_path / "secrets" / "tiktok_session.txt"),
            "profile_dir": str(tmp_path / "profiles" / "tiktok")
        }
        flow = TikTokCredentialFlow(config)
        
        credentials = {
            "username": "test_user",
            "cookies": {}
        }
        
        with pytest.raises(RuntimeError, match="No sessionid in credentials"):
            flow.persist(credentials)
    
    @patch('uploads.credential_flows.atomic_write_file')
    @patch('requests.get')
    def test_persist_with_cookie_validation_failure(self, mock_get, mock_atomic_write, tmp_path):
        """Test persistence continues even if cookie validation fails."""
        config = {
            "session_id_path": str(tmp_path / "secrets" / "tiktok_session.txt"),
            "profile_dir": str(tmp_path / "profiles" / "tiktok")
        }
        flow = TikTokCredentialFlow(config)
        
        credentials = {
            "sessionid": "test_session_123",
            "cookies": {"sessionid": "test_session_123"},
            "storage_state": {"cookies": [], "origins": []},
            "username": "test_user"
        }
        
        # Mock atomic_write_file to succeed
        mock_atomic_write.return_value = True
        
        # Mock cookie validation to fail
        mock_get.side_effect = Exception("Network error")
        
        # Should still succeed and return config updates
        result = flow.persist(credentials)
        
        assert "upload" in result
        assert "tiktok" in result["upload"]


class TestFacebookCredentialFlow:
    """Test Facebook credential flow with enhanced implementation."""
    
    def test_flow_initialization(self):
        """Test Facebook flow initialization."""
        config = {
            "app_id": "test_app_id",
            "app_secret": "test_app_secret"
        }
        flow = FacebookCredentialFlow(config)
        
        assert flow.platform == "facebook"
        assert flow.config == config
        assert flow.developers_url == "https://developers.facebook.com"
        assert flow.graph_api_version == "v18.0"
        assert flow.graph_api_url == "https://graph.facebook.com/v18.0"
    
    def test_prepare_success(self):
        """Test successful preparation."""
        config = {}
        flow = FacebookCredentialFlow(config)
        
        result = flow.prepare()
        
        assert result is True
        assert flow.prepare_called
        assert flow.app_secret_file is not None
    
    def test_prepare_with_custom_paths(self, tmp_path):
        """Test preparation with custom secret paths."""
        app_secret_path = tmp_path / "custom" / "fb_app_secret.txt"
        config = {
            "app_secret_path": str(app_secret_path)
        }
        flow = FacebookCredentialFlow(config)
        
        result = flow.prepare()
        
        assert result is True
        assert flow.app_secret_file == Path(str(app_secret_path))
        assert app_secret_path.parent.exists()

    def test_run_coerces_numeric_config_values(self, tmp_path):
        """Test run() coerces numeric config values to strings before using strip()."""
        config = {
            "app_id": 123456789,
            "app_secret": 987654321,
            "page_id": 111222333,
            "app_secret_path": str(tmp_path / "secrets" / "facebook_app_secret.txt"),
            "access_token_path": str(tmp_path / "secrets" / "facebook_access_token.txt"),
            "user_access_token_path": str(tmp_path / "secrets" / "facebook_user_access_token.txt"),
        }
        flow = FacebookCredentialFlow(config)
        assert flow.prepare() is True

        mock_page = Mock()
        mock_context = Mock()

        pages = [
            {
                "id": str(config["page_id"]),
                "name": "Test Page",
                "access_token": "page_token_123",
                "tasks": ["ANALYZE", "ADVERTISE", "MODERATE", "CREATE_CONTENT"],
            }
        ]

        with patch.object(
            flow,
            "_collect_user_access_token_via_oauth",
            return_value="short_user_token",
        ), patch.object(
            flow,
            "_exchange_for_long_lived_user_token",
            return_value="long_lived_user_token",
        ), patch.object(
            flow,
            "_fetch_user_pages",
            return_value=pages,
        ):
            result = flow.run(mock_page, mock_context)

        assert result["app_id"] == str(config["app_id"])
        assert result["app_secret"] == str(config["app_secret"])
        assert result["page_id"] == str(config["page_id"])
        assert result["page_access_token"] == "page_token_123"

    @patch('requests.get')
    def test_fetch_user_pages_success(self, mock_get):
        """Test fetching user's Facebook pages."""
        config = {}
        flow = FacebookCredentialFlow(config)

        # Mock Graph API response
        mock_response = Mock()
        mock_response.json.return_value = {
            "data": [
                {
                    "id": "123456789",
                    "name": "Test Page",
                    "access_token": "page_token_123"
                },
                {
                    "id": "987654321",
                    "name": "Another Page",
                    "access_token": "page_token_456"
                }
            ]
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        pages = flow._fetch_user_pages("user_token_123")
        
        assert len(pages) == 2
        assert pages[0]["id"] == "123456789"
        assert pages[0]["name"] == "Test Page"
        assert pages[0]["access_token"] == "page_token_123"
    
    @patch('requests.get')
    def test_fetch_user_pages_no_pages(self, mock_get):
        """Test handling no pages found."""
        config = {}
        flow = FacebookCredentialFlow(config)
        
        # Mock empty response
        mock_response = Mock()
        mock_response.json.return_value = {"data": []}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        pages = flow._fetch_user_pages("user_token_123")
        
        assert len(pages) == 0
    
    @patch('requests.get')
    def test_fetch_user_pages_error(self, mock_get):
        """Test error handling when fetching pages."""
        config = {}
        flow = FacebookCredentialFlow(config)
        
        # Mock request failure
        mock_get.side_effect = Exception("Network error")
        
        with pytest.raises(RuntimeError, match="Failed to fetch user pages"):
            flow._fetch_user_pages("user_token_123")
    
    @patch('requests.get')
    def test_exchange_for_long_lived_user_token_success(self, mock_get):
        """Test exchanging user token for long-lived version."""
        config = {}
        flow = FacebookCredentialFlow(config)
        
        # Mock token exchange response
        mock_response = Mock()
        mock_response.json.return_value = {
            "access_token": "long_lived_user_token_123",
            "expires_in": 5184000  # 60 days
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        long_lived_token = flow._exchange_for_long_lived_user_token(
            "test_app_id",
            "test_app_secret",
            "short_lived_user_token"
        )
        
        assert long_lived_token == "long_lived_user_token_123"
    
    @patch('requests.get')
    def test_exchange_for_long_lived_user_token_failure(self, mock_get):
        """Test error handling on token exchange failure."""
        config = {}
        flow = FacebookCredentialFlow(config)
        
        # Mock exchange failure
        mock_get.side_effect = Exception("Exchange failed")
        
        with pytest.raises(RuntimeError, match="Failed to exchange user access token"):
            flow._exchange_for_long_lived_user_token(
                "test_app_id",
                "test_app_secret",
                "short_lived_user_token"
            )
    
    @patch('requests.get')
    def test_fetch_page_access_token_success(self, mock_get):
        """Test fetching page access token."""
        config = {}
        flow = FacebookCredentialFlow(config)
        
        # Mock page token response
        mock_response = Mock()
        mock_response.json.return_value = {
            "id": "987654321",
            "name": "Test Page",
            "access_token": "page_token_123"
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        page_token = flow._fetch_page_access_token("987654321", "user_token_123")
        
        assert page_token == "page_token_123"
    
    @patch('requests.get')
    def test_fetch_page_access_token_error(self, mock_get):
        """Test error handling when fetching page token."""
        config = {}
        flow = FacebookCredentialFlow(config)
        
        mock_get.side_effect = Exception("Graph API failure")
        
        with pytest.raises(RuntimeError, match="Failed to fetch page access token"):
            flow._fetch_page_access_token("987654321", "user_token_123")
    
    @patch('uploads.credential_flows.atomic_write_file')
    def test_persist_success(self, mock_atomic_write):
        """Test successful credential persistence with new metadata."""
        config = {
            "access_token_path": "secrets/facebook_access_token.txt"
        }
        flow = FacebookCredentialFlow(config)
        flow.prepare()
        
        credentials = {
            "app_id": "123456789",
            "app_secret": "app_secret_xyz",
            "page_access_token": "page_token_long_lived",
            "page_id": "987654321",
            "page_name": "My Test Page",
            "access_token_updated_at": "2024-01-01T12:00:00Z"
        }
        
        # Mock atomic_write_file to succeed
        mock_atomic_write.return_value = True
        
        result = flow.persist(credentials)
        
        # Verify config updates include new metadata
        assert "upload" in result
        assert "facebook" in result["upload"]
        assert result["upload"]["facebook"]["enabled"] is True
        assert result["upload"]["facebook"]["app_id"] == "123456789"
        assert result["upload"]["facebook"]["app_secret"] == ""  # Should be cleared
        assert result["upload"]["facebook"]["app_secret_path"] == "secrets/facebook_app_secret.txt"
        assert result["upload"]["facebook"]["page_id"] == "987654321"
        assert result["upload"]["facebook"]["page_name"] == "My Test Page"
        assert result["upload"]["facebook"]["access_token_updated_at"] == "2024-01-01T12:00:00Z"
        
        # Verify atomic_write_file was called for both app_secret and access_token
        assert mock_atomic_write.call_count == 2
        
        # Verify secret files were tracked
        assert len(flow.result.secret_files) == 2
    
    @patch('uploads.credential_flows.atomic_write_file')
    def test_persist_missing_app_credentials(self, mock_atomic_write):
        """Test persistence fails with missing app credentials."""
        config = {}
        flow = FacebookCredentialFlow(config)
        flow.prepare()
        
        credentials = {
            "page_access_token": "page_token_123",
            # Missing app_id and app_secret
        }
        
        with pytest.raises(RuntimeError, match="Missing app_id or app_secret"):
            flow.persist(credentials)
    
    @patch('uploads.credential_flows.atomic_write_file')
    def test_persist_missing_page_token(self, mock_atomic_write):
        """Test persistence fails with missing page token."""
        config = {}
        flow = FacebookCredentialFlow(config)
        flow.prepare()
        
        credentials = {
            "app_id": "123456789",
            "app_secret": "app_secret_xyz",
            # Missing page_access_token
        }
        
        with pytest.raises(RuntimeError, match="Missing page_access_token"):
            flow.persist(credentials)
    
    @patch('uploads.credential_flows.atomic_write_file')
    def test_persist_write_failure(self, mock_atomic_write):
        """Test persistence handles write failures."""
        config = {}
        flow = FacebookCredentialFlow(config)
        flow.prepare()
        
        credentials = {
            "app_id": "123456789",
            "app_secret": "app_secret_xyz",
            "page_access_token": "page_token_123",
            "page_id": "987654321"
        }
        
        # Mock write failure
        mock_atomic_write.return_value = False
        
        with pytest.raises(RuntimeError, match="Failed to write"):
            flow.persist(credentials)


class TestInstagramCredentialFlow:
    """Test Instagram credential flow that leverages Facebook credentials."""
    
    def test_flow_initialization(self):
        """Test Instagram flow initialization."""
        config = {}
        flow = InstagramCredentialFlow(config)
        
        assert flow.platform == "instagram"
        assert flow.config == config
        assert flow.graph_api_version == "v18.0"
        assert flow.graph_api_url == "https://graph.facebook.com/v18.0"
    
    def test_prepare_success(self):
        """Test successful preparation."""
        config = {
            "auth_token_path": "secrets/instagram_auth_token.txt"
        }
        flow = InstagramCredentialFlow(config)
        
        result = flow.prepare()
        
        assert result is True
        assert flow.prepare_called
        assert flow.auth_token_file is not None
    
    def test_prepare_directory_creation_failure(self):
        """Test preparation with directory creation failure."""
        config = {
            "auth_token_path": "/invalid/path/that/cannot/be/created/token.txt"
        }
        flow = InstagramCredentialFlow(config)
        
        with patch('pathlib.Path.mkdir', side_effect=PermissionError("Permission denied")):
            result = flow.prepare()
            
            assert result is False
            assert "Failed to create auth token directory" in flow.result.error_message
            assert flow.result.error_category == "file_system"
    
    @patch('requests.get')
    def test_fetch_instagram_account_success(self, mock_get):
        """Test fetching Instagram account from Facebook page."""
        config = {}
        flow = InstagramCredentialFlow(config)
        
        # Mock Graph API response
        mock_response = Mock()
        mock_response.json.return_value = {
            "id": "123456789",
            "connected_instagram_account": {
                "id": "17841400012345678",
                "username": "test_instagram_user"
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        ig_account = flow._fetch_instagram_account("123456789", "test_page_token")
        
        assert ig_account is not None
        assert ig_account["id"] == "17841400012345678"
        assert ig_account["username"] == "test_instagram_user"
        
        # Verify API call
        mock_get.assert_called_once()
        call_args = mock_get.call_args
        assert "connected_instagram_account{id,username}" in str(call_args)
    
    @patch('requests.get')
    def test_fetch_instagram_account_no_account(self, mock_get):
        """Test handling when no Instagram account is connected."""
        config = {}
        flow = InstagramCredentialFlow(config)
        
        # Mock response without Instagram account
        mock_response = Mock()
        mock_response.json.return_value = {
            "id": "123456789"
            # No connected_instagram_account field
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        ig_account = flow._fetch_instagram_account("123456789", "test_page_token")
        
        assert ig_account is None
    
    @patch('requests.get')
    def test_fetch_instagram_account_api_error(self, mock_get):
        """Test error handling when Graph API fails."""
        config = {}
        flow = InstagramCredentialFlow(config)
        
        mock_get.side_effect = Exception("API Error")
        
        with pytest.raises(RuntimeError, match="Failed to fetch Instagram account"):
            flow._fetch_instagram_account("123456789", "test_page_token")
    
    @patch('requests.get')
    def test_validate_instagram_token_success(self, mock_get):
        """Test successful Instagram token validation."""
        config = {}
        flow = InstagramCredentialFlow(config)
        
        # Mock validation response
        mock_response = Mock()
        mock_response.json.return_value = {
            "id": "17841400012345678",
            "username": "test_instagram_user"
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        is_valid = flow._validate_instagram_token("17841400012345678", "test_token")
        
        assert is_valid is True
    
    @patch('requests.get')
    def test_validate_instagram_token_failure(self, mock_get):
        """Test Instagram token validation failure."""
        config = {}
        flow = InstagramCredentialFlow(config)
        
        mock_get.side_effect = Exception("Invalid token")
        
        is_valid = flow._validate_instagram_token("17841400012345678", "bad_token")
        
        assert is_valid is False
    
    @patch('requests.get')
    def test_exchange_for_long_lived_token_success(self, mock_get):
        """Test successful exchange for long-lived Instagram token."""
        config = {}
        flow = InstagramCredentialFlow(config)
        
        mock_response = Mock()
        mock_response.json.return_value = {
            "access_token": "long_lived_token",
            "expires_in": 5184000
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        token = flow._exchange_for_long_lived_instagram_token("short_token", "app_secret")
        
        assert token == "long_lived_token"
    
    @patch('requests.get')
    def test_exchange_for_long_lived_token_failure(self, mock_get):
        """Test token exchange failure falls back to page token."""
        config = {}
        flow = InstagramCredentialFlow(config)
        
        mock_get.side_effect = Exception("Exchange failed")
        
        token = flow._exchange_for_long_lived_instagram_token("fallback_token", "app_secret")
        
        assert token == "fallback_token"
    
    @patch('uploads.credential_flows.atomic_write_file')
    def test_persist_success(self, mock_atomic_write):
        """Test successful credential persistence."""
        config = {
            "auth_token_path": "secrets/instagram_auth_token.txt"
        }
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        credentials = {
            "business_account_id": "17841400012345678",
            "username": "test_instagram_user",
            "auth_token": "instagram_page_token_long_lived",
            "auth_token_updated_at": "2024-01-15T10:30:00Z"
        }
        
        # Mock atomic_write_file to succeed
        mock_atomic_write.return_value = True
        
        result = flow.persist(credentials)
        
        # Verify config updates
        assert "upload" in result
        assert "instagram" in result["upload"]
        assert result["upload"]["instagram"]["enabled"] is True
        assert result["upload"]["instagram"]["business_account_id"] == "17841400012345678"
        assert result["upload"]["instagram"]["username"] == "test_instagram_user"
        assert result["upload"]["instagram"]["auth_token_path"] == "secrets/instagram_auth_token.txt"
        assert result["upload"]["instagram"]["auth_token_updated_at"] == "2024-01-15T10:30:00Z"
        assert result["upload"]["instagram"]["password"] == ""  # Should be cleared
        
        # Verify atomic_write_file was called
        assert mock_atomic_write.call_count == 1
        
        # Verify secret files were tracked
        assert len(flow.result.secret_files) == 1
        assert "secrets/instagram_auth_token.txt" in flow.result.secret_files
    
    @patch('uploads.credential_flows.atomic_write_file')
    def test_persist_missing_business_account_id(self, mock_atomic_write):
        """Test persistence fails with missing business_account_id."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        credentials = {
            "username": "test_user",
            "auth_token": "test_token",
            # Missing business_account_id
        }
        
        with pytest.raises(RuntimeError, match="Missing business_account_id"):
            flow.persist(credentials)
    
    @patch('uploads.credential_flows.atomic_write_file')
    def test_persist_missing_auth_token(self, mock_atomic_write):
        """Test persistence fails with missing auth_token."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        credentials = {
            "business_account_id": "17841400012345678",
            "username": "test_user",
            # Missing auth_token
        }
        
        with pytest.raises(RuntimeError, match="Missing auth_token"):
            flow.persist(credentials)
    
    @patch('uploads.credential_flows.atomic_write_file')
    def test_persist_write_failure(self, mock_atomic_write):
        """Test persistence handles write failures."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        credentials = {
            "business_account_id": "17841400012345678",
            "username": "test_user",
            "auth_token": "test_token",
            "auth_token_updated_at": "2024-01-15T10:30:00Z"
        }
        
        # Mock write failure
        mock_atomic_write.return_value = False
        
        with pytest.raises(RuntimeError, match="Failed to write auth token"):
            flow.persist(credentials)
    
    def test_read_secret_file_success(self):
        """Test reading secret from file."""
        config = {}
        flow = InstagramCredentialFlow(config)
        
        with tempfile.TemporaryDirectory() as temp_dir:
            secret_file = Path(temp_dir) / "test_secret.txt"
            secret_file.write_text("test_secret_value\n")
            
            secret = flow._read_secret_file(str(secret_file))
            
            assert secret == "test_secret_value"
    
    def test_read_secret_file_not_found(self):
        """Test reading non-existent secret file."""
        config = {}
        flow = InstagramCredentialFlow(config)
        
        secret = flow._read_secret_file("/nonexistent/path/secret.txt")
        
        assert secret == ""
    
    @patch('uploads.credential_flows.atomic_write_file')
    @patch('requests.get')
    def test_run_success_with_facebook_credentials(self, mock_get, mock_atomic_write):
        """Test successful run with existing Facebook credentials."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        # Mock browser context (not actually used for Instagram)
        mock_page = Mock()
        mock_context = Mock()
        
        # Mock config manager
        with patch('uploads.credential_flows.global_config_manager') as mock_global_config:
            # Mock upload config
            mock_global_config.get_module.return_value = {
                "facebook": {
                    "app_id": "123456789",
                    "app_secret_path": "secrets/facebook_app_secret.txt",
                    "access_token_path": "secrets/facebook_access_token.txt",
                    "page_id": "987654321"
                }
            }
            
            # Mock reading secret files
            def mock_read_secret(file_path):
                if "app_secret" in file_path:
                    return "test_app_secret"
                elif "access_token" in file_path:
                    return "test_page_token"
                return ""
            
            flow._read_secret_file = mock_read_secret
            
            # Mock Graph API responses
            def mock_get_side_effect(url, **kwargs):
                mock_response = Mock()
                mock_response.raise_for_status = Mock()
                
                if "connected_instagram_account" in kwargs.get("params", {}).get("fields", ""):
                    # Fetch Instagram account
                    mock_response.json.return_value = {
                        "connected_instagram_account": {
                            "id": "17841400012345678",
                            "username": "test_ig_user"
                        }
                    }
                elif "graph.instagram.com" in url:
                    # Token exchange
                    mock_response.json.return_value = {
                        "access_token": "long_lived_token",
                        "expires_in": 5184000
                    }
                else:
                    # Validate token
                    mock_response.json.return_value = {
                        "id": "17841400012345678",
                        "username": "test_ig_user"
                    }
                
                return mock_response
            
            mock_get.side_effect = mock_get_side_effect
            
            # Run flow
            result = flow.run(mock_page, mock_context)
            
            # Verify result
            assert result["business_account_id"] == "17841400012345678"
            assert result["username"] == "test_ig_user"
            assert result["auth_token"] == "long_lived_token"
            assert "auth_token_updated_at" in result
    
    def test_run_missing_facebook_config(self):
        """Test run fails when Facebook config is missing."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        mock_page = Mock()
        mock_context = Mock()
        
        # Mock config manager with no Facebook config
        with patch('uploads.credential_flows.global_config_manager') as mock_global_config:
            mock_global_config.get_module.return_value = {}
            
            with pytest.raises(RuntimeError, match="Facebook configuration not found"):
                flow.run(mock_page, mock_context)
    
    @patch('requests.get')
    def test_run_no_instagram_account_connected_timeout(self, mock_get):
        """Test run fails when no Instagram account connected and manual credentials timeout."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        mock_page = Mock()
        mock_context = Mock()
        
        # Mock config with Facebook credentials
        with patch('uploads.credential_flows.global_config_manager') as mock_global_config:
            mock_global_config.get_module.return_value = {
                "facebook": {
                    "app_id": "123456789",
                    "app_secret_path": "secrets/facebook_app_secret.txt",
                    "access_token_path": "secrets/facebook_access_token.txt",
                    "page_id": "987654321"
                }
            }
            
            # Mock reading secret files
            flow._read_secret_file = lambda path: "test_secret"
            
            # Mock Graph API response with no Instagram account
            mock_response = Mock()
            mock_response.json.return_value = {"id": "987654321"}  # No Instagram account
            mock_response.raise_for_status = Mock()
            mock_get.return_value = mock_response
            
            # Set a very short timeout for the test
            with patch.object(flow, '_wait_for_manual_credential_input', return_value=None):
                with pytest.raises(RuntimeError, match="No Instagram business account connected"):
                    flow.run(mock_page, mock_context)
    
    @patch('requests.get')
    def test_run_no_instagram_account_connected_with_manual_credentials(self, mock_get):
        """Test run succeeds with manual credentials when no Instagram account is connected."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        mock_page = Mock()
        mock_context = Mock()
        
        # Mock config with Facebook credentials
        with patch('uploads.credential_flows.global_config_manager') as mock_global_config:
            mock_global_config.get_module.return_value = {
                "facebook": {
                    "app_id": "123456789",
                    "app_secret_path": "secrets/facebook_app_secret.txt",
                    "access_token_path": "secrets/facebook_access_token.txt",
                    "page_id": "987654321"
                }
            }
            
            # Mock reading secret files
            flow._read_secret_file = lambda path: "test_secret"
            
            # Mock Graph API response with no Instagram account
            mock_response = Mock()
            mock_response.json.return_value = {"id": "987654321"}  # No Instagram account
            mock_response.raise_for_status = Mock()
            mock_get.return_value = mock_response
            
            # Provide manual credentials
            manual_credentials = {
                "business_account_id": "17841400012345678",
                "auth_token": "manual_instagram_token",
                "username": "manual_test_user"
            }
            
            with patch.object(flow, '_wait_for_manual_credential_input', return_value=manual_credentials):
                # Mock token validation to succeed
                def mock_validate(account_id, token):
                    return True
                
                flow._validate_instagram_token = mock_validate
                
                result = flow.run(mock_page, mock_context)
                
                assert result["business_account_id"] == "17841400012345678"
                assert result["username"] == "manual_test_user"
                assert result["auth_token"] == "manual_instagram_token"
    
    @patch('requests.get')
    def test_run_no_instagram_account_connected_invalid_manual_credentials(self, mock_get):
        """Test run fails when manual credentials are invalid."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        mock_page = Mock()
        mock_context = Mock()
        
        # Mock config with Facebook credentials
        with patch('uploads.credential_flows.global_config_manager') as mock_global_config:
            mock_global_config.get_module.return_value = {
                "facebook": {
                    "app_id": "123456789",
                    "app_secret_path": "secrets/facebook_app_secret.txt",
                    "access_token_path": "secrets/facebook_access_token.txt",
                    "page_id": "987654321"
                }
            }
            
            # Mock reading secret files
            flow._read_secret_file = lambda path: "test_secret"
            
            # Mock Graph API response with no Instagram account
            mock_response = Mock()
            mock_response.json.return_value = {"id": "987654321"}  # No Instagram account
            mock_response.raise_for_status = Mock()
            mock_get.return_value = mock_response
            
            # Provide manual credentials
            manual_credentials = {
                "business_account_id": "17841400012345678",
                "auth_token": "invalid_token",
                "username": "test_user"
            }
            
            with patch.object(flow, '_wait_for_manual_credential_input', return_value=manual_credentials):
                # Mock token validation to fail
                def mock_validate(account_id, token):
                    return False
                
                flow._validate_instagram_token = mock_validate
                
                with pytest.raises(RuntimeError, match="Manual Instagram credentials validation failed"):
                    flow.run(mock_page, mock_context)
    
    def test_prompt_for_manual_instagram_creds_returns_credentials(self):
        """Test manual credential prompt returns credentials when provided."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        mock_page = Mock()
        mock_context = Mock()
        
        # Set credentials via the set_manual_credentials method
        expected_credentials = {
            "business_account_id": "17841400012345678",
            "auth_token": "test_token",
            "username": "test_user"
        }
        flow.set_manual_credentials(expected_credentials)
        
        # Call the method and verify it returns the credentials
        result = flow._wait_for_manual_credential_input(timeout_seconds=5, page_id="12345")
        
        assert result == expected_credentials
        # Verify credentials were cleared after reading
        assert flow.result.credentials == {}
    
    def test_prompt_for_manual_instagram_creds_timeout(self):
        """Test manual credential prompt returns None on timeout."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        mock_page = Mock()
        mock_context = Mock()
        
        # Don't set any credentials - should timeout
        result = flow._wait_for_manual_credential_input(timeout_seconds=2, page_id="12345")
        
        assert result is None
    
    def test_prompt_for_manual_instagram_creds_cancelled(self):
        """Test manual credential prompt returns None when flow is cancelled."""
        config = {}
        flow = InstagramCredentialFlow(config)
        flow.prepare()
        
        mock_page = Mock()
        mock_context = Mock()
        
        # Cancel the flow
        flow.cancel()
        
        result = flow._wait_for_manual_credential_input(timeout_seconds=10, page_id="12345")
        
        assert result is None


class TestCredentialAutomationSetManualCredentials:
    """Test set_manual_credentials method in base CredentialFlow class."""
    
    def test_set_manual_credentials_stores_credentials(self):
        """Test that set_manual_credentials stores credentials in result."""
        from uploads.credential_flows import InstagramCredentialFlow
        
        config = {}
        flow = InstagramCredentialFlow(config)
        
        credentials = {
            "business_account_id": "17841400012345678",
            "auth_token": "test_token"
        }
        
        flow.set_manual_credentials(credentials)
        
        assert flow.result.credentials == credentials
    
    def test_set_manual_credentials_copies_dict(self):
        """Test that set_manual_credentials copies the input dict."""
        from uploads.credential_flows import InstagramCredentialFlow
        
        config = {}
        flow = InstagramCredentialFlow(config)
        
        original = {
            "business_account_id": "17841400012345678",
            "auth_token": "test_token"
        }
        
        flow.set_manual_credentials(original)
        
        # Modify original dict
        original["auth_token"] = "modified"
        
        # Verify flow still has original values
        assert flow.result.credentials["auth_token"] == "test_token"


class TestCredentialFlowsIntegration:
    """Integration tests for credential flows with automation manager."""
    
    def setup_method(self):
        """Set up test fixtures."""
        from uploads.credential_automation import CredentialAutomationManager
        CredentialAutomationManager._instance = None
    
    @patch('uploads.credential_automation.sync_playwright')
    @patch('requests.post')
    def test_youtube_flow_with_manager(self, mock_post, mock_sync_playwright):
        """Test YouTube flow execution through automation manager."""
        from uploads.credential_automation import CredentialAutomationManager
        
        # Setup Playwright mocks
        mock_playwright_instance = Mock()
        mock_browser = Mock()
        mock_context = Mock()
        mock_page = Mock()
        
        mock_sync_playwright.return_value.start.return_value = mock_playwright_instance
        mock_playwright_instance.chromium.launch.return_value = mock_browser
        mock_browser.new_context.return_value = mock_context
        mock_context.new_page.return_value = mock_page
        
        # Mock OAuth callback and token exchange
        mock_page.url = "http://localhost:8080/oauth/callback?code=test_auth_code"
        mock_page.wait_for_url = Mock()
        
        mock_response = Mock()
        mock_response.json.return_value = {
            "refresh_token": "test_refresh_token",
            "access_token": "test_access_token",
            "expires_in": 3600
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        # Create manager and flow
        manager = CredentialAutomationManager()
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch('uploads.credential_flows.Path') as mock_path:
                mock_path.return_value = Path(temp_dir)
                
                # Run flow
                flow_id = manager.run_flow(flow, headless=True, reuse_browser=False)
                
                # Wait for completion
                thread = manager._flow_threads[flow_id]
                thread.join(timeout=5.0)
                
                # Verify results
                result = manager.get_flow_result(flow_id)
                assert result.success is True
                assert "refresh_token" in result.credentials
                assert "upload" in result.config_updates


if __name__ == "__main__":
    pytest.main([__file__])