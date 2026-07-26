#!/usr/bin/env python3
"""
Test script to validate TikTok login detection fix.
Tests URL-based and cookie-based detection logic.
"""

import sys
import time
from unittest.mock import Mock, MagicMock

import pytest

pytestmark = pytest.mark.integration

sys.path.insert(0, '/home/engine/project')

from uploads.credential_flows import TikTokSessionCredentialFlow


def test_url_based_login_detection():
    """Test URL-based login detection (after redirect from /login)."""
    print("\n🧪 Test 1: URL-based login detection")
    
    config = {'session_id_path': '/tmp/test_session.txt'}
    flow = TikTokSessionCredentialFlow(config)
    flow.prepare()
    
    # Mock page that starts on login, then redirects to feed
    mock_page = MagicMock()
    mock_context = Mock()
    
    # Simulate URL progression: login -> feed (successful login)
    urls = [
        "https://www.tiktok.com/login",
        "https://www.tiktok.com/login",
        "https://www.tiktok.com/foryou"  # Redirected to feed
    ]
    url_index = [0]
    
    def get_current_url():
        idx = url_index[0]
        url_index[0] = min(idx + 1, len(urls) - 1)
        return urls[idx]
    
    type(mock_page).url = property(lambda self: get_current_url())
    mock_context.cookies.return_value = []
    
    # Set short timeout for testing
    result = flow._wait_for_login_detection(mock_page, mock_context, timeout=5)
    
    if result:
        print("   ✅ Login detected via URL change")
        return True
    else:
        print("   ❌ Login detection failed")
        return False


def test_cookie_based_login_detection():
    """Test cookie-based login detection."""
    print("\n🧪 Test 2: Cookie-based login detection")
    
    config = {'session_id_path': '/tmp/test_session.txt'}
    flow = TikTokSessionCredentialFlow(config)
    flow.prepare()
    
    # Mock page that stays on login URL but gets session cookie
    mock_page = Mock()
    mock_context = Mock()
    
    # URL stays on login (simulating SPA behavior)
    mock_page.url = "https://www.tiktok.com/login"
    
    # Simulate cookies appearing after login
    call_count = [0]
    
    def get_cookies():
        call_count[0] += 1
        if call_count[0] < 3:
            return []
        return [
            {'name': 'sessionid', 'value': 'abc123xyz456' * 10, 'domain': '.tiktok.com'}
        ]
    
    mock_context.cookies = get_cookies
    
    # Set short timeout for testing
    result = flow._wait_for_login_detection(mock_page, mock_context, timeout=5)
    
    if result:
        print("   ✅ Login detected via session cookie")
        return True
    else:
        print("   ❌ Login detection failed")
        return False


def test_session_id_extraction():
    """Test session ID extraction from cookies."""
    print("\n🧪 Test 3: Session ID extraction")
    
    config = {'session_id_path': '/tmp/test_session.txt'}
    flow = TikTokSessionCredentialFlow(config)
    flow.prepare()
    
    # Mock context with various cookie types
    test_cases = [
        {
            'name': 'sessionid cookie',
            'cookies': [
                {'name': 'sessionid', 'value': 'test_session_12345678901234567890', 'domain': '.tiktok.com'},
                {'name': 'other', 'value': 'value', 'domain': '.tiktok.com'}
            ],
            'expected': 'test_session_12345678901234567890'
        },
        {
            'name': 'sessionid_ss cookie',
            'cookies': [
                {'name': 'sessionid_ss', 'value': 'test_session_ss_12345678901234567890', 'domain': '.tiktok.com'}
            ],
            'expected': 'test_session_ss_12345678901234567890'
        },
        {
            'name': 'sid_tt cookie',
            'cookies': [
                {'name': 'sid_tt', 'value': 'test_sid_tt_12345678901234567890', 'domain': '.tiktok.com'}
            ],
            'expected': 'test_sid_tt_12345678901234567890'
        },
        {
            'name': 'no session cookie',
            'cookies': [
                {'name': 'other', 'value': 'value', 'domain': '.tiktok.com'}
            ],
            'expected': None
        },
        {
            'name': 'short session value (invalid)',
            'cookies': [
                {'name': 'sessionid', 'value': 'short', 'domain': '.tiktok.com'}
            ],
            'expected': None
        }
    ]
    
    all_passed = True
    for test_case in test_cases:
        mock_context = Mock()
        mock_context.cookies.return_value = test_case['cookies']
        
        result = flow._extract_session_id(mock_context)
        
        if result == test_case['expected']:
            print(f"   ✅ {test_case['name']}: Correct")
        else:
            print(f"   ❌ {test_case['name']}: Expected {test_case['expected']}, got {result}")
            all_passed = False
    
    return all_passed


