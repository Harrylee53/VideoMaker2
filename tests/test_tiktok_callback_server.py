#!/usr/bin/env python3
"""
Test script to validate TikTok callback server implementation.
Tests the new callback-based authentication flow.
"""

import sys
import time
import threading
import socket
from unittest.mock import Mock, MagicMock, patch
from http.server import HTTPServer
from urllib.parse import urlparse

import pytest

pytestmark = pytest.mark.integration

sys.path.insert(0, '/home/engine/project')

from uploads.credential_flows import TikTokSessionCredentialFlow, TikTokCallbackHandler


def test_callback_handler_basic():
    """Test TikTokCallbackHandler basic functionality."""
    print("\n🧪 Test 1: TikTokCallbackHandler basic functionality")
    
    # Reset class variables
    TikTokCallbackHandler.session_id = None
    TikTokCallbackHandler.cookies = {}
    
    # Test cookie parsing by creating a minimal handler instance
    # We'll create a mock handler that inherits from the real one
    class TestableTikTokCallbackHandler(TikTokCallbackHandler):
        def __init__(self):
            # Skip the BaseHTTPRequestHandler __init__
            pass
    
    try:
        # Test cookie parsing
        handler = TestableTikTokCallbackHandler()
        cookie_header = "sessionid=test_session_1234567890; other=value"
        parsed_cookies = handler._parse_cookies(cookie_header)
        
        if 'sessionid' in parsed_cookies and parsed_cookies['sessionid'] == 'test_session_1234567890':
            print("   ✅ Cookie parsing works")
            print(f"   ℹ️  Parsed cookies: {parsed_cookies}")
            return True
        else:
            print("   ❌ Cookie parsing failed")
            return False
    except Exception as e:
        print(f"   ❌ Exception in callback handler: {e}")
        return False


def test_callback_server_startup():
    """Test that callback server can be started."""
    print("\n🧪 Test 2: Callback server startup")
    
    config = {
        'session_id_path': '/tmp/test_session.txt',
        'callback_port': 9999  # Use non-standard port for testing
    }
    
    flow = TikTokSessionCredentialFlow(config)
    
    try:
        # Test port availability check
        if flow._is_port_available(9999):
            print("   ✅ Port availability check works")
        else:
            print("   ❌ Port availability check failed")
            return False
        
        # Test server startup
        flow._start_callback_server()
        
        if flow._server is not None:
            print("   ✅ Callback server started successfully")
            
            # Clean up
            flow.cleanup()
            return True
        else:
            print("   ❌ Callback server failed to start")
            return False
            
    except Exception as e:
        print(f"   ❌ Exception starting callback server: {e}")
        flow.cleanup()
        return False


def test_callback_detection():
    """Test callback detection logic."""
    print("\n🧪 Test 3: Callback detection logic")
    
    config = {'session_id_path': '/tmp/test_session.txt'}
    flow = TikTokSessionCredentialFlow(config)
    
    # Reset callback handler state
    TikTokCallbackHandler.session_id = None
    TikTokCallbackHandler.cookies = {}
    
    try:
        # Test with no callback (should timeout quickly)
        result = flow._wait_for_callback(timeout=1)
        
        if result is None:
            print("   ✅ Timeout handling works")
        else:
            print("   ❌ Unexpected callback detection")
            return False
        
        # Test with session ID in callback handler
        TikTokCallbackHandler.session_id = "test_session_1234567890"
        result = flow._wait_for_callback(timeout=1)
        
        if result == "test_session_1234567890":
            print("   ✅ Session ID detection works")
        else:
            print(f"   ❌ Session ID detection failed: got {result}")
            return False
        
        # Test with cookies in callback handler
        TikTokCallbackHandler.session_id = None
        TikTokCallbackHandler.cookies = {'sessionid': 'cookie_session_1234567890'}
        result = flow._wait_for_callback(timeout=1)
        
        if result == 'cookie_session_1234567890':
            print("   ✅ Cookie-based session detection works")
        else:
            print(f"   ❌ Cookie detection failed: got {result}")
            return False
        
        return True
        
    except Exception as e:
        print(f"   ❌ Exception in callback detection: {e}")
        return False


