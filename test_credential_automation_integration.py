#!/usr/bin/env python3
"""
Simple integration test for credential automation system.
Demonstrates that the system can be imported and basic functionality works.
"""

import sys
import tempfile
from pathlib import Path

# Test imports
try:
    from uploads.credential_automation import (
        CredentialAutomationManager,
        CredentialFlow,
        CredentialFlowStatus,
        atomic_write_file,
        persist_config_updates
    )
    print("✅ Core credential automation imports successful")
except ImportError as e:
    print(f"❌ Import error: {e}")
    sys.exit(1)

# Test example flow imports
try:
    from uploads.credential_flows import (
        YouTubeOAuthFlow,
        TikTokCredentialFlow,
        FacebookCredentialFlow
    )
    print("✅ Example flow imports successful")
except ImportError as e:
    print(f"❌ Flow import error: {e}")
    sys.exit(1)

# Test atomic write functionality
def test_atomic_write():
    """Test atomic write function."""
    print("Testing atomic write functionality...")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        test_file = Path(temp_dir) / "test_file.txt"
        test_content = "test content"
        
        result = atomic_write_file(test_file, test_content)
        
        if result and test_file.exists() and test_file.read_text() == test_content:
            print("✅ Atomic write functionality works")
            return True
        else:
            print("❌ Atomic write functionality failed")
            return False

# Test flow creation and basic setup
def test_flow_creation():
    """Test basic flow creation."""
    print("Testing flow creation...")
    
    try:
        # Test YouTube flow
        youtube_config = {
            "client_id": "test_client_id",
            "client_secret": "test_client_secret"
        }
        youtube_flow = YouTubeOAuthFlow(youtube_config)
        
        assert youtube_flow.platform == "youtube"
        assert youtube_flow.config == youtube_config
        print("✅ YouTube flow creation works")
        
        # Test TikTok flow
        tiktok_config = {"app_id": "test_app_id"}
        tiktok_flow = TikTokCredentialFlow(tiktok_config)
        
        assert tiktok_flow.platform == "tiktok"
        assert tiktok_flow.config == tiktok_config
        print("✅ TikTok flow creation works")
        
        # Test Facebook flow
        facebook_config = {
            "app_id": "test_app_id",
            "app_secret": "test_app_secret"
        }
        facebook_flow = FacebookCredentialFlow(facebook_config)
        
        assert facebook_flow.platform == "facebook"
        assert facebook_flow.config == facebook_config
        print("✅ Facebook flow creation works")
        
        return True
        
    except Exception as e:
        print(f"❌ Flow creation failed: {e}")
        return False

# Mock flow for testing (minimal implementation)
class MockCredentialFlow(CredentialFlow):
    def __init__(self, platform, config):
        super().__init__(platform, config)
        self.prepare_called = False
    
    def prepare(self) -> bool:
        self.prepare_called = True
        return True
    
    def run(self, page, context) -> dict:
        return {"mock_token": "test_token"}
    
    def persist(self, credentials: dict) -> dict:
        return {"test": "config_update"}


def test_manager_functionality():
    """Test basic manager functionality."""
    print("Testing manager functionality...")
    
    try:
        manager = CredentialAutomationManager.get_instance()
        
        # Test singleton pattern
        manager2 = CredentialAutomationManager.get_instance()
        if manager is manager2:
            print("✅ Singleton pattern works")
        else:
            print("❌ Singleton pattern failed")
            return False
        
        # Test flow registration
        mock_flow = MockCredentialFlow("test_platform", {"test": "config"})
        flow_id = manager.register_flow(mock_flow)
        
        if flow_id and flow_id in manager._flows:
            print("✅ Flow registration works")
        else:
            print("❌ Flow registration failed")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Manager functionality failed: {e}")
        return False

# Test event system
def test_event_system():
    """Test event system."""
    print("Testing event system...")
    
    try:
        from uploads.credential_automation import CredentialFlowEvent
        
        event = CredentialFlowEvent(
            event_type="test_event",
            platform="test_platform",
            flow_id="test_flow_id",
            data={"test": "data"}
        )
        
        event_dict = event.to_dict()
        
        required_keys = ["event_type", "platform", "flow_id", "timestamp", "data"]
        if all(key in event_dict for key in required_keys):
            print("✅ Event system works")
            return True
        else:
            print("❌ Event system failed - missing keys")
            return False
            
    except Exception as e:
        print(f"❌ Event system failed: {e}")
        return False

# Mock flow for testing (minimal implementation)
class MockCredentialFlow(CredentialFlow):
    def __init__(self, platform, config):
        super().__init__(platform, config)
        self.prepare_called = False
    
    def prepare(self) -> bool:
        self.prepare_called = True
        return True
    
    def run(self, page, context) -> dict:
        return {"mock_token": "test_token"}
    
    def persist(self, credentials: dict) -> dict:
        return {"test": "config_update"}

def main():
    """Run all integration tests."""
    print("Credential Automation System Integration Test")
    print("=" * 50)
    
    tests = [
        ("Atomic Write", test_atomic_write),
        ("Flow Creation", test_flow_creation),
        ("Manager Functionality", test_manager_functionality),
        ("Event System", test_event_system)
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n--- {test_name} ---")
        result = test_func()
        results.append((test_name, result))
    
    print("\n" + "=" * 50)
    print("Test Results:")
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All integration tests passed!")
        return 0
    else:
        print("⚠️  Some integration tests failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())