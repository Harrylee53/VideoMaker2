#!/usr/bin/env python3
"""
Test script to verify the upload restart fix.

This script tests the scenario where:
1. Upload jobs are cancelled via UI Stop button
2. Pressing Start again restarts the same jobs
3. Jobs are properly reset and re-queued
"""

import sys
import os
import time
import threading
import tempfile
import shutil
from pathlib import Path

# Add the project root to Python path
sys.path.insert(0, str(Path(__file__).parent))

from uploads.manager import UploadManager
from uploads.models import UploadJob, UploadStatus
from uploads.exceptions import UploadException


class MockUploadAdapter:
    """Mock adapter for testing upload functionality."""
    
    def __init__(self, config, event_callback=None):
        self.config = config
        self.event_callback = event_callback
        self.should_stop = False
    
    def upload_with_retry(self, job):
        """Mock upload that can be cancelled."""
        # Simulate upload progress
        for i in range(10):
            if self.should_stop or job.status == UploadStatus.CANCELLED:
                raise UploadException("Upload cancelled", category="cancelled")
            time.sleep(0.1)  # Simulate work
        
        return {
            "platform_id": f"test_{job.job_id}",
            "platform_url": f"https://test.example.com/{job.job_id}"
        }


def test_upload_restart():
    """Test the upload restart functionality."""
    print("=== Testing Upload Restart Fix ===")
    
    # Create temporary directory for test
    with tempfile.TemporaryDirectory() as temp_dir:
        storage_path = Path(temp_dir) / "upload_history.json"
        
        # Create test config
        config = {
            "youtube": {"enabled": True, "visibility": "private", "retry_limit": 3},
            "tiktok": {"enabled": True, "visibility": "private", "retry_limit": 3}
        }
        
        # Create mock video files
        video_dir = Path(temp_dir) / "videos"
        video_dir.mkdir()
        video1 = video_dir / "test1.mp4"
        video2 = video_dir / "test2.mp4"
        video1.write_text("mock video content")
        video2.write_text("mock video content")
        
        # Initialize upload manager
        manager = UploadManager(config, str(storage_path))
        
        # Override adapter for testing
        manager.ADAPTERS["youtube"] = MockUploadAdapter
        manager.ADAPTERS["tiktok"] = MockUploadAdapter
        
        # Create test jobs
        print("Creating test jobs...")
        job1 = manager.create_job(
            platform="youtube",
            video_path=str(video1),
            title="Test Video 1",
            description="Test description 1",
            tags=["test", "video"]
        )
        
        job2 = manager.create_job(
            platform="tiktok", 
            video_path=str(video2),
            title="Test Video 2",
            description="Test description 2",
            tags=["test", "video"]
        )
        
        # Queue jobs
        manager.queue_job(job1)
        manager.queue_job(job2)
        
        print(f"Initial state:")
        print(f"  Jobs dict size: {len(manager.jobs)}")
        print(f"  Queue size: {manager.job_queue.qsize()}")
        print(f"  Cancelled jobs set size: {len(manager.cancelled_jobs)}")
        
        # Start workers
        print("\nStarting workers...")
        manager.start_workers(num_workers=2)
        
        # Let workers start
        time.sleep(0.5)
        
        # Stop workers (simulating UI Stop button)
        print("\nStopping workers (simulating UI Stop)...")
        manager.stop_workers()
        
        # Wait for workers to stop
        time.sleep(1)
        
        print(f"After stop:")
        print(f"  Jobs dict size: {len(manager.jobs)}")
        print(f"  Queue size: {manager.job_queue.qsize()}")
        print(f"  Cancelled jobs set size: {len(manager.cancelled_jobs)}")
        
        # Check job statuses
        for job_id, job in manager.jobs.items():
            print(f"  Job {job_id} status: {job.status.value}")
        
        # Start workers again (simulating UI Start button)
        print("\nStarting workers again (simulating UI Start)...")
        manager.start_workers(num_workers=2)
        
        # Wait a bit to see if jobs get processed
        time.sleep(2)
        
        print(f"After restart:")
        print(f"  Jobs dict size: {len(manager.jobs)}")
        print(f"  Queue size: {manager.job_queue.qsize()}")
        print(f"  Cancelled jobs set size: {len(manager.cancelled_jobs)}")
        
        # Check final job statuses
        completed_count = 0
        for job_id, job in manager.jobs.items():
            print(f"  Job {job_id} status: {job.status.value}")
            if job.status == UploadStatus.COMPLETED:
                completed_count += 1
        
        # Stop workers for cleanup
        manager.stop_workers()
        
        # Verify results
        print(f"\n=== Test Results ===")
        print(f"Jobs completed: {completed_count}/2")
        
        if completed_count == 2:
            print("✅ SUCCESS: Both jobs completed after restart")
            return True
        else:
            print("❌ FAILURE: Jobs did not complete after restart")
            return False