def test_prepare_method():
    """Test the prepare method."""
    print("\n🧪 Test 4: Prepare method")
    
    config = {
        'session_id_path': '/tmp/test_session.txt',
        'callback_port': 9998  # Different port for this test
    }
    
    flow = TikTokSessionCredentialFlow(config)
    
    try:
        result = flow.prepare()
        
        if result:
            print("   ✅ Prepare method succeeded")
            print(f"   ℹ️  Callback port: {flow.callback_port}")
            print(f"   ℹ️  Redirect URI: {flow.redirect_uri}")
            return True
        else:
            print(f"   ❌ Prepare method failed: {flow.result.error_message}")
            return False
            
    except Exception as e:
        print(f"   ❌ Exception in prepare method: {e}")
        return False


def test_run_method_integration():
    """Test the full run() method with mocked components."""
    print("\n🧪 Test 5: run() method integration")
    
    config = {
        'session_id_path': '/tmp/test_session.txt',
        'callback_port': 9997  # Yet another port
    }
    
    flow = TikTokSessionCredentialFlow(config)
    
    # Mock page and context (won't be used in callback approach)
    mock_page = Mock()
    mock_context = Mock()
    
    try:
        # Start a thread to simulate callback after a short delay
        def simulate_callback():
            time.sleep(0.5)
            TikTokCallbackHandler.session_id = "integration_test_session_1234567890"
        
        callback_thread = threading.Thread(target=simulate_callback, daemon=True)
        callback_thread.start()
        
        result = flow.run(mock_page, mock_context)
        
        if result and 'session_id' in result:
            print(f"   ✅ run() completed successfully")
            print(f"   ℹ️  Session ID: {result['session_id'][:20]}...")
            print(f"   ℹ️  Callback port: {result['callback_port']}")
            return True
        else:
            print(f"   ❌ run() returned unexpected result: {result}")
            return False
        
    except Exception as e:
        print(f"   ❌ run() raised exception: {e}")
        return False


def test_port_conflict_handling():
    """Test handling of port conflicts."""
    print("\n🧪 Test 6: Port conflict handling")
    
    # First, occupy a port
    test_port = 9996
    
    try:
        # Create a socket to occupy the port
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(('localhost', test_port))
        
        config = {
            'session_id_path': '/tmp/test_session.txt',
            'callback_port': test_port
        }
        
        flow = TikTokSessionCredentialFlow(config)
        result = flow.prepare()
        
        if not result and "not available" in flow.result.error_message:
            print("   ✅ Port conflict detected correctly")
            return True
        else:
            print("   ❌ Port conflict not handled properly")
            return False
            
    except Exception as e:
        print(f"   ❌ Exception in port conflict test: {e}")
        return False
    finally:
        try:
            sock.close()
        except OSError:
            pass


def test_cleanup_method():
    """Test the cleanup method."""
    print("\n🧪 Test 7: Cleanup method")
    
    config = {
        'session_id_path': '/tmp/test_session.txt',
        'callback_port': 9995
    }
    
    flow = TikTokSessionCredentialFlow(config)
    
    try:
        # Start server first
        flow._start_callback_server()
        
        if flow._server is None:
            print("   ❌ Server not started for cleanup test")
            return False
        
        # Test cleanup
        flow.cleanup()
        
        if flow._server is None and flow._server_thread is None:
            print("   ✅ Cleanup method works correctly")
            return True
        else:
            print("   ❌ Cleanup method failed to clean up properly")
            return False
            
    except Exception as e:
        print(f"   ❌ Exception in cleanup test: {e}")
        flow.cleanup()
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("TikTok Callback Server Implementation - Test Suite")
    print("=" * 60)
    
    tests = [
        test_callback_handler_basic,
        test_callback_server_startup,
        test_callback_detection,
        test_prepare_method,
        test_run_method_integration,
        test_port_conflict_handling,
        test_cleanup_method
    ]
    
    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"   ❌ Test failed with exception: {e}")
            import traceback
            traceback.print_exc()
            results.append(False)
    
    print("\n" + "=" * 60)
    print(f"Results: {sum(results)}/{len(results)} tests passed")
    print("=" * 60)
    
    if all(results):
        print("\n🎉 ALL TESTS PASSED!")
        print("\n✅ TikTok callback server implementation is working:")
        print("   • Callback handler captures session cookies")
        print("   • Callback server starts and listens on configured port")
        print("   • Session ID detection from callback works")
        print("   • Cookie-based session detection works")
        print("   • Prepare method validates configuration")
        print("   • Full run() method integration works")
        print("   • Port conflict detection works")
        print("   • Cleanup properly shuts down server")
        print("   • No more Playwright monitoring (no bot detection!)")
        return 0
    else:
        print("\n❌ Some tests failed")
        return 1


if __name__ == "__main__":
    exit(main())
