"""
Tests for upload models.
"""

import pytest
from datetime import datetime

from uploads.models import (
    UploadStatus, ErrorCategory, UploadProgress, UploadJob, UploadEvent
)


class TestUploadProgress:
    """Tests for UploadProgress model."""
    
    def test_default_values(self):
        """Test default progress values."""
        progress = UploadProgress()
        assert progress.bytes_uploaded == 0
        assert progress.bytes_total == 0
        assert progress.percentage == 0.0
        assert progress.status_message == ""
        assert not progress.is_complete
    
    def test_is_complete(self):
        """Test is_complete property."""
        progress = UploadProgress(bytes_uploaded=100, bytes_total=100)
        assert progress.is_complete
        
        progress = UploadProgress(bytes_uploaded=50, bytes_total=100)
        assert not progress.is_complete
        
        progress = UploadProgress(bytes_uploaded=0, bytes_total=0)
        assert not progress.is_complete


class TestUploadJob:
    """Tests for UploadJob model."""
    
    def test_job_creation(self):
        """Test creating a new job."""
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test Description",
            tags=["test", "video"],
            visibility="public"
        )
        
        assert job.job_id == "test-123"
        assert job.platform == "youtube"
        assert job.video_path == "/path/to/video.mp4"
        assert job.title == "Test Video"
        assert job.description == "Test Description"
        assert job.tags == ["test", "video"]
        assert job.visibility == "public"
        assert job.status == UploadStatus.PENDING
        assert job.retry_count == 0
        assert job.max_retries == 3
    
    def test_update_progress(self):
        """Test updating job progress."""
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test Description"
        )
        
        job.update_progress(500, 1000, "Uploading...")
        
        assert job.progress.bytes_uploaded == 500
        assert job.progress.bytes_total == 1000
        assert job.progress.percentage == 50.0
        assert job.progress.status_message == "Uploading..."
    
    def test_mark_completed(self):
        """Test marking job as completed."""
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test Description"
        )
        
        job.mark_completed("video_123", "https://youtube.com/watch?v=123")
        
        assert job.status == UploadStatus.COMPLETED
        assert job.platform_id == "video_123"
        assert job.platform_url == "https://youtube.com/watch?v=123"
        assert job.completed_at is not None
    
    def test_mark_failed(self):
        """Test marking job as failed."""
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test Description"
        )
        
        job.mark_failed("Upload failed", ErrorCategory.NETWORK)
        
        assert job.status == UploadStatus.FAILED
        assert job.error_message == "Upload failed"
        assert job.error_category == ErrorCategory.NETWORK
    
    def test_increment_retry(self):
        """Test incrementing retry count."""
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test Description",
            max_retries=3
        )
        
        assert job.can_retry
        
        job.increment_retry()
        assert job.retry_count == 1
        assert job.status == UploadStatus.RETRYING
        assert job.can_retry
        
        job.increment_retry()
        job.increment_retry()
        assert job.retry_count == 3
        assert not job.can_retry
    
    def test_to_dict(self):
        """Test converting job to dictionary."""
        job = UploadJob(
            job_id="test-123",
            platform="youtube",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test Description",
            tags=["test"],
            visibility="public"
        )
        
        job_dict = job.to_dict()
        
        assert job_dict["job_id"] == "test-123"
        assert job_dict["platform"] == "youtube"
        assert job_dict["title"] == "Test Video"
        assert job_dict["status"] == "pending"
        assert "progress" in job_dict
        assert "created_at" in job_dict


class TestUploadEvent:
    """Tests for UploadEvent model."""
    
    def test_event_creation(self):
        """Test creating an event."""
        event = UploadEvent(
            event_type="upload_start",
            job_id="test-123",
            platform="youtube",
            data={"file_size": 1000}
        )
        
        assert event.event_type == "upload_start"
        assert event.job_id == "test-123"
        assert event.platform == "youtube"
        assert event.data["file_size"] == 1000
        assert isinstance(event.timestamp, datetime)
    
    def test_to_dict(self):
        """Test converting event to dictionary."""
        event = UploadEvent(
            event_type="upload_complete",
            job_id="test-123",
            platform="youtube",
            data={"video_id": "abc123"}
        )
        
        event_dict = event.to_dict()
        
        assert event_dict["event_type"] == "upload_complete"
        assert event_dict["job_id"] == "test-123"
        assert event_dict["platform"] == "youtube"
        assert event_dict["data"]["video_id"] == "abc123"
        assert "timestamp" in event_dict
