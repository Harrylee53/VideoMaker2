#!/usr/bin/env python3
"""
Test script to verify the new platform cards implementation.
This tests that the layout works without progress bars and displays
status, connected, and last updated information correctly.
"""

import sys
import os
import tempfile
import shutil
from pathlib import Path

# Add the project directory to Python path
project_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(project_dir))

# Create a minimal test to verify the GUI can be instantiated without errors
def test_import_and_basic_structure():
    """Test that we can import the GUI and basic structure works."""
    try:
        # Import required modules first
        from GUInew_optimized import OptimizedRedditVideoMakerGUI
        
        print("✓ Successfully imported OptimizedRedditVideoMakerGUI")
        
        # Create a minimal config for testing
        test_config = {
            'upload': {
                'youtube': {
                    'enabled': False,
                    'refresh_token_path': 'secrets/youtube_refresh_token.txt'
                },
                'tiktok': {
                    'enabled': True,
                    'session_id_path': 'secrets/tiktok_session_id.txt'
                },
                'instagram': {
                    'enabled': False,
                    'auth_token_path': 'secrets/instagram_auth_token.txt'
                },
                'facebook': {
                    'enabled': True,
                    'access_token_path': 'secrets/facebook_access_token.txt'
                }
            }
        }
        
        # Create temporary config directory and files
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir) / 'config'
            config_dir.mkdir()
            
            # Create upload config file
            import toml
            upload_config_path = config_dir / 'UploadConfig.toml'
            with open(upload_config_path, 'w') as f:
                toml.dump(test_config, f)
            
            # Create secrets directory
            secrets_dir = Path(temp_dir) / 'secrets'
            secrets_dir.mkdir()
            
            # Create some dummy credential files
            (secrets_dir / 'tiktok_session_id.txt').write_text('dummy_session_id')
            (secrets_dir / 'facebook_access_token.txt').write_text('dummy_access_token')
            
            # Change to temp directory for test
            old_cwd = os.getcwd()
            os.chdir(temp_dir)
            
            try:
                # Test that we can instantiate the GUI (without actually showing it)
                import tkinter as tk
                
                # Mock the root window creation to avoid display issues
                original_Tk = tk.Tk
                def mock_Tk():
                    root = original_Tk()
                    root.withdraw()  # Hide the window
                    return root
                
                tk.Tk = mock_Tk
                
                try:
                    gui = OptimizedRedditVideoMakerGUI()
                    print("✓ Successfully created GUI instance")
                    
                    # Test the new helper methods exist and work
                    assert hasattr(gui, '_get_platform_connection_status'), "Missing _get_platform_connection_status method"
                    assert hasattr(gui, '_get_platform_last_updated'), "Missing _get_platform_last_updated method"
                    assert hasattr(gui, '_format_timestamp'), "Missing _format_timestamp method"
                    print("✓ All required helper methods exist")
                    
                    # Test the new variables are initialized
                    assert hasattr(gui, 'upload_connected_vars'), "Missing upload_connected_vars attribute"
                    assert hasattr(gui, 'upload_last_updated_vars'), "Missing upload_last_updated_vars attribute"
                    assert 'upload_progress_vars' not in gui.__dict__, "upload_progress_vars should be removed"
                    assert 'upload_progress_bars' not in gui.__dict__, "upload_progress_bars should be removed"
                    print("✓ New variables initialized, old progress bar variables removed")
                    
                    # Test platform status methods work
                    upload_settings = gui._get_upload_settings_for_ui()
                    for platform in ['youtube', 'tiktok', 'instagram', 'facebook']:
                        config = upload_settings.get(platform, {})
                        
                        # Test connection status
                        connected = gui._get_platform_connection_status(platform, config)
                        assert connected in ['Connected', 'Disconnected'], f"Invalid connection status: {connected}"
                        
                        # Test last updated status
                        last_updated = gui._get_platform_last_updated(platform, config)
                        assert isinstance(last_updated, str) and len(last_updated) > 0, f"Invalid last updated: {last_updated}"
                    
                    print("✓ Platform status methods work correctly")
                    
                    # Test the format_timestamp method
                    import datetime
                    now = datetime.datetime.now()
                    formatted = gui._format_timestamp(now)
                    assert isinstance(formatted, str), "format_timestamp should return string"
                    print("✓ Timestamp formatting works")
                    
                finally:
                    tk.Tk = original_Tk
                    
            finally:
                os.chdir(old_cwd)
        
        print("✓ All tests passed! Platform cards implementation is working correctly.")
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    print("Testing platform cards implementation...")
    print("=" * 50)
    
    success = test_import_and_basic_structure()
    
    print("=" * 50)
    if success:
        print("🎉 All tests passed! The platform cards have been successfully rebuilt.")
        sys.exit(0)
    else:
        print("❌ Some tests failed. Please check the implementation.")
        sys.exit(1)