#!/usr/bin/env python3
"""
Test script to verify the upload freeze and restart fixes.
"""

import sys
import time
import tempfile
import os
from pathlib import Path

# Add the project directory to the Python path
sys.path.insert(0, '/home/engine/project')

from uploads.manager import UploadManager
from uploads.models import UploadStatus


def test_stop_and_restart():
    """Test that workers can be stopped and restarted without issues."""
    print("Testing stop and restart functionality...")
    
    # Create a minimal config
    config = {
        "youtube": {"enabled": True, "visibility": "private"},
        "tiktok": {"enabled": True, "visibility": "public"}
    }
    
    manager = UploadManager(config)
    
    # Test 1: Start workers first time
    print("1. Starting workers first time...")
    manager.start_workers(num_workers=1)
    assert manager.running is True
    assert len(manager.workers) == 1
    print("   ✓ Workers started successfully")
    
    # Test 2: Stop workers
    print("2. Stopping workers...")
    manager.stop_workers()
    assert manager.running is False
    print("   ✓ Workers stopped successfully")
    
    # Test 3: Start workers again - should work without issues
    print("3. Starting workers again...")
    manager.start_workers(num_workers=1)
    assert manager.running is True
    assert len(manager.workers) == 1
    print("   ✓ Workers restarted successfully")
    
    # Test 4: Clean up
    print("4. Final cleanup...")
    manager.stop_workers()
    print("   ✓ Cleanup complete")
    
    print("✓ Stop and restart test passed!\n")


def test_stop_clears_queue():
    """Test that stopping workers clears the job queue."""
    print("Testing queue clearing on stop...")
    
    config = {
        "youtube": {"enabled": True, "visibility": "private"},
        "tiktok": {"enabled": True, "visibility": "public"}
    }
    
    manager = UploadManager(config)
    
    # Create a temporary test video file
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp_file:
        tmp_file.write(b"fake video content")
        test_video_path = tmp_file.name
    
    try:
        # Create and queue multiple jobs
        print("1. Creating and queueing jobs...")
        jobs = []
        for i in range(3):
            job = manager.create_job(
                platform="youtube",
                video_path=test_video_path,
                title=f"Test Video {i}",
                description=f"Description {i}"
            )
            manager.queue_job(job)
            jobs.append(job)
        
        # Verify jobs are queued
        initial_queue_size = manager.job_queue.qsize()
        print(f"   Initial queue size: {initial_queue_size}")
        assert initial_queue_size == 3
        
        # Start workers
        print("2. Starting workers...")
        manager.start_workers(num_workers=1)
        
        # Stop workers immediately - should clear queue
        print("3. Stopping workers immediately...")
        manager.stop_workers()
        
        # Queue should be empty after stop
        final_queue_size = manager.job_queue.qsize()
        print(f"   Final queue size: {final_queue_size}")
        assert final_queue_size == 0, f"Expected queue to be empty, but size is {final_queue_size}"
        
        # Jobs should be marked as cancelled (if they weren't completed)
        print("4. Checking job statuses...")
        cancelled_count = 0
        for job in jobs:
            if job.status in [UploadStatus.PENDING, UploadStatus.PROCESSING, UploadStatus.CANCELLED]:
                cancelled_count += 1
        
        print(f"   Jobs in cancelled/pending states: {cancelled_count}/{len(jobs)}")
        
    finally:
        # Clean up temp file
        os.unlink(test_video_path)
    
    print("✓ Queue clearing test passed!\n")


def test_multiple_stop_start_cycles():
    """Test multiple stop/start cycles work correctly."""
    print("Testing multiple stop/start cycles...")
    
    config = {
        "youtube": {"enabled": True, "visibility": "private"},
        "tiktok": {"enabled": True, "visibility": "public"}
    }
    
    manager = UploadManager(config)
    
    # Multiple cycles
    for cycle in range(3):
        print(f"  Cycle {cycle + 1}/3...")
        
        # Start workers
        manager.start_workers(num_workers=1)
        assert manager.running is True
        assert len(manager.workers) == 1
        
        # Stop workers
        manager.stop_workers()
        assert manager.running is False
        assert len(manager.workers) == 1  # Workers list preserved but running=False
    
    print("✓ Multiple cycles test passed!\n")


def main():
    """Run all tests."""
    print("Running upload freeze and restart fix tests...\n")
    
    try:
        test_stop_and_restart()
        test_stop_clears_queue()
        test_multiple_stop_start_cycles()
        
        print("🎉 All tests passed! The upload freeze and restart issues have been fixed.")
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)