def test_reset_cancelled_jobs():
    """Test the reset_cancelled_jobs functionality."""
    print("\n=== Testing Reset Cancelled Jobs ===")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        storage_path = Path(temp_dir) / "upload_history.json"
        
        config = {
            "youtube": {"enabled": True, "visibility": "private", "retry_limit": 3}
        }
        
        # Create mock video file
        video_dir = Path(temp_dir) / "videos"
        video_dir.mkdir()
        video = video_dir / "test.mp4"
        video.write_text("mock video content")
        
        manager = UploadManager(config, str(storage_path))
        
        # Create and queue a job
        job = manager.create_job(
            platform="youtube",
            video_path=str(video),
            title="Test Video",
            description="Test description"
        )
        manager.queue_job(job)
        
        print(f"Initial state:")
        print(f"  Jobs dict size: {len(manager.jobs)}")
        print(f"  Queue size: {manager.job_queue.qsize()}")
        print(f"  Cancelled jobs set size: {len(manager.cancelled_jobs)}")
        
        # Cancel the job
        manager.cancel_job(job.job_id)
        
        print(f"After cancellation:")
        print(f"  Jobs dict size: {len(manager.jobs)}")
        print(f"  Queue size: {manager.job_queue.qsize()}")
        print(f"  Cancelled jobs set size: {len(manager.cancelled_jobs)}")
        print(f"  Job status: {job.status.value}")
        
        # Reset cancelled jobs
        reset_count = manager.reset_cancelled_jobs()
        
        print(f"After reset:")
        print(f"  Reset count: {reset_count}")
        print(f"  Jobs dict size: {len(manager.jobs)}")
        print(f"  Queue size: {manager.job_queue.qsize()}")
        print(f"  Cancelled jobs set size: {len(manager.cancelled_jobs)}")
        print(f"  Job status: {job.status.value}")
        
        if reset_count == 1 and job.status == UploadStatus.PENDING and manager.job_queue.qsize() == 1:
            print("✅ SUCCESS: Job was reset and re-queued")
            return True
        else:
            print("❌ FAILURE: Job was not properly reset")
            return False


if __name__ == "__main__":
    print("Testing Upload Restart Fix")
    print("=" * 50)
    
    # Test 1: Reset cancelled jobs functionality
    test1_passed = test_reset_cancelled_jobs()
    
    # Test 2: Full upload restart scenario
    test2_passed = test_upload_restart()
    
    print("\n" + "=" * 50)
    print("FINAL RESULTS:")
    print(f"Reset cancelled jobs test: {'✅ PASSED' if test1_passed else '❌ FAILED'}")
    print(f"Upload restart test: {'✅ PASSED' if test2_passed else '❌ FAILED'}")
    
    if test1_passed and test2_passed:
        print("\n🎉 ALL TESTS PASSED! The upload restart fix is working correctly.")
        sys.exit(0)
    else:
        print("\n💥 SOME TESTS FAILED! The fix needs more work.")
        sys.exit(1)
