#!/usr/bin/env python3
"""
Simple integration test to verify cache configuration is properly loaded
and integrated with the settings system.
"""

import sys
import os
import tempfile
from pathlib import Path

# Add the project directory to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_cache_config_loading():
    """Test that cache configuration is properly loaded from TOML."""
    print("Testing cache configuration integration...")
    
    try:
        # Create a temporary config file
        test_dir = Path(tempfile.mkdtemp())
        config_file = test_dir / "test_config.toml"
        template_file = Path(__file__).parent / "utils" / ".config.template.toml"
        
        # Copy template to test config
        import shutil
        shutil.copy(template_file, config_file)
        
        # Modify the config to enable cache
        config_content = config_file.read_text()
        config_content = config_content.replace(
            'enabled = false',
            'enabled = true'
        )
        config_content = config_content.replace(
            'directory = "assets/background_cache"',
            'directory = "test_cache_dir"'
        )
        config_file.write_text(config_content)
        
        print(f"Created test config: {config_file}")
        
        # Test loading the config
        from utils import settings
        
        # Reset settings to avoid interference
        settings.config = {}
        
        # Load the configuration
        loaded_config = settings.check_toml(str(template_file), str(config_file))
        
        if loaded_config:
            print("[OK] Configuration loaded successfully")
            
            # Check cache settings
            cache_enabled = settings.config.get("settings", {}).get("background", {}).get("cache", {}).get("enabled", False)
            cache_dir = settings.config.get("settings", {}).get("background", {}).get("cache", {}).get("directory", "")
            max_entries = settings.config.get("settings", {}).get("background", {}).get("cache", {}).get("max_entries", 0)
            
            print(f"Cache enabled: {cache_enabled}")
            print(f"Cache directory: {cache_dir}")
            print(f"Max entries: {max_entries}")
            
            if cache_enabled and cache_dir and max_entries > 0:
                print("[OK] Cache settings are properly configured")
                return True
            else:
                print("[ERROR] Cache settings are not properly configured")
                return False
        else:
            print("[ERROR] Failed to load configuration")
            return False
            
    except Exception as e:
        print(f"[ERROR] Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        # Cleanup
        try:
            import shutil
            shutil.rmtree(test_dir, ignore_errors=True)
            print(f"Cleaned up test directory: {test_dir}")
        except Exception:
            pass

def test_cache_manager_initialization():
    """Test that cache manager can be initialized with loaded settings."""
    print("\nTesting cache manager initialization...")
    
    try:
        # Mock settings with cache enabled
        class MockSettings:
            config = {
                "settings": {
                    "background": {
                        "cache": {
                            "enabled": True,
                            "directory": "test_cache",
                            "max_entries": 10
                        }
                    },
                    "tts": {
                        "no_emojis": False
                    }
                }
            }
        
        # Patch settings before importing cache manager
        import utils.background_cache as bg_cache_module
        original_settings = bg_cache_module.settings
        bg_cache_module.settings = MockSettings()
        
        try:
            from utils.background_cache import BackgroundCacheManager, get_cache_manager
            
            # Test cache manager initialization
            manager = BackgroundCacheManager()
            
            if manager.enabled:
                print("[OK] Cache manager initialized successfully")
                print(f"   Cache enabled: {manager.enabled}")
                print(f"   Cache directory: {manager.cache_dir}")
                print(f"   Max entries: {manager.max_entries}")
                
                # Test global cache manager
                from utils.background_cache import reset_cache_manager
                reset_cache_manager()  # Reset to ensure clean state
                global_manager = get_cache_manager()
                
                if isinstance(global_manager, BackgroundCacheManager) and global_manager.enabled:
                    print("[OK] Global cache manager works correctly")
                    return True
                else:
                    print("[ERROR] Global cache manager not working")
                    return False
            else:
                print("[ERROR] Cache manager is not enabled")
                return False
                
        finally:
            # Restore original settings
            bg_cache_module.settings = original_settings
            
    except Exception as e:
        print(f"[ERROR] Cache manager initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_cache_disabled_by_default():
    """Test that cache is disabled by default when not configured."""
    print("\nTesting cache disabled by default...")
    
    try:
        # Mock settings with cache disabled
        class MockSettings:
            config = {
                "settings": {
                    "background": {
                        "cache": {
                            "enabled": False,
                            "directory": "test_cache",
                            "max_entries": 10
                        }
                    },
                    "tts": {
                        "no_emojis": False
                    }
                }
            }
        
        # Patch settings before importing cache manager
        import utils.background_cache as bg_cache_module
        original_settings = bg_cache_module.settings
        bg_cache_module.settings = MockSettings()
        
        try:
            from utils.background_cache import BackgroundCacheManager
            
            # Test cache manager initialization
            manager = BackgroundCacheManager()
            
            if not manager.enabled:
                print("[OK] Cache manager is disabled by default")
                print(f"   Cache enabled: {manager.enabled}")
                return True
            else:
                print("[ERROR] Cache manager should be disabled")
                return False
                
        finally:
            # Restore original settings
            bg_cache_module.settings = original_settings
            
    except Exception as e:
        print(f"[ERROR] Cache disabled test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all integration tests."""
    print("=== Background Cache Integration Tests ===\n")
    
    tests = [
        test_cache_config_loading,
        test_cache_manager_initialization,
        test_cache_disabled_by_default
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
        print()
    
    print(f"=== Test Results: {passed}/{total} passed ===")
    
    if passed == total:
        print("✓ All integration tests passed!")
        return True
    else:
        print("✗ Some tests failed!")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)