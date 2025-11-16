"""
Fixtures for upload tests.
"""

import pytest
from pathlib import Path
from typing import Dict, Any


@pytest.fixture
def youtube_config() -> Dict[str, Any]:
    """Sample YouTube configuration."""
    return {
        "enabled": True,
        "client_id": "test_client_id",
        "client_secret": "test_client_secret",
        "refresh_token_path": "secrets/youtube_refresh_token.txt",
        "api_key_path": "secrets/youtube_api_key.txt",
        "output_profile": "youtube_1080p",
        "visibility": "private",
        "schedule_offset_minutes": 0,
        "retry_limit": 3,
        "playlist_id": "PLtest123",
        "tags": ["reddit", "stories"],
        "category": "Entertainment"
    }


@pytest.fixture
def tiktok_config() -> Dict[str, Any]:
    """Sample TikTok configuration."""
    return {
        "enabled": True,
        "session_id_path": "secrets/tiktok_session.txt",
        "username": "test_user",
        "password": "test_pass",
        "profile_dir": "profiles/tiktok",
        "output_profile": "tiktok_1080x1920",
        "visibility": "public",
        "schedule_offset_minutes": 0,
        "retry_limit": 3,
        "max_hashtags": 8,
        "default_hashtags": ["reddit", "redditstories", "fyp"],
        "auto_captions": True,
        "duet_enabled": False,
        "stitch_enabled": False
    }


@pytest.fixture
def instagram_config() -> Dict[str, Any]:
    """Sample Instagram configuration."""
    return {
        "enabled": True,
        "business_account_id": "17841400012345678",
        "username": "test_user",
        "password": "test_pass",
        "auth_token_path": "secrets/instagram_auth_token.txt",
        "auth_token_updated_at": "2024-01-01T00:00:00Z",
        "output_profile": "instagram_1080x1350",
        "visibility": "public",
        "schedule_offset_minutes": 0,
        "retry_limit": 3,
        "caption_hashtags": ["reddit", "stories", "redditstories"],
        "use_stories": False,
        "carousel_enabled": False,
        "enable_comments": True,
        "enable_likes": True
    }


@pytest.fixture
def facebook_config() -> Dict[str, Any]:
    """Sample Facebook configuration."""
    return {
        "enabled": True,
        "app_id": "test_app_id",
        "app_secret": "test_app_secret",
        "access_token_path": "secrets/facebook_access_token.txt",
        "page_id": "test_page_123",
        "output_profile": "facebook_1080x1920",
        "visibility": "EVERYONE",
        "schedule_offset_minutes": 0,
        "retry_limit": 3,
        "post_type": "video",
        "enable_comments": True,
        "enable_shares": True,
        "allow_unknown_users": True
    }


@pytest.fixture
def upload_configs(youtube_config, tiktok_config, instagram_config, facebook_config):
    """All platform configurations."""
    return {
        "youtube": youtube_config,
        "tiktok": tiktok_config,
        "instagram": instagram_config,
        "facebook": facebook_config
    }


@pytest.fixture
def test_video_file(tmp_path):
    """Create a test video file."""
    video_path = tmp_path / "test_video.mp4"
    # Create a dummy file with some content
    video_path.write_bytes(b"fake video content" * 1000)
    return str(video_path)


@pytest.fixture
def sample_job_data():
    """Sample job data for creating upload jobs."""
    return {
        "title": "Test Reddit Video",
        "description": "This is a test video from Reddit stories",
        "tags": ["reddit", "stories", "test"],
        "visibility": "private"
    }


@pytest.fixture
def mock_youtube_service(mocker):
    """Mock YouTube API service."""
    mock_service = mocker.MagicMock()
    mock_videos = mocker.MagicMock()
    mock_playlists = mocker.MagicMock()
    
    mock_service.videos.return_value = mock_videos
    mock_service.playlistItems.return_value = mock_playlists
    
    return mock_service


@pytest.fixture
def mock_requests(mocker):
    """Mock requests library."""
    return mocker.patch("requests.Session")


@pytest.fixture
def event_collector():
    """Collector for upload events."""
    events = []
    
    def collect_event(event):
        events.append(event)
    
    collect_event.events = events
    return collect_event
