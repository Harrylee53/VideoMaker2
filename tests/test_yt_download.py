#!/usr/bin/env python3
"""
Test script to verify YouTube download fix.

This script attempts to download the YouTube URL that was previously failing:
https://www.youtube.com/watch?v=vL7xADaAWlo

The test verifies that the HTTP 403 Forbidden error has been resolved.
"""

import sys
import os
import tempfile
import logging
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.absolute()
sys.path.insert(0, str(project_root))

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import the download function
from utils.background_downloader import download_background_asset, DownloadFailedError


def test_youtube_download():
    """Test downloading the YouTube URL that was previously failing."""
    
    # The URL that was failing with HTTP 403
    test_url = "https://www.youtube.com/watch?v=vL7xADaAWlo"
    
    print("\n" + "=" * 70)
    print("YouTube Download Fix Test")
    print("=" * 70)
    print(f"\nTest URL: {test_url}")
    print("\nStarting download test...")
    print("-" * 70)
    
    # Create a temporary directory for the download
    temp_dir = tempfile.mkdtemp(prefix="yt_test_")
    print(f"Using temp directory: {temp_dir}")
    
    try:
        # Attempt the download
        print("\n[1/3] Initiating YouTube download...")
        print("[2/3] Processing video (this may take a while)...")
        
        # This is the actual download call
        final_path, content_type = download_background_asset(
            url=test_url,
            library_path=temp_dir,
            force_overwrite=True,
            progress_callback=lambda downloaded, total: print(f"  Progress: {downloaded}/{total} bytes")
        )
        
        # If we get here, the download succeeded!
        print("[3/3] Download completed!")
        
        # Verify the file exists
        if final_path.exists():
            file_size = final_path.stat().st_size
            print("\n" + "=" * 70)
            print("SUCCESS: YouTube download completed without HTTP 403 error!")
            print("=" * 70)
            print(f"\nDownloaded file:")
            print(f"  Path: {final_path}")
            print(f"  Size: {file_size:,} bytes ({file_size / (1024*1024):.2f} MB)")
            print(f"  Content type: {content_type}")
            print("\n[SUCCESS] The YouTube download fix is working correctly!")
            return True
        else:
            print("\n[ERROR] Download reported success but file doesn't exist!")
            return False
            
    except DownloadFailedError as e:
        error_msg = str(e)
        print("\n" + "=" * 70)
        print("FAILED: YouTube download still failing!")
        print("=" * 70)
        print(f"\nError: {error_msg}")
        
        # Check if it's a 403 error
        if "403" in error_msg or "forbidden" in error_msg.lower():
            print("\n[ERROR] HTTP 403 Forbidden error still occurring!")
            print("The fix may need additional adjustments.")
        else:
            print("\n[ERROR] Different error occurred.")
        
        return False
        
    except Exception as e:
        print("\n" + "=" * 70)
        print("ERROR: Unexpected exception occurred!")
        print("=" * 70)
        print(f"\nError type: {type(e).__name__}")
        print(f"Error message: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
        
    finally:
        # Cleanup
        print("\nCleaning up temp directory...")
        import shutil
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
            print("Cleanup complete.")
        except Exception as e:
            print(f"Warning: Could not cleanup temp dir: {e}")


if __name__ == "__main__":
    print("\nYouTube Download Fix Test")
    print("Testing URL: https://www.youtube.com/watch?v=vL7xADaAWlo")
    print("-" * 70)
    
    success = test_youtube_download()
    
    print("\n" + "=" * 70)
    if success:
        print("TEST RESULT: PASS")
        print("The YouTube download fix is working correctly.")
        sys.exit(0)
    else:
        print("TEST RESULT: FAIL")
        print("The YouTube download fix needs further work.")
        sys.exit(1)
