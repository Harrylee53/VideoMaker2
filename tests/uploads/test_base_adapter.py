"""
Tests for BaseUploadAdapter and retry logic.
"""

import pytest
from unittest.mock import MagicMock, patch
import time

from uploads.base import BaseUploadAdapter
from uploads.models import UploadJob, UploadStatus
from uploads.exceptions import (
    UploadException, AuthenticationError, NetworkError, QuotaExceededError
)


class DummyAdapter(BaseUploadAdapter):
    """Dummy adapter for testing base functionality."""
    
    @property
    def platform_name(self) -> str:
        return "dummy"
    
    def authenticate(self) -> bool:
        return True
    
    def refresh_token(self) -> bool:
        return True
    
    def prepare_payload(self, job):
        return {"title": job.title}
    
    def upload(self, job):
        return {"platform_id": "dummy_123", "platform_url": "https://dummy.com/123"}


class TestBaseUploadAdapter:
    """Tests for BaseUploadAdapter."""
    
    def test_initialization(self):
        """Test adapter initialization."""
        config = {"enabled": True}
        callback = MagicMock()
        
        adapter = DummyAdapter(config, event_callback=callback)
        
        assert adapter.config == config
        assert adapter.event_callback == callback
        assert not adapter._authenticated
    
    def test_read_token_file(self, tmp_path):
        """Test reading token from file."""
        token_file = tmp_path / "token.txt"
        token_file.write_text("test_token_123")
        
        adapter = DummyAdapter({})
        token = adapter._read_token_file(str(token_file))
        
        assert token == "test_token_123"
    
    def test_read_token_file_not_found(self):
        """Test reading non-existent token file."""
        adapter = DummyAdapter({})
        token = adapter._read_token_file("/nonexistent/token.txt")
        
        assert token is None
    
    def test_write_token_file(self, tmp_path):
        """Test writing token to file."""
        token_file = tmp_path / "secrets" / "token.txt"
        
        adapter = DummyAdapter({})
        result = adapter._write_token_file(str(token_file), "new_token")
        
        assert result is True
        assert token_file.exists()
        assert token_file.read_text() == "new_token"
    
    def test_validate_file_exists(self, test_video_file):
        """Test file validation with existing file."""
        adapter = DummyAdapter({})
        assert adapter.validate_file(test_video_file) is True
    
    def test_validate_file_not_exists(self):
        """Test file validation with non-existent file."""
        adapter = DummyAdapter({})
        assert adapter.validate_file("/nonexistent/file.mp4") is False
    
    def test_get_file_size(self, test_video_file):
        """Test getting file size."""
        adapter = DummyAdapter({})
        size = adapter.get_file_size(test_video_file)
        
        assert size > 0
    
    def test_emit_event(self):
        """Test event emission."""
        callback = MagicMock()
        adapter = DummyAdapter({}, event_callback=callback)
        
        job = UploadJob(
            job_id="test-123",
            platform="dummy",
            video_path="/path/to/video.mp4",
            title="Test Video",
            description="Test"
        )
        
        adapter._emit_event("test_event", job, {"key": "value"})
        
        assert callback.called
        event = callback.call_args[0][0]
        assert event.event_type == "test_event"
        assert event.job_id == "test-123"
        assert event.data["key"] == "value"
    
    def test_upload_with_retry_success_first_try(self, test_video_file, event_collector):
        """Test upload succeeds on first attempt."""
        adapter = DummyAdapter({}, event_callback=event_collector)
        adapter._authenticated = True
        
        job = UploadJob(
            job_id="test-123",
            platform="dummy",
            video_path=test_video_file,
            title="Test Video",
            description="Test"
        )
        
        result = adapter.upload_with_retry(job)
        
        assert result["platform_id"] == "dummy_123"
        assert job.retry_count == 0
    
    def test_upload_with_retry_success_after_retries(self, test_video_file, event_collector):
        """Test upload succeeds after retries."""
        adapter = DummyAdapter({}, event_callback=event_collector)
        adapter._authenticated = True
        
        # Mock upload to fail twice then succeed
        call_count = 0
        
        def mock_upload(job):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise NetworkError("Network error", retryable=True)
            return {"platform_id": "dummy_123", "platform_url": "https://dummy.com/123"}
        
        adapter.upload = mock_upload
        
        job = UploadJob(
            job_id="test-123",
            platform="dummy",
            video_path=test_video_file,
            title="Test Video",
            description="Test",
            max_retries=3
        )
        
        result = adapter.upload_with_retry(job)
        
        assert result["platform_id"] == "dummy_123"
        assert job.retry_count == 2
        
        # Check retry events were emitted
        retry_events = [e for e in event_collector.events if e.event_type == "retry"]
        assert len(retry_events) == 2
    
    def test_upload_with_retry_max_retries_exceeded(self, test_video_file):
        """Test upload fails after max retries."""
        adapter = DummyAdapter({})
        adapter._authenticated = True
        
        # Mock upload to always fail
        def mock_upload(job):
            raise NetworkError("Network error", retryable=True)
        
        adapter.upload = mock_upload
        
        job = UploadJob(
            job_id="test-123",
            platform="dummy",
            video_path=test_video_file,
            title="Test Video",
            description="Test",
            max_retries=2
        )
        
        with pytest.raises(NetworkError):
            adapter.upload_with_retry(job)
        
        assert job.retry_count == 2
    
    def test_upload_with_retry_quota_exceeded_no_retry(self, test_video_file):
        """Test quota exceeded error is not retried."""
        adapter = DummyAdapter({})
        adapter._authenticated = True
        
        # Mock upload to raise quota error
        def mock_upload(job):
            raise QuotaExceededError("Quota exceeded")
        
        adapter.upload = mock_upload
        
        job = UploadJob(
            job_id="test-123",
            platform="dummy",
            video_path=test_video_file,
            title="Test Video",
            description="Test",
            max_retries=3
        )
        
        with pytest.raises(QuotaExceededError):
            adapter.upload_with_retry(job)
        
        # Should not have retried
        assert job.retry_count == 0
    
    def test_upload_with_retry_authentication(self, test_video_file, event_collector):
        """Test authentication before upload."""
        adapter = DummyAdapter({}, event_callback=event_collector)
        adapter._authenticated = False
        
        # Mock authenticate
        authenticate_called = False
        
        def mock_authenticate():
            nonlocal authenticate_called
            authenticate_called = True
            adapter._authenticated = True
            return True
        
        adapter.authenticate = mock_authenticate
        
        job = UploadJob(
            job_id="test-123",
            platform="dummy",
            video_path=test_video_file,
            title="Test Video",
            description="Test"
        )
        
        result = adapter.upload_with_retry(job)
        
        assert authenticate_called
        assert result["platform_id"] == "dummy_123"
        
        # Check auth events
        auth_events = [e for e in event_collector.events 
                      if e.event_type in ["auth_start", "auth_success"]]
        assert len(auth_events) > 0
    
    def test_upload_with_retry_token_expired(self, test_video_file):
        """Test token refresh when expired."""
        adapter = DummyAdapter({})
        adapter._authenticated = True
        adapter._token_expires_at = None  # Expired
        
        # Mock authenticate
        authenticate_called = False
        
        def mock_authenticate():
            nonlocal authenticate_called
            authenticate_called = True
            return True
        
        adapter.authenticate = mock_authenticate
        
        job = UploadJob(
            job_id="test-123",
            platform="dummy",
            video_path=test_video_file,
            title="Test Video",
            description="Test"
        )
        
        result = adapter.upload_with_retry(job)
        
        assert authenticate_called
        assert result["platform_id"] == "dummy_123"
    
    def test_upload_with_retry_exponential_backoff(self, test_video_file):
        """Test exponential backoff between retries."""
        adapter = DummyAdapter({})
        adapter._authenticated = True
        
        retry_delays = []
        call_count = 0
        
        def mock_upload(job):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise NetworkError("Network error", retryable=True)
            return {"platform_id": "dummy_123", "platform_url": "https://dummy.com/123"}
        
        adapter.upload = mock_upload
        
        # Mock time.sleep to capture delays
        original_sleep = time.sleep
        
        def mock_sleep(delay):
            retry_delays.append(delay)
            # Don't actually sleep in tests
            pass
        
        with patch('time.sleep', mock_sleep):
            job = UploadJob(
                job_id="test-123",
                platform="dummy",
                video_path=test_video_file,
                title="Test Video",
                description="Test",
                max_retries=3
            )
            
            result = adapter.upload_with_retry(job)
        
        assert result["platform_id"] == "dummy_123"
        # Check exponential backoff (1s, 2s)
        assert len(retry_delays) == 2
        assert retry_delays[0] == 1
        assert retry_delays[1] == 2
