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
    FacebookCredentialFlow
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
        assert flow.scope == "https://www.googleapis.com/auth/youtube.upload"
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
            "scope": "https://www.googleapis.com/auth/youtube.upload"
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
    """Test TikTok credential flow."""
    
    def test_flow_initialization(self):
        """Test TikTok flow initialization."""
        config = {"app_id": "test_app_id"}
        flow = TikTokCredentialFlow(config)
        
        assert flow.platform == "tiktok"
        assert flow.config == config
        assert flow.login_url == "https://business.tiktok.com/"
    
    def test_prepare_success(self):
        """Test successful preparation."""
        config = {"app_id": "test_app_id"}
        flow = TikTokCredentialFlow(config)
        
        result = flow.prepare()
        
        assert result is True
    
    def test_prepare_missing_config(self):
        """Test preparation with missing configuration."""
        config = {}  # Missing app_id
        flow = TikTokCredentialFlow(config)
        
        result = flow.prepare()
        
        assert result is False
        assert "Missing required field: app_id" in flow.result.error_message
    
    def test_run_success(self):
        """Test successful credential retrieval."""
        config = {"app_id": "test_app_id"}
        flow = TikTokCredentialFlow(config)
        
        # Mock browser page and context
        mock_page = Mock()
        mock_context = Mock()
        
        # Mock login completion
        mock_page.wait_for_selector = Mock()
        mock_page.wait_for_load_state = Mock()
        
        # Mock API credential extraction
        mock_api_key_locator = Mock()
        mock_api_key_locator.input_value.return_value = "test_api_key"
        mock_app_secret_locator = Mock()
        mock_app_secret_locator.input_value.return_value = "test_app_secret"
        
        mock_page.locator.side_effect = lambda selector: {
            '[data-testid="api-key"]': mock_api_key_locator,
            '[data-testid="app-secret"]': mock_app_secret_locator
        }[selector]
        
        result = flow.run(mock_page, mock_context)
        
        assert result["api_key"] == "test_api_key"
        assert result["app_secret"] == "test_app_secret"
        assert result["app_id"] == "test_app_id"
    
    def test_persist_success(self):
        """Test successful credential persistence."""
        config = {"app_id": "test_app_id"}
        flow = TikTokCredentialFlow(config)
        
        credentials = {
            "api_key": "test_api_key",
            "app_secret": "test_app_secret",
            "app_id": "test_app_id"
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch('uploads.credential_flows.Path') as mock_path:
                mock_path.return_value = Path(temp_dir)
                
                result = flow.persist(credentials)
                
                # Verify config updates
                assert "upload" in result
                assert "tiktok" in result["upload"]
                assert result["upload"]["tiktok"]["enabled"] is True
                assert result["upload"]["tiktok"]["app_id"] == "test_app_id"
                
                # Verify secret files were created
                api_key_file = Path(temp_dir) / "tiktok_api_key.txt"
                app_secret_file = Path(temp_dir) / "tiktok_app_secret.txt"
                
                assert api_key_file.exists()
                assert api_key_file.read_text() == "test_api_key"
                assert app_secret_file.exists()
                assert app_secret_file.read_text() == "test_app_secret"


class TestFacebookCredentialFlow:
    """Test Facebook credential flow."""
    
    def test_flow_initialization(self):
        """Test Facebook flow initialization."""
        config = {
            "app_id": "test_app_id",
            "app_secret": "test_app_secret"
        }
        flow = FacebookCredentialFlow(config)
        
        assert flow.platform == "facebook"
        assert flow.config == config
        assert flow.auth_url == "https://www.facebook.com/v18.0/dialog/oauth"
    
    def test_prepare_success(self):
        """Test successful preparation."""
        config = {
            "app_id": "test_app_id",
            "app_secret": "test_app_secret"
        }
        flow = FacebookCredentialFlow(config)
        
        result = flow.prepare()
        
        assert result is True
    
    def test_prepare_missing_config(self):
        """Test preparation with missing configuration."""
        config = {
            "app_id": "test_app_id"
            # Missing app_secret
        }
        flow = FacebookCredentialFlow(config)
        
        result = flow.prepare()
        
        assert result is False
        assert "Missing required field: app_secret" in flow.result.error_message
    
    @patch('requests.post')
    def test_run_success(self, mock_post):
        """Test successful OAuth flow execution."""
        config = {
            "app_id": "test_app_id",
            "app_secret": "test_app_secret"
        }
        flow = FacebookCredentialFlow(config)
        
        # Mock browser page and context
        mock_page = Mock()
        mock_context = Mock()
        
        # Mock OAuth callback
        mock_page.url = "http://localhost:8080/fb/callback?code=test_auth_code"
        mock_page.wait_for_url = Mock()
        
        # Mock token exchange
        mock_response = Mock()
        mock_response.json.return_value = {
            "access_token": "test_access_token",
            "expires_in": 3600
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        result = flow.run(mock_page, mock_context)
        
        assert result["access_token"] == "test_access_token"
        assert result["expires_in"] == 3600
        assert result["app_id"] == "test_app_id"
        assert result["app_secret"] == "test_app_secret"
    
    def test_persist_success(self):
        """Test successful credential persistence."""
        config = {
            "app_id": "test_app_id",
            "app_secret": "test_app_secret"
        }
        flow = FacebookCredentialFlow(config)
        
        credentials = {
            "access_token": "test_access_token",
            "expires_in": 3600,
            "app_id": "test_app_id",
            "app_secret": "test_app_secret"
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch('uploads.credential_flows.Path') as mock_path:
                mock_path.return_value = Path(temp_dir)
                
                result = flow.persist(credentials)
                
                # Verify config updates
                assert "upload" in result
                assert "facebook" in result["upload"]
                assert result["upload"]["facebook"]["enabled"] is True
                assert result["upload"]["facebook"]["app_id"] == "test_app_id"
                
                # Verify secret file was created
                token_file = Path(temp_dir) / "facebook_access_token.txt"
                assert token_file.exists()
                assert token_file.read_text() == "test_access_token"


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