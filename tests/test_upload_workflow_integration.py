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
