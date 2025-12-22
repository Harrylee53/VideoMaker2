"""
Tests for UploadManager.
"""

import pytest
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

from uploads.manager import UploadManager
from uploads.models import UploadJob, UploadStatus, UploadEvent, ErrorCategory
from uploads.exceptions import UploadException


class TestUploadManager:
    """Tests for UploadManager."""
    
    def test_manager_initialization(self, upload_configs, tmp_path):
        """Test manager initialization."""
        storage_path = tmp_path / "upload_history.json"
        manager = UploadManager(upload_configs, storage_path=str(storage_path))
        
        assert manager.config == upload_configs
        assert manager.storage_path == storage_path
        assert len(manager.jobs) == 0
    
    def test_create_job_success(self, upload_configs, test_video_file):
        """Test creating a job."""
        manager = UploadManager(upload_configs)
        
        job = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Test Video",
            description="Test description",
            tags=["test"],
            visibility="private"
        )
        
        assert job.platform == "youtube"
        assert job.video_path == test_video_file
        assert job.title == "Test Video"
        assert job.status == UploadStatus.PENDING
        assert job.job_id in manager.jobs
    
    def test_create_job_unsupported_platform(self, upload_configs, test_video_file):
        """Test creating job for unsupported platform."""
        manager = UploadManager(upload_configs)
        
        with pytest.raises(ValueError) as exc_info:
            manager.create_job(
                platform="unsupported",
                video_path=test_video_file,
                title="Test Video",
                description="Test description"
            )
        
        assert "Unsupported platform" in str(exc_info.value)
    
    def test_create_job_disabled_platform(self, upload_configs, test_video_file):
        """Test creating job for disabled platform."""
        # Disable YouTube
        config = upload_configs.copy()
        config["youtube"]["enabled"] = False
        
        manager = UploadManager(config)
        
        with pytest.raises(ValueError) as exc_info:
            manager.create_job(
                platform="youtube",
                video_path=test_video_file,
                title="Test Video",
                description="Test description"
            )
        
        assert "not enabled" in str(exc_info.value)
    
    def test_queue_job(self, upload_configs, test_video_file, event_collector):
        """Test queueing a job."""
        manager = UploadManager(upload_configs)
        manager.add_event_callback(event_collector)
        
        job = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Test Video",
            description="Test description"
        )
        
        manager.queue_job(job)
        
        assert manager.job_queue.qsize() == 1
        assert len(event_collector.events) > 0
        assert event_collector.events[0].event_type == "job_queued"
    
    def test_cancel_job(self, upload_configs, test_video_file, event_collector):
        """Test cancelling a queued job."""
        manager = UploadManager(upload_configs)
        manager.add_event_callback(event_collector)
        job = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Cancel Me",
            description="Description"
        )
        manager.queue_job(job)
        assert manager.cancel_job(job.job_id) is True
        assert job.status == UploadStatus.CANCELLED
        assert any(evt.event_type == "job_cancelled" for evt in event_collector.events)
        manager.start_workers(num_workers=1)
        time.sleep(0.2)
        manager.stop_workers()
    
    def test_clear_history(self, upload_configs, test_video_file, tmp_path):
        """Test clearing history removes jobs and queue items."""
        storage_path = tmp_path / "upload_history.json"
        manager = UploadManager(upload_configs, storage_path=str(storage_path))
        job = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="History",
            description="Desc"
        )
        manager.queue_job(job)
        manager.clear_history()
        assert not manager.jobs
        assert manager.job_queue.empty()
        assert not manager.cancelled_jobs
        assert not storage_path.exists()
    
    def test_get_job(self, upload_configs, test_video_file):
        """Test getting a job by ID."""
        manager = UploadManager(upload_configs)
        
        job = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Test Video",
            description="Test description"
        )
        
        retrieved = manager.get_job(job.job_id)
        
        assert retrieved is not None
        assert retrieved.job_id == job.job_id
        
        # Test non-existent job
        assert manager.get_job("nonexistent") is None
    
    def test_get_all_jobs(self, upload_configs, test_video_file):
        """Test getting all jobs."""
        manager = UploadManager(upload_configs)
        
        job1 = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Video 1",
            description="Description 1"
        )
        
        job2 = manager.create_job(
            platform="tiktok",
            video_path=test_video_file,
            title="Video 2",
            description="Description 2"
        )
        
        all_jobs = manager.get_all_jobs()
        
        assert len(all_jobs) == 2
        assert job1 in all_jobs
        assert job2 in all_jobs
    
    def test_get_jobs_by_status(self, upload_configs, test_video_file):
        """Test filtering jobs by status."""
        manager = UploadManager(upload_configs)
        
        job1 = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Video 1",
            description="Description 1"
        )
        
        job2 = manager.create_job(
            platform="tiktok",
            video_path=test_video_file,
            title="Video 2",
            description="Description 2"
        )
        
        # Mark one as completed
        job2.mark_completed("tiktok_123", "https://tiktok.com/video/123")
        
        pending = manager.get_jobs_by_status(UploadStatus.PENDING)
        completed = manager.get_jobs_by_status(UploadStatus.COMPLETED)
        
        assert len(pending) == 1
        assert job1 in pending
        assert len(completed) == 1
        assert job2 in completed
    
    def test_get_jobs_by_platform(self, upload_configs, test_video_file):
        """Test filtering jobs by platform."""
        manager = UploadManager(upload_configs)
        
        job1 = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Video 1",
            description="Description 1"
        )
        
        job2 = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Video 2",
            description="Description 2"
        )
        
        job3 = manager.create_job(
            platform="tiktok",
            video_path=test_video_file,
            title="Video 3",
            description="Description 3"
        )
        
        youtube_jobs = manager.get_jobs_by_platform("youtube")
        tiktok_jobs = manager.get_jobs_by_platform("tiktok")
        
        assert len(youtube_jobs) == 2
        assert len(tiktok_jobs) == 1
        assert job3 in tiktok_jobs
    
    def test_add_event_callback(self, upload_configs):
        """Test adding event callback."""
        manager = UploadManager(upload_configs)
        
        callback1 = MagicMock()
        callback2 = MagicMock()
        
        manager.add_event_callback(callback1)
        manager.add_event_callback(callback2)
        
        assert len(manager.event_callbacks) == 2
        
        # Emit event and check both callbacks were called
        event = UploadEvent("test", "job-123", "youtube")
        manager._emit_event(event)
        
        callback1.assert_called_once_with(event)
        callback2.assert_called_once_with(event)
    
    @patch("uploads.youtube.YouTubeAdapter")
    def test_upload_sync_success(self, mock_adapter_class, upload_configs, 
                                 test_video_file, event_collector):
        """Test synchronous upload success."""
        manager = UploadManager(upload_configs)
        manager.add_event_callback(event_collector)
        
        # Mock adapter
        mock_adapter = MagicMock()
        mock_adapter.upload_with_retry.return_value = {
            "platform_id": "video_123",
            "platform_url": "https://youtube.com/watch?v=123"
        }
        mock_adapter_class.return_value = mock_adapter
        
        job = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Test Video",
            description="Test description"
        )
        
        result = manager.upload_sync(job)
        
        assert result is True
        assert job.status == UploadStatus.COMPLETED
        assert job.platform_id == "video_123"
        assert job.platform_url == "https://youtube.com/watch?v=123"
    
    @patch("uploads.youtube.YouTubeAdapter")
    def test_upload_sync_failure(self, mock_adapter_class, upload_configs, 
                                test_video_file, event_collector):
        """Test synchronous upload failure."""
        manager = UploadManager(upload_configs)
        manager.add_event_callback(event_collector)
        
        # Mock adapter to raise exception
        mock_adapter = MagicMock()
        mock_adapter.upload_with_retry.side_effect = UploadException(
            "Upload failed",
            ErrorCategory.NETWORK
        )
        mock_adapter_class.return_value = mock_adapter
        
        job = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Test Video",
            description="Test description"
        )
        
        result = manager.upload_sync(job)
        
        assert result is False
        assert job.status == UploadStatus.FAILED
        assert job.error_category == ErrorCategory.NETWORK
    
    def test_get_statistics(self, upload_configs, test_video_file):
        """Test getting upload statistics."""
        manager = UploadManager(upload_configs)
        
        # Create jobs with various statuses
        job1 = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Video 1",
            description="Description 1"
        )
        
        job2 = manager.create_job(
            platform="tiktok",
            video_path=test_video_file,
            title="Video 2",
            description="Description 2"
        )
        job2.mark_completed("tiktok_123", "https://tiktok.com/video/123")
        
        job3 = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Video 3",
            description="Description 3"
        )
        job3.mark_failed("Upload failed", ErrorCategory.NETWORK)
        
        stats = manager.get_statistics()
        
        assert stats["total_jobs"] == 3
        assert stats["completed"] == 1
        assert stats["failed"] == 1
        assert stats["pending"] == 1
        assert "by_platform" in stats
        assert stats["by_platform"]["youtube"]["total"] == 2
        assert stats["by_platform"]["tiktok"]["total"] == 1
    
    def test_save_and_load_history(self, upload_configs, test_video_file, tmp_path):
        """Test saving and loading upload history."""
        storage_path = tmp_path / "upload_history.json"
        
        # Create manager and jobs
        manager1 = UploadManager(upload_configs, storage_path=str(storage_path))
        
        job = manager1.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Test Video",
            description="Test description"
        )
        job.mark_completed("video_123", "https://youtube.com/watch?v=123")
        
        # Save history
        manager1._save_history()
        
        assert storage_path.exists()
        
        # Create new manager and load history
        manager2 = UploadManager(upload_configs, storage_path=str(storage_path))
        
        assert len(manager2.jobs) == 1
        loaded_job = manager2.get_job(job.job_id)
        assert loaded_job is not None
        assert loaded_job.platform_id == "video_123"
        assert loaded_job.status == UploadStatus.COMPLETED
    
    @patch("uploads.youtube.YouTubeAdapter")
    def test_worker_processes_queue(self, mock_adapter_class, upload_configs, 
                                    test_video_file, event_collector):
        """Test worker thread processes queue."""
        manager = UploadManager(upload_configs)
        manager.add_event_callback(event_collector)
        
        # Mock adapter
        mock_adapter = MagicMock()
        mock_adapter.upload_with_retry.return_value = {
            "platform_id": "video_123",
            "platform_url": "https://youtube.com/watch?v=123"
        }
        mock_adapter_class.return_value = mock_adapter
        
        job = manager.create_job(
            platform="youtube",
            video_path=test_video_file,
            title="Test Video",
            description="Test description"
        )
        
        manager.queue_job(job)
        
        # Start worker
        manager.start_workers(num_workers=1)
        
        # Wait for job to complete
        timeout = 5
        start_time = time.time()
        while job.status != UploadStatus.COMPLETED and time.time() - start_time < timeout:
            time.sleep(0.1)
        
        # Stop workers
        manager.stop_workers()
        
        assert job.status == UploadStatus.COMPLETED
        assert job.platform_id == "video_123"
    
    def test_stop_and_restart_workers(self, upload_configs, test_video_file):
        """Test that workers can be stopped and restarted without issues."""
        manager = UploadManager(upload_configs)
        
        # Start workers first time
        manager.start_workers(num_workers=1)
        assert manager.running is True
        assert len(manager.workers) == 1
        
        # Stop workers
        manager.stop_workers()
        assert manager.running is False
        
        # Start workers again - should work without issues
        manager.start_workers(num_workers=1)
        assert manager.running is True
        assert len(manager.workers) == 1
        
        # Clean up
        manager.stop_workers()
    
    def test_stop_clears_queue(self, upload_configs, test_video_file):
        """Test that stopping workers clears the job queue."""
        manager = UploadManager(upload_configs)
        
        # Create and queue multiple jobs
        jobs = []
        for i in range(3):
            job = manager.create_job(
                platform="youtube",
                video_path=test_video_file,
                title=f"Test Video {i}",
                description=f"Description {i}"
            )
            manager.queue_job(job)
            jobs.append(job)
        
        # Verify jobs are queued
        assert manager.job_queue.qsize() == 3
        
        # Start workers
        manager.start_workers(num_workers=1)
        
        # Stop workers immediately - should clear queue
        manager.stop_workers()
        
        # Queue should be empty after stop
        assert manager.job_queue.empty()
        
        # Jobs should be marked as cancelled (if they weren't completed)
        for job in jobs:
            if job.status in [UploadStatus.PENDING, UploadStatus.PROCESSING]:
                assert job.status == UploadStatus.CANCELLED
    
    def test_multiple_stop_start_cycles(self, upload_configs, test_video_file):
        """Test multiple stop/start cycles work correctly."""
        manager = UploadManager(upload_configs)
        
        # Multiple cycles
        for cycle in range(3):
            # Start workers
            manager.start_workers(num_workers=1)
            assert manager.running is True
            assert len(manager.workers) == 1
            
            # Stop workers
            manager.stop_workers()
            assert manager.running is False
            assert len(manager.workers) == 1  # Workers list preserved but running=False
