"""
Test specifically for YouTube OAuth callback server port cleanup issue.

This test verifies that the callback server properly cleans up the port
even when the OAuth flow fails or is cancelled.
"""

import time
import threading
from unittest.mock import Mock, patch

import pytest

pytestmark = pytest.mark.integration

from uploads.credential_flows import YouTubeOAuthFlow, YouTubeCallbackHandler


class TestYouTubeOAuthPortCleanup:
    """Test YouTube OAuth port cleanup functionality."""
    
    def test_port_cleanup_after_server_start(self):
        """Test that port is properly released after server shutdown."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        flow.prepare()
        
        # Port should be available initially
        assert flow._is_port_available(8080) is True
        
        # Start server
        server, server_thread = flow._start_callback_server()
        
        # Port should not be available while server is running
        assert flow._is_port_available(8080) is False
        
        # Clean up server
        server.shutdown()
        server_thread.join(timeout=2)
        server.server_close()
        
        # Give socket time to release
        time.sleep(0.1)
        
        # Port should be available again
        assert flow._is_port_available(8080) is True
    
    def test_multiple_server_starts_on_same_port(self):
        """Test that multiple servers can be started on same port sequentially."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        
        # First server
        flow1 = YouTubeOAuthFlow(config)
        flow1.prepare()
        server1, thread1 = flow1._start_callback_server()
        
        # Clean up first server
        server1.shutdown()
        thread1.join(timeout=2)
        server1.server_close()
        
        time.sleep(0.1)
        
        # Second server should be able to start on same port
        flow2 = YouTubeOAuthFlow(config)
        flow2.prepare()
        
        # This should not raise an exception
        server2, thread2 = flow2._start_callback_server()
        
        # Clean up second server
        server2.shutdown()
        thread2.join(timeout=2)
        server2.server_close()
    
    @patch('requests.post')
    @patch('requests.get')  
    def test_port_cleanup_during_oauth_flow_exception(self, mock_get, mock_post):
        """Test port cleanup when exception occurs during OAuth flow."""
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
        
        # Mock token exchange success
        token_response = Mock()
        token_response.json.return_value = {
            "refresh_token": "test_refresh_token",
            "access_token": "test_access_token",
            "expires_in": 3600,
            "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
        }
        token_response.raise_for_status = Mock()
        mock_post.return_value = token_response
        
        # Mock channel fetch failure (this will cause exception)
        mock_get.side_effect = Exception("403 Forbidden - Channel fetch failed")
        
        # Simulate callback
        YouTubeCallbackHandler.oauth_code = "test_auth_code"
        
        # Port should be available before
        assert flow._is_port_available(8080) is True
        
        # Run OAuth flow - this should fail with exception
        try:
            flow.run(mock_page, mock_context)
            assert False, "Expected exception but none was raised"
        except Exception as e:
            assert "OAuth flow failed" in str(e)
        
        # Port should be available after exception (cleanup should have happened)
        time.sleep(0.1)
        assert flow._is_port_available(8080) is True
    
    def test_so_reuseaddr_socket_option(self):
        """Test that SO_REUSEADDR socket option is set."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        flow.prepare()
        
        # Start server
        server, server_thread = flow._start_callback_server()
        
        # Check that SO_REUSEADDR is set
        import socket
        reuse_value = server.socket.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR)
        assert reuse_value == 1, "SO_REUSEADDR should be set to 1"
        
        # Clean up
        server.shutdown()
        server_thread.join(timeout=2)
        server.server_close()
    
    def test_server_thread_is_daemon(self):
        """Test that server thread is marked as daemon."""
        config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        flow = YouTubeOAuthFlow(config)
        flow.prepare()
        
        # Start server
        server, server_thread = flow._start_callback_server()
        
        # Thread should be daemon
        assert server_thread.daemon is True
        
        # Clean up
        server.shutdown()
        server_thread.join(timeout=2)
        server.server_close()
