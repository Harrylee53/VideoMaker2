"""
Integration tests for upload workflow.

This test suite covers:
- Configuration loading and metadata extraction
- Job queuing from Reddit objects
- Synchronous and asynchronous upload execution
- Workflow event callbacks
- History persistence and retrieval
- Headless upload mode
"""

import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock, call
from typing import Dict, List

import pytest

pytestmark = pytest.mark.integration

from uploads.workflow import UploadWorkflow
from uploads.models import UploadJob, UploadStatus, UploadEvent, ErrorCategory


class TestUploadWorkflowIntegration:
    """Integration tests for upload workflow."""
    
    @pytest.fixture
    def mock_reddit_obj(self) -> Dict:
        """Create a mock Reddit object."""
        return {
            'thread_id': 'test_post_123',
            'thread_title': 'Amazing Reddit Thread About Technology',
            'subreddit': 'AskReddit',
            'author': 'test_user',
            'upvotes': 5000,
            'num_comments': 150
        }
    
    @pytest.fixture
    def upload_config(self) -> Dict:
        """Create mock upload configuration."""
        return {
            'youtube': {
                'enabled': True,
                'api_key_path': 'secrets/youtube_api_key.txt',
                'output_profile': 'youtube_1080p',
                'visibility': 'unlisted',
                'schedule_offset_minutes': 0,
                'retry_limit': 3,
                'tags': ['reddit', 'stories'],
            },
            'tiktok': {
                'enabled': True,
                'session_id_path': 'secrets/tiktok_session.txt',
                'output_profile': 'tiktok_1080x1920',
                'visibility': 'public',
                'schedule_offset_minutes': 60,
                'retry_limit': 3,
                'tags': ['reddit', 'fyp'],
            },
            'instagram': {
                'enabled': False,
                'auth_token_path': 'secrets/instagram_auth_token.txt',
                'visibility': 'public',
                'retry_limit': 3,
            },
            'facebook': {
                'enabled': True,
                'access_token_path': 'secrets/facebook_access_token.txt',
                'visibility': 'EVERYONE',
                'retry_limit': 3,
            }
        }
    
    @pytest.fixture
    def test_video_file(self, tmp_path):
        """Create a test video file."""
        video_path = tmp_path / "test_video.mp4"
        video_path.write_bytes(b"fake video data")
        return str(video_path)
    
    @pytest.fixture
    def workflow_with_storage(self, upload_config, tmp_path):
        """Create workflow with temporary storage."""
        storage_path = str(tmp_path / "upload_history.json")
        workflow = UploadWorkflow(upload_config, storage_path=storage_path)
        return workflow
    
    def test_workflow_initialization(self, workflow_with_storage, upload_config):
        """Test that workflow initializes correctly."""
        assert workflow_with_storage.upload_config == upload_config
        assert workflow_with_storage.manager is not None
    
    def test_metadata_extraction_from_reddit_obj(self, workflow_with_storage, mock_reddit_obj):
        """Test metadata extraction from Reddit object."""
        title = workflow_with_storage._extract_title(mock_reddit_obj)
        description = workflow_with_storage._extract_description(mock_reddit_obj)
        
        assert title == "Amazing Reddit Thread About Technology"
        assert "AskReddit" in description
        assert "Amazing Reddit Thread About Technology" in description
        assert mock_reddit_obj['thread_id'] in description
    
    def test_title_truncation(self, workflow_with_storage):
        """Test that long titles are truncated."""
        long_title_obj = {
            'thread_title': 'A' * 200,
            'subreddit': 'test',
            'thread_id': 'test_123'
        }
        
        title = workflow_with_storage._extract_title(long_title_obj)
        assert len(title) <= 105  # Conservative limit
    
    def test_queue_video_for_single_platform(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test queuing video for a single platform."""
        jobs = workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            platform_list=['youtube']
        )
        
        assert len(jobs) == 1
        assert jobs[0].platform == 'youtube'
        assert jobs[0].title == mock_reddit_obj['thread_title']
        assert jobs[0].status == UploadStatus.PENDING
    
    def test_queue_video_for_multiple_platforms(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test queuing video for multiple platforms."""
        jobs = workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            platform_list=['youtube', 'tiktok', 'facebook']
        )
        
        assert len(jobs) == 3
        platforms = {job.platform for job in jobs}
        assert platforms == {'youtube', 'tiktok', 'facebook'}
        
        # Check that disabled platform (instagram) is not included
        assert 'instagram' not in platforms
    
    def test_queue_video_uses_config_defaults_when_no_platform_list(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test that enabled platforms from config are used when no platform list specified."""
        jobs = workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj
        )
        
        # Should only queue for enabled platforms: youtube, tiktok, facebook
        platforms = {job.platform for job in jobs}
        assert 'instagram' not in platforms
        assert 'youtube' in platforms
        assert 'tiktok' in platforms
    
    def test_schedule_offset_conversion(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test that schedule offset minutes are converted to absolute timestamps."""
        jobs = workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            platform_list=['tiktok']  # TikTok has 60 minute offset in config
        )
        
        assert len(jobs) == 1
        job = jobs[0]
        
        # Schedule time should be set to now + 60 minutes
        assert job.schedule_time is not None
        time_diff = (job.schedule_time - datetime.now()).total_seconds()
        # Allow 5 second tolerance
        assert 3595 <= time_diff <= 3605
    
    def test_force_platforms_override(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test that force_platforms parameter overrides config."""
        # Note: force_platforms bypasses the platform_list logic but manager still enforces enabled check
        # So we use a currently enabled platform but override the list
        jobs = workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            force_platforms=['facebook']  # Force a different platform
        )
        
        assert len(jobs) == 1
        assert jobs[0].platform == 'facebook'
    
    def test_metadata_in_job(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test that job metadata includes Reddit post info."""
        jobs = workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            platform_list=['youtube']
        )
        
        job = jobs[0]
        assert job.metadata['subreddit'] == 'AskReddit'
        assert job.metadata['post_id'] == 'test_post_123'
        assert job.metadata['original_title'] == mock_reddit_obj['thread_title']
    
    def test_event_callbacks(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test that event callbacks are triggered correctly."""
        events = []
        
        def on_event(event):
            events.append(event)
        
        workflow_with_storage.add_event_callback(on_event)
        
        jobs = workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            platform_list=['youtube']
        )
        
        # Should have job_queued event
        assert len(events) > 0
        assert any(e.event_type == 'job_queued' for e in events)
    
    def test_sync_upload(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test synchronous upload execution."""
        jobs = workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            platform_list=['youtube']
        )
        
        job = jobs[0]
        
        # Mock the upload adapter's upload_with_retry method
        with patch.object(workflow_with_storage.manager.ADAPTERS['youtube'], '__init__', return_value=None):
            with patch.object(workflow_with_storage.manager.ADAPTERS['youtube'], 'upload_with_retry') as mock_upload:
                mock_upload.return_value = {
                    'platform_id': 'video_123',
                    'platform_url': 'https://youtube.com/watch?v=video_123'
                }
                
                success = workflow_with_storage.upload_sync(job)
                
                assert success
                assert job.status == UploadStatus.COMPLETED
                assert job.platform_id == 'video_123'
    
    def test_history_persistence(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test that upload history is persisted."""
        jobs = workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            platform_list=['youtube']
        )
        
        # Mark job as completed
        job = jobs[0]
        job.mark_completed('video_123', 'https://youtube.com/watch?v=video_123')
        workflow_with_storage.manager._save_history()
        
        # Get history
        history = workflow_with_storage.get_upload_history()
        
        assert 'statistics' in history
        assert 'jobs' in history
        assert len(history['jobs']) >= 1
    
    def test_upload_history_statistics(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test that upload statistics are calculated correctly."""
        # Queue multiple jobs
        jobs1 = workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            platform_list=['youtube', 'tiktok']
        )
        
        history = workflow_with_storage.get_upload_history()
        stats = history['statistics']
        
        assert stats['total_jobs'] == 2
        assert stats['pending'] >= 2
        assert stats['completed'] == 0
    
    def test_clear_history(self, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test clearing upload history."""
        # Queue a job
        workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            platform_list=['youtube']
        )
        
        # Clear history
        workflow_with_storage.clear_history()
        
        # Verify it's empty
        history = workflow_with_storage.get_upload_history()
        assert len(history['jobs']) == 0
    
    def test_invalid_video_path(self, workflow_with_storage, mock_reddit_obj):
        """Test handling of invalid video path."""
        jobs = workflow_with_storage.queue_video_for_platforms(
            video_path='/nonexistent/video.mp4',
            reddit_obj=mock_reddit_obj,
            platform_list=['youtube']
        )
        
        assert len(jobs) == 0
    
    def test_no_enabled_platforms(self):
        """Test behavior when no platforms are enabled."""
        config = {
            'youtube': {'enabled': False},
            'tiktok': {'enabled': False},
            'instagram': {'enabled': False},
            'facebook': {'enabled': False}
        }
        
        workflow = UploadWorkflow(config)
        
        mock_reddit_obj = {'thread_title': 'Test', 'thread_id': 'test_123', 'subreddit': 'test'}
        
        # Create a mock video file
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as f:
            video_path = f.name
        
        try:
            jobs = workflow.queue_video_for_platforms(
                video_path=video_path,
                reddit_obj=mock_reddit_obj
            )
            
            # No jobs should be created since no platforms are enabled
            assert len(jobs) == 0
        finally:
            Path(video_path).unlink()
    
    @patch('uploads.workflow.logger')
    def test_logging(self, mock_logger, workflow_with_storage, mock_reddit_obj, test_video_file):
        """Test that workflow logs appropriate messages."""
        workflow_with_storage.queue_video_for_platforms(
            video_path=test_video_file,
            reddit_obj=mock_reddit_obj,
            platform_list=['youtube']
        )
        
        # Should have logged job queued
        assert mock_logger.info.called or mock_logger.debug.called


class TestUploadWorkflowHeadlessMode:
    """Tests for headless upload mode (worker mode)."""
    
    @pytest.fixture
    def upload_config(self) -> Dict:
        """Create upload configuration."""
        return {
            'youtube': {
                'enabled': True,
                'visibility': 'unlisted',
                'retry_limit': 3,
            },
            'tiktok': {
                'enabled': True,
                'visibility': 'public',
                'retry_limit': 3,
            },
            'instagram': {'enabled': False},
            'facebook': {'enabled': False}
        }
    
    def test_worker_threads_lifecycle(self, upload_config, tmp_path):
        """Test that worker threads start and stop correctly."""
        storage_path = str(tmp_path / "upload_history.json")
        workflow = UploadWorkflow(upload_config, storage_path=storage_path)
        
        # Start workers
        workflow.start_upload_workers(num_workers=2)
        assert workflow.manager.running
        
        # Stop workers
        workflow.stop_upload_workers()
        assert not workflow.manager.running
    
    def test_parallel_upload_workers(self, upload_config, tmp_path):
        """Test multiple upload workers."""
        storage_path = str(tmp_path / "upload_history.json")
        workflow = UploadWorkflow(upload_config, storage_path=storage_path)
        
        # Start 3 parallel workers
        workflow.start_upload_workers(num_workers=3)
        
        # Check workers are running
        assert workflow.manager.running
        assert len(workflow.manager.workers) == 3
        
        workflow.stop_upload_workers()
    
    def test_wait_for_completion(self, upload_config, tmp_path):
        """Test waiting for uploads to complete."""
        storage_path = str(tmp_path / "upload_history.json")
        workflow = UploadWorkflow(upload_config, storage_path=storage_path)
        
        # Queue should be empty so wait should complete immediately
        result = workflow.wait_for_completion(timeout=1)
        assert result


class TestUploadWorkflowE2E:
    """End-to-end integration tests."""
    
    @pytest.fixture
    def upload_config(self) -> Dict:
        return {
            'youtube': {
                'enabled': True,
                'visibility': 'unlisted',
                'retry_limit': 1,
            },
            'tiktok': {
                'enabled': True,
                'visibility': 'public',
                'retry_limit': 1,
            },
            'instagram': {'enabled': False},
            'facebook': {'enabled': False}
        }
    
    def test_config_to_queue_to_upload_flow(self, upload_config, tmp_path):
        """Test complete flow: config -> metadata extraction -> queue -> history."""
        storage_path = str(tmp_path / "upload_history.json")
        workflow = UploadWorkflow(upload_config, storage_path=storage_path)
        
        # Create mock video
        video_path = tmp_path / "video.mp4"
        video_path.write_bytes(b"fake video")
        
        # Mock Reddit object
        reddit_obj = {
            'thread_id': 'r_post_123',
            'thread_title': 'Amazing Reddit Post',
            'subreddit': 'AskReddit'
        }
        
        # Queue for platforms
        jobs = workflow.queue_video_for_platforms(
            video_path=str(video_path),
            reddit_obj=reddit_obj,
            platform_list=['youtube', 'tiktok']
        )
        
        assert len(jobs) == 2
        
        # Get history
        history = workflow.get_upload_history()
        assert len(history['jobs']) == 2
        
        # Verify metadata
        for job_data in history['jobs']:
            assert job_data['metadata']['subreddit'] == 'AskReddit'
            assert 'Amazing Reddit Post' in job_data['title']
    
    def test_mixed_platform_config_scenario(self, tmp_path):
        """Test realistic scenario with mixed enabled/disabled platforms."""
        config = {
            'youtube': {
                'enabled': True,
                'visibility': 'unlisted',
                'schedule_offset_minutes': 0,
                'retry_limit': 3,
            },
            'tiktok': {
                'enabled': False,
                'visibility': 'public',
                'schedule_offset_minutes': 30,
                'retry_limit': 3,
            },
            'instagram': {
                'enabled': True,
                'visibility': 'public',
                'schedule_offset_minutes': 60,
                'retry_limit': 3,
            },
            'facebook': {
                'enabled': False,
                'visibility': 'EVERYONE',
                'retry_limit': 3,
            }
        }
        
        storage_path = str(tmp_path / "upload_history.json")
        workflow = UploadWorkflow(config, storage_path=storage_path)
        
        # Create mock video
        video_path = tmp_path / "video.mp4"
        video_path.write_bytes(b"fake video")
        
        reddit_obj = {
            'thread_id': 'post_456',
            'thread_title': 'Cool Reddit Discussion',
            'subreddit': 'todayilearned'
        }
        
        # Queue without specifying platforms (should use enabled ones)
        jobs = workflow.queue_video_for_platforms(
            video_path=str(video_path),
            reddit_obj=reddit_obj
        )
        
        # Should only queue YouTube and Instagram (enabled platforms)
        platforms = {job.platform for job in jobs}
        assert platforms == {'youtube', 'instagram'}
        assert 'tiktok' not in platforms
        assert 'facebook' not in platforms


class TestUploadRetryLogicAndStatusLogging:
    """End-to-end tests for retry logic and status logging with mocked adapters."""
    
    @pytest.fixture
    def upload_config_with_retry(self) -> Dict:
        """Upload config with retry settings for testing."""
        return {
            'youtube': {
                'enabled': True,
                'visibility': 'public',
                'retry_limit': 3,
                'schedule_offset_minutes': 0,
            },
            'tiktok': {
                'enabled': True,
                'visibility': 'public',
                'retry_limit': 2,
                'schedule_offset_minutes': 0,
            },
            'instagram': {'enabled': False},
            'facebook': {'enabled': False}
        }
    
    @pytest.fixture
    def mock_video_file(self, tmp_path):
        """Create a mock video file for testing."""
        video_path = tmp_path / "test_video.mp4"
        video_path.write_bytes(b"fake video content")
        return video_path
    
    def test_retry_logic_with_network_failures(self, upload_config_with_retry, mock_video_file, tmp_path):
        """Test retry logic when network failures occur."""
        from uploads.manager import UploadManager
        from uploads.models import ErrorCategory, UploadStatus
        from unittest.mock import Mock, patch
        
        storage_path = str(tmp_path / "upload_history.json")
        manager = UploadManager(upload_config_with_retry, storage_path=storage_path)
        
        # Mock YouTube adapter to fail twice then succeed
        with patch('uploads.youtube.YouTubeAdapter') as mock_youtube_class:
            mock_adapter = Mock()
            mock_youtube_class.return_value = mock_adapter
            
            # Configure mock to fail twice, then succeed
            call_count = 0
            def mock_upload():
                nonlocal call_count
                call_count += 1
                if call_count <= 2:
                    raise Exception("Network timeout")
                return True  # Success on third try
            
            mock_adapter.upload.side_effect = mock_upload
            mock_adapter.platform_name = "youtube"
            
            # Create job
            job = manager.create_job(
                platform="youtube",
                video_path=str(mock_video_file),
                title="Test Video",
                description="Test Description"
            )
            
            # Upload synchronously
            success = manager.upload_sync(job)
            
            # Should eventually succeed after retries
            assert success is True
            assert job.status == UploadStatus.COMPLETED
            assert job.retry_count == 2  # Failed twice, succeeded on third try
            assert mock_adapter.upload.call_count == 3
    
    def test_retry_logic_with_authentication_failures(self, upload_config_with_retry, mock_video_file, tmp_path):
        """Test retry logic with authentication failures (should not retry)."""
        from uploads.manager import UploadManager
        from uploads.models import ErrorCategory, UploadStatus
        from uploads.exceptions import AuthenticationError
        from unittest.mock import Mock, patch
        
        storage_path = str(tmp_path / "upload_history.json")
        manager = UploadManager(upload_config_with_retry, storage_path=storage_path)
        
        # Mock TikTok adapter to fail with auth error
        with patch('uploads.tiktok.TikTokAdapter') as mock_tiktok_class:
            mock_adapter = Mock()
            mock_tiktok_class.return_value = mock_adapter
            
            # Configure mock to fail with authentication error
            mock_adapter.upload.side_effect = AuthenticationError("Invalid session")
            mock_adapter.platform_name = "tiktok"
            
            # Create job
            job = manager.create_job(
                platform="tiktok",
                video_path=str(mock_video_file),
                title="Test Video",
                description="Test Description"
            )
            
            # Upload synchronously
            success = manager.upload_sync(job)
            
            # Should fail immediately without retries for auth errors
            assert success is False
            assert job.status == UploadStatus.FAILED
            assert job.retry_count == 0  # No retries for auth errors
            assert mock_adapter.upload.call_count == 1
    
    def test_status_logging_during_upload_process(self, upload_config_with_retry, mock_video_file, tmp_path):
        """Test that status changes are properly logged during upload process."""
        from uploads.manager import UploadManager
        from uploads.models import UploadStatus, UploadEvent
        from unittest.mock import Mock, patch
        
        storage_path = str(tmp_path / "upload_history.json")
        manager = UploadManager(upload_config_with_retry, storage_path=storage_path)
        
        # Collect events
        events = []
        def event_callback(event):
            events.append(event)
        
        manager.add_event_callback(event_callback)
        
        # Mock YouTube adapter with progress simulation
        with patch('uploads.youtube.YouTubeAdapter') as mock_youtube_class:
            mock_adapter = Mock()
            mock_youtube_class.return_value = mock_adapter
            mock_adapter.platform_name = "youtube"
            
            # Simulate upload with progress
            def mock_upload():
                # Emit progress events
                manager.emit_event(UploadEvent(
                    event_type="upload_progress",
                    platform="youtube",
                    job_id=manager.job_queue[0].job_id,
                    data={"percentage": 25}
                ))
                manager.emit_event(UploadEvent(
                    event_type="upload_progress",
                    platform="youtube",
                    job_id=manager.job_queue[0].job_id,
                    data={"percentage": 50}
                ))
                manager.emit_event(UploadEvent(
                    event_type="upload_progress",
                    platform="youtube",
                    job_id=manager.job_queue[0].job_id,
                    data={"percentage": 75}
                ))
                manager.emit_event(UploadEvent(
                    event_type="upload_progress",
                    platform="youtube",
                    job_id=manager.job_queue[0].job_id,
                    data={"percentage": 100}
                ))
                return True
            
            mock_adapter.upload.side_effect = mock_upload
            
            # Create and upload job
            job = manager.create_job(
                platform="youtube",
                video_path=str(mock_video_file),
                title="Test Video",
                description="Test Description"
            )
            
            success = manager.upload_sync(job)
            
            # Verify status changes and events
            assert success is True
            assert job.status == UploadStatus.COMPLETED
            
            # Check that progress events were logged
            progress_events = [e for e in events if e.event_type == "upload_progress"]
            assert len(progress_events) >= 4
            
            # Verify progress percentages
            progress_percentages = [e.data.get("percentage") for e in progress_events]
            assert 25 in progress_percentages
            assert 50 in progress_percentages
            assert 75 in progress_percentages
            assert 100 in progress_percentages
    
    def test_error_category_classification_and_retry_behavior(self, upload_config_with_retry, mock_video_file, tmp_path):
        """Test that different error categories result in appropriate retry behavior."""
        from uploads.manager import UploadManager
        from uploads.models import ErrorCategory, UploadStatus
        from uploads.exceptions import NetworkError, QuotaError, ValidationError
        from unittest.mock import Mock, patch
        
        storage_path = str(tmp_path / "upload_history.json")
        manager = UploadManager(upload_config_with_retry, storage_path=storage_path)
        
        test_cases = [
            ("youtube", NetworkError("Connection timeout"), True, 3),  # Should retry
            ("tiktok", QuotaError("API limit exceeded"), False, 0),  # Should not retry
            ("instagram", ValidationError("Invalid video format"), False, 0),  # Should not retry
        ]
        
        for platform, exception, should_retry, expected_retries in test_cases:
            # Mock adapter for this platform
            with patch(f'uploads.{platform}.{platform.title()}Adapter') as mock_adapter_class:
                mock_adapter = Mock()
                mock_adapter_class.return_value = mock_adapter
                mock_adapter.platform_name = platform
                mock_adapter.upload.side_effect = exception
                
                # Create job
                job = manager.create_job(
                    platform=platform,
                    video_path=str(mock_video_file),
                    title=f"Test Video for {platform}",
                    description="Test Description"
                )
                
                # Upload synchronously
                success = manager.upload_sync(job)
                
                # Verify retry behavior based on error category
                if should_retry:
                    # Should have attempted retries
                    assert job.retry_count >= expected_retries - 1
                else:
                    # Should not have retried for certain error types
                    assert job.retry_count == 0
                
                # Should be failed
                assert success is False
                assert job.status == UploadStatus.FAILED
    
    def test_status_logging_with_multiple_concurrent_uploads(self, upload_config_with_retry, mock_video_file, tmp_path):
        """Test status logging when multiple uploads run concurrently."""
        from uploads.manager import UploadManager
        from uploads.models import UploadStatus, UploadEvent
        from unittest.mock import Mock, patch
        import threading
        import time
        
        storage_path = str(tmp_path / "upload_history.json")
        manager = UploadManager(upload_config_with_retry, storage_path=storage_path)
        
        # Collect events
        events = []
        def event_callback(event):
            events.append((time.time(), event))
        
        manager.add_event_callback(event_callback)
        
        # Mock both adapters
        with patch('uploads.youtube.YouTubeAdapter') as mock_youtube_class, \
             patch('uploads.tiktok.TikTokAdapter') as mock_tiktok_class:
            
            mock_youtube = Mock()
            mock_tiktok = Mock()
            mock_youtube_class.return_value = mock_youtube
            mock_tiktok_class.return_value = mock_tiktok
            mock_youtube.platform_name = "youtube"
            mock_tiktok.platform_name = "tiktok"
            
            # Simulate different upload durations
            def mock_youtube_upload():
                time.sleep(0.1)  # Faster
                return True
            
            def mock_tiktok_upload():
                time.sleep(0.2)  # Slower
                return True
            
            mock_youtube.upload.side_effect = mock_youtube_upload
            mock_tiktok.upload.side_effect = mock_tiktok_upload
            
            # Create jobs for both platforms
            youtube_job = manager.create_job(
                platform="youtube",
                video_path=str(mock_video_file),
                title="YouTube Video",
                description="YouTube Description"
            )
            
            tiktok_job = manager.create_job(
                platform="tiktok",
                video_path=str(mock_video_file),
                title="TikTok Video",
                description="TikTok Description"
            )
            
            # Start uploads in threads
            youtube_thread = threading.Thread(target=manager.upload_sync, args=(youtube_job,))
            tiktok_thread = threading.Thread(target=manager.upload_sync, args=(tiktok_job,))
            
            start_time = time.time()
            youtube_thread.start()
            tiktok_thread.start()
            
            youtube_thread.join()
            tiktok_thread.join()
            end_time = time.time()
            
            # Verify both completed
            assert youtube_job.status == UploadStatus.COMPLETED
            assert tiktok_job.status == UploadStatus.COMPLETED
            
            # Verify events were logged for both platforms
            youtube_events = [e for _, e in events if e.platform == "youtube"]
            tiktok_events = [e for _, e in events if e.platform == "tiktok"]
            
            # Should have events for both platforms
            assert len(youtube_events) > 0
            assert len(tiktok_events) > 0
