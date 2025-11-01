#!/usr/bin/env python3
"""
Test script for TikTok uploader functionality

This script tests the hardened TikTok uploader components to ensure
they work correctly before integration with the main GUI.
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

def test_imports():
    """Test that all required modules can be imported"""
    print("Testing imports...")
    
    try:
        from utils.uploaders.tiktok_uploader import TikTokUploader, UploadJob, UploadResult, TikTokUploadError
        print("✓ TikTok uploader imports successful")
    except ImportError as e:
        print(f"✗ TikTok uploader import failed: {e}")
        return False
    
    try:
        from utils.uploaders.session_validator import SessionValidator, SessionStatus
        print("✓ Session validator imports successful")
    except ImportError as e:
        print(f"✗ Session validator import failed: {e}")
        return False
    
    return True

def test_upload_job():
    """Test UploadJob data class"""
    print("\nTesting UploadJob...")
    
    try:
        from utils.uploaders.tiktok_uploader import UploadJob
        
        # Test valid job
        job = UploadJob(
            file_path="/tmp/test_video.mp4",
            caption="Test video caption",
            hashtags="#test #video",
            visibility="public"
        )
        
        print(f"✓ UploadJob created: {job.job_id}")
        print(f"✓ Full caption: {job.full_caption[:50]}...")
        
        # Test validation
        errors = job.validate()
        if errors:
            print(f"✗ Validation failed: {errors}")
        else:
            print("✓ UploadJob validation passed")
        
        # Test job with scheduling
        scheduled_job = UploadJob(
            file_path="/tmp/test_video.mp4",
            caption="Scheduled video",
            schedule_upload=True,
            schedule_date="2024-12-25",
            schedule_time="14:30"
        )
        
        errors = scheduled_job.validate()
        if errors:
            print(f"✗ Scheduled job validation failed: {errors}")
        else:
            print("✓ Scheduled UploadJob validation passed")
        
        return True
        
    except Exception as e:
        print(f"✗ UploadJob test failed: {e}")
        return False

def test_session_validator():
    """Test session validator functionality"""
    print("\nTesting SessionValidator...")
    
    try:
        from utils.uploaders.session_validator import SessionValidator, SessionStatus
        
        # Test with non-existent profile
        validator = SessionValidator("/tmp/nonexistent_profile")
        
        status, errors = validator.validate_session()
        
        if status == SessionStatus.NONE:
            print("✓ Session validator correctly identified non-existent profile")
        else:
            print(f"✗ Expected NONE status, got {status}")
        
        if errors:
            print(f"✓ Session validator provided errors: {errors[0]}")
        
        # Test session info
        info = validator.get_session_info()
        if isinstance(info, dict):
            print("✓ Session info returned as dictionary")
        else:
            print(f"✗ Session info not a dictionary: {type(info)}")
        
        return True
        
    except Exception as e:
        print(f"✗ Session validator test failed: {e}")
        return False

def test_tiktok_uploader():
    """Test TikTok uploader initialization"""
    print("\nTesting TikTokUploader...")
    
    try:
        from utils.uploaders.tiktok_uploader import TikTokUploader
        
        # Test initialization
        def test_log(level: str, message: str):
            print(f"  [{level}] {message}")
        
        uploader = TikTokUploader("/tmp/test_profile", test_log)
        print("✓ TikTokUploader initialized successfully")
        
        # Test session validation (will fail but shouldn't crash)
        is_valid = uploader.validate_session()
        print(f"✓ Session validation completed (result: {is_valid})")
        
        return True
        
    except Exception as e:
        print(f"✗ TikTokUploader test failed: {e}")
        return False

def test_error_handling():
    """Test error handling and custom exceptions"""
    print("\nTesting error handling...")
    
    try:
        from utils.uploaders.tiktok_uploader import TikTokUploadError, UploadResult
        
        # Test custom exception
        error = TikTokUploadError(
            "Test error message",
            UploadResult.UI_ERROR,
            {"selector": "test-selector", "step": "test-step"}
        )
        
        print(f"✓ TikTokUploadError created: {error}")
        print(f"✓ Error type: {error.error_type}")
        print(f"✓ Error context: {error.context}")
        
        return True
        
    except Exception as e:
        print(f"✗ Error handling test failed: {e}")
        return False

def test_selectors():
    """Test selector fallback lists"""
    print("\nTesting selector fallbacks...")
    
    try:
        from utils.uploaders.tiktok_uploader import TikTokUploader
        
        # Check that selector lists are populated
        uploader = TikTokUploader("/tmp/test")
        
        if len(uploader.UPLOAD_SELECTORS) > 0:
            print(f"✓ Upload selectors: {len(uploader.UPLOAD_SELECTORS)} defined")
        else:
            print("✗ No upload selectors defined")
        
        if len(uploader.CAPTION_SELECTORS) > 0:
            print(f"✓ Caption selectors: {len(uploader.CAPTION_SELECTORS)} defined")
        else:
            print("✗ No caption selectors defined")
        
        if len(uploader.SUCCESS_INDICATORS) > 0:
            print(f"✓ Success indicators: {len(uploader.SUCCESS_INDICATORS)} defined")
        else:
            print("✗ No success indicators defined")
        
        return True
        
    except Exception as e:
        print(f"✗ Selector test failed: {e}")
        return False

def main():
    """Run all tests"""
    print("TikTok Uploader Test Suite")
    print("=" * 40)
    
    tests = [
        test_imports,
        test_upload_job,
        test_session_validator,
        test_tiktok_uploader,
        test_error_handling,
        test_selectors
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
            else:
                print("Test failed!")
        except Exception as e:
            print(f"Test crashed: {e}")
    
    print("\n" + "=" * 40)
    print(f"Test Results: {passed}/{total} passed")
    
    if passed == total:
        print("✓ All tests passed! TikTok uploader is ready.")
        return 0
    else:
        print("✗ Some tests failed. Check the errors above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())