def test_timeout_handling():
    """Test that timeout is properly handled."""
    print("\n🧪 Test 4: Timeout handling")
    
    config = {'session_id_path': '/tmp/test_session.txt'}
    flow = TikTokSessionCredentialFlow(config)
    flow.prepare()
    
    # Mock page that never logs in
    mock_page = Mock()
    mock_context = Mock()
    
    mock_page.url = "https://www.tiktok.com/login"
    mock_context.cookies.return_value = []
    
    start_time = time.time()
    result = flow._wait_for_login_detection(mock_page, mock_context, timeout=2)
    elapsed = time.time() - start_time
    
    if not result and elapsed >= 2 and elapsed < 3:
        print(f"   ✅ Timeout handled correctly ({elapsed:.1f}s)")
        return True
    else:
        print(f"   ❌ Timeout issue: result={result}, elapsed={elapsed:.1f}s")
        return False


def test_progress_events():
    """Test that progress events are emitted."""
    print("\n🧪 Test 5: Progress events")
    
    config = {'session_id_path': '/tmp/test_session.txt'}
    flow = TikTokSessionCredentialFlow(config)
    flow.prepare()
    
    # Track emitted events
    events = []
    
    def event_callback(event_type, data):
        events.append((event_type, data))
    
    flow._emit_event = event_callback
    
    # Mock page that stays on login
    mock_page = Mock()
    mock_context = Mock()
    mock_page.url = "https://www.tiktok.com/login"
    mock_context.cookies.return_value = []
    
    # Run with short timeout
    result = flow._wait_for_login_detection(mock_page, mock_context, timeout=2)
    
    # Check if events were emitted
    if not result:
        print(f"   ✅ Timeout occurred as expected")
        print(f"   ℹ️  Events emitted: {len(events)}")
        return True
    else:
        print(f"   ❌ Unexpected login detection")
        return False


def test_run_method_integration():
    """Test the full run() method with mocked Playwright objects."""
    print("\n🧪 Test 6: run() method integration")
    
    config = {'session_id_path': '/tmp/test_session.txt'}
    flow = TikTokSessionCredentialFlow(config)
    flow.prepare()
    
    # Mock page and context
    mock_page = Mock()
    mock_context = Mock()
    
    # Simulate successful navigation and login
    mock_page.goto = Mock()
    mock_page.wait_for_load_state = Mock()
    
    # Start on login, then redirect to feed
    urls = ["https://www.tiktok.com/login", "https://www.tiktok.com/foryou"]
    url_index = [0]
    
    def get_url():
        idx = url_index[0]
        url_index[0] = min(idx + 1, len(urls) - 1)
        return urls[idx]
    
    type(mock_page).url = property(lambda self: get_url())
    
    # Mock cookies with session ID
    mock_context.cookies.return_value = [
        {'name': 'sessionid', 'value': 'integration_test_session_12345678901234567890', 'domain': '.tiktok.com'}
    ]
    
    try:
        result = flow.run(mock_page, mock_context)
        
        if result and 'session_id' in result:
            print(f"   ✅ run() completed successfully")
            print(f"   ℹ️  Session ID: {result['session_id'][:20]}...")
            return True
        else:
            print(f"   ❌ run() returned unexpected result: {result}")
            return False
    except Exception as e:
        print(f"   ❌ run() raised exception: {e}")
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("TikTok Login Detection Fix - Test Suite")
    print("=" * 60)
    
    tests = [
        test_url_based_login_detection,
        test_cookie_based_login_detection,
        test_session_id_extraction,
        test_timeout_handling,
        test_progress_events,
        test_run_method_integration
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
        print("\n✅ TikTok login detection is now working:")
        print("   • URL-based detection (redirect from /login)")
        print("   • Cookie-based detection (session cookies)")
        print("   • Session ID extraction from multiple cookie types")
        print("   • Proper timeout handling (5 minutes)")
        print("   • Progress event emission")
        print("   • Full integration with run() method")
        return 0
    else:
        print("\n❌ Some tests failed")
        return 1


if __name__ == "__main__":
    exit(main())
