#!/usr/bin/env python3
"""
Simple integration test for platform rendering functionality.
"""

import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def test_basic_functionality():
    """Test basic platform rendering functionality."""
    print("Testing platform rendering functionality...")
    
    # Test profile system
    try:
        from video_creation.platform_profiles import get_profile, get_all_profiles, get_master_profile
        
        # Test getting profiles
        all_profiles = get_all_profiles()
        assert len(all_profiles) > 0, "Should have profiles defined"
        
        # Test specific profile
        youtube_profile = get_profile("youtube_1080p")
        assert youtube_profile is not None, "Should find YouTube profile"
        assert youtube_profile.platform == "youtube", "Should be YouTube platform"
        
        # Test master profile
        master = get_master_profile()
        assert master.platform == "master", "Should have master platform"
        assert master.width == 1920, "Master should be 1920x1920"
        
        print("✓ Profile system works correctly")
        
    except Exception as e:
        print(f"✗ Profile system failed: {e}")
        return False
    
    # Test platform renderer import
    try:
        from video_creation.platform_renderer import PlatformRenderer, render_platform_videos
        print("✓ Platform renderer imports correctly")
    except Exception as e:
        print(f"✗ Platform renderer import failed: {e}")
        return False
    
    # Test final video function import
    try:
        from video_creation.final_video import make_final_video_with_platforms
        print("✓ Final video function imports correctly")
    except Exception as e:
        print(f"✗ Final video function import failed: {e}")
        return False
    
    # Test duration validation
    try:
        from video_creation.platform_profiles import get_profile
        
        profile = get_profile("tiktok_1080x1920")
        
        # Test valid duration
        is_valid, message = profile.validate_duration(60)
        assert is_valid is True, f"60s should be valid for TikTok: {message}"
        
        # Test invalid duration
        is_valid, message = profile.validate_duration(300)  # 5 minutes
        assert is_valid is False, "300s should be invalid for TikTok"
        
        print("✓ Duration validation works correctly")
        
    except Exception as e:
        print(f"✗ Duration validation failed: {e}")
        return False
    
    # Test FFmpeg filter generation
    try:
        profile = get_profile("tiktok_1080x1920")
        filters = profile.get_ffmpeg_filters(1920, 1080)  # Landscape to vertical
        
        assert len(filters) >= 1, "Should generate at least one filter"
        assert any("scale=" in f for f in filters), "Should include scale filter"
        
        print("✓ FFmpeg filter generation works correctly")
        
    except Exception as e:
        print(f"✗ FFmpeg filter generation failed: {e}")
        return False
    
    print("\n🎉 All basic functionality tests passed!")
    return True


def test_imports():
    """Test that all required modules can be imported."""
    print("Testing imports...")
    
    try:
        # Test platform profiles
        from video_creation.platform_profiles import (
            VideoProfile, AspectRatio, get_profile, get_platform_profiles,
            get_all_profiles, validate_profile_for_platform, get_master_profile
        )
        print("✓ Platform profiles module imports")
        
        # Test platform renderer
        from video_creation.platform_renderer import PlatformRenderer, render_platform_videos
        print("✓ Platform renderer module imports")
        
        # Test integration with final_video
        from video_creation.final_video import make_final_video_with_platforms
        print("✓ Final video integration imports")
        
        return True
        
    except ImportError as e:
        print(f"✗ Import failed: {e}")
        return False
    except Exception as e:
        print(f"✗ Unexpected error during import: {e}")
        return False


def main():
    """Run all tests."""
    print("Platform Rendering Integration Test")
    print("=" * 40)
    
    # Test imports first
    if not test_imports():
        print("\n❌ Import tests failed - cannot continue")
        return False
    
    # Test basic functionality
    if not test_basic_functionality():
        print("\n❌ Basic functionality tests failed")
        return False
    
    print("\n✅ All integration tests passed!")
    print("\nPlatform rendering system is ready for use.")
    return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)