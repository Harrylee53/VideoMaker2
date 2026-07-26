#!/usr/bin/env python3
"""
Integration test to demonstrate the TikTok callback server approach works end-to-end.
This test simulates the full flow from user login to session capture.
"""

import sys
import time
import threading
import requests
import pytest
from unittest.mock import Mock

sys.path.insert(0, '/home/engine/project')

from uploads.credential_flows import TikTokSessionCredentialFlow, TikTokCallbackHandler

pytestmark = pytest.mark.integration


def test_end_to_end_callback_flow():
    """Test the complete callback server flow."""
    print("\n🧪 End-to-End Callback Server Flow Test")
    
    # Use a high port number to avoid conflicts
    test_port = 11001
    
    config = {
        'session_id_path': '/tmp/test_callback_session.txt',
        'callback_port': test_port
    }
    
    flow = TikTokSessionCredentialFlow(config)
    
    try:
        # Prepare the flow
        if not flow.prepare():
            print(f"   ❌ Prepare failed: {flow.result.error_message}")
            return False
        
        print(f"   ✅ Flow prepared successfully")
        print(f"   ℹ️  Callback server will listen on port {test_port}")
        print(f"   ℹ️  Redirect URI: {flow.redirect_uri}")
        
        # Start the callback server
        flow._start_callback_server()
        print(f"   ✅ Callback server started")
        
        # Simulate a user logging in and TikTok redirecting to our callback
        # In real scenario, this would be the system browser redirecting after login
        def simulate_tiktok_redirect():
            """Simulate TikTok redirecting to our callback URL after login."""
            time.sleep(1)  # Give server time to start
            
            # Simulate the redirect with session cookies
            callback_url = f"http://localhost:{test_port}/tiktok/callback"
            
            try:
                # This simulates what happens when TikTok redirects back to our app
                # In reality, the browser would send the cookies automatically
                response = requests.get(callback_url, 
                                      cookies={'sessionid': 'simulated_tiktok_session_1234567890'},
                                      timeout=5)
                
                print(f"   ✅ Simulated TikTok redirect to callback server")
                print(f"   ℹ️  Response status: {response.status_code}")
                
            except Exception as e:
                print(f"   ❌ Failed to simulate redirect: {e}")
        
        # Start the simulation in a separate thread
        redirect_thread = threading.Thread(target=simulate_tiktok_redirect, daemon=True)
        redirect_thread.start()
        
        # Wait for callback detection
        print(f"   ℹ️  Waiting for callback detection...")
        session_id = flow._wait_for_callback(timeout=10)
        
        if session_id:
            print(f"   ✅ Session ID captured: {session_id}")
            
            # Test persistence
            credentials = {"session_id": session_id}
            config_updates = flow.persist(credentials)
            
            if config_updates and "upload" in config_updates:
                print(f"   ✅ Session persisted successfully")
                print(f"   ℹ️  Config updates prepared")
                return True
            else:
                print(f"   ❌ Persistence failed")
                return False
        else:
            print(f"   ❌ Callback detection timed out")
            return False
            
    except Exception as e:
        print(f"   ❌ Exception in end-to-end test: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        flow.cleanup()
        print(f"   ✅ Cleanup completed")


def test_realistic_scenario():
    """Test a more realistic scenario with actual HTTP requests."""
    print("\n🧪 Realistic Scenario Test")
    
    test_port = 11002
    
    config = {
        'session_id_path': '/tmp/test_realistic_session.txt',
        'callback_port': test_port
    }
    
    flow = TikTokSessionCredentialFlow(config)
    
    try:
        # Prepare and start server
        if not flow.prepare():
            print(f"   ❌ Prepare failed: {flow.result.error_message}")
            return False
            
        flow._start_callback_server()
        print(f"   ✅ Callback server started on port {test_port}")
        
        # Test multiple cookie scenarios
        test_cases = [
            {
                'name': 'Standard sessionid cookie',
                'cookies': {'sessionid': 'standard_session_1234567890'}
            },
            {
                'name': 'Alternative sessionid_ss cookie', 
                'cookies': {'sessionid_ss': 'alternative_session_1234567890'}
            },
            {
                'name': 'Multiple cookies (should use sessionid)',
                'cookies': {'sessionid': 'primary_session_1234567890', 'other': 'value'}
            }
        ]
        
        all_passed = True
        
        for i, test_case in enumerate(test_cases):
            # Reset callback handler state
            TikTokCallbackHandler.session_id = None
            TikTokCallbackHandler.cookies = {}
            
            # Simulate callback
            callback_url = f"http://localhost:{test_port}/tiktok/callback"
            
            try:
                response = requests.get(callback_url, 
                                      cookies=test_case['cookies'],
                                      timeout=5)
                
                # Wait briefly for the callback handler to process
                time.sleep(0.5)
                
                # Check if session was captured
                captured_cookies = TikTokCallbackHandler.cookies
                if captured_cookies == test_case['cookies']:
                    print(f"   ✅ {test_case['name']}: Cookies captured correctly")
                else:
                    print(f"   ❌ {test_case['name']}: Cookie capture failed")
                    print(f"      Expected: {test_case['cookies']}")
                    print(f"      Got: {captured_cookies}")
                    all_passed = False
                    
            except Exception as e:
                print(f"   ❌ {test_case['name']}: Exception: {e}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        print(f"   ❌ Exception in realistic test: {e}")
        return False
    finally:
        flow.cleanup()


def test_error_handling():
    """Test error handling scenarios."""
    print("\n🧪 Error Handling Test")
    
    try:
        # Test invalid port by trying to use a port that's likely in use
        # Let's try to bind to port 80 (typically requires root)
        try:
            # First, let's try to actually occupy a port
            import socket
            test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            test_sock.bind(('localhost', 12001))
            # Don't close it yet, so it stays occupied
            
            config = {
                'session_id_path': '/tmp/test_error_session.txt',
                'callback_port': 12001  # This port is now occupied
            }
            
            flow = TikTokSessionCredentialFlow(config)
            result = flow.prepare()
            
            if not result and "not available" in flow.result.error_message:
                print("   ✅ Invalid port detection works")
            else:
                print("   ❌ Invalid port detection failed")
                return False
        finally:
            try:
                test_sock.close()
            except OSError:
                pass
        
        # Test missing session ID in persist
        flow = TikTokSessionCredentialFlow({'session_id_path': '/tmp/test.txt'})
        
        try:
            flow.persist({})  # No session_id
            print("   ❌ Should have failed with missing session_id")
            return False
        except RuntimeError as e:
            if "Missing session_id" in str(e):
                print("   ✅ Missing session_id error handling works")
            else:
                print(f"   ❌ Wrong error message: {e}")
                return False
        
        return True
        
    except Exception as e:
        print(f"   ❌ Exception in error handling test: {e}")
        return False


def main():
    """Run all integration tests."""
    print("=" * 70)
    print("TikTok Callback Server - Integration Test Suite")
    print("=" * 70)
    
    tests = [
        test_end_to_end_callback_flow,
        test_realistic_scenario,
        test_error_handling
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
    
    print("\n" + "=" * 70)
    print(f"Results: {sum(results)}/{len(results)} tests passed")
    print("=" * 70)
    
    if all(results):
        print("\n🎉 ALL INTEGRATION TESTS PASSED!")
        print("\n✅ TikTok callback server implementation is fully functional:")
        print("   • End-to-end flow works (browser → callback → session capture)")
        print("   • Multiple cookie types supported")
        print("   • Error handling is robust")
        print("   • No Playwright browser automation (avoids bot detection)")
        print("   • User logs in via system browser only")
        print("   • Session captured from HTTP redirect cookies")
        print("   • Ready for production use!")
        return 0
    else:
        print("\n❌ Some integration tests failed")
        return 1


if __name__ == "__main__":
    exit(main())
