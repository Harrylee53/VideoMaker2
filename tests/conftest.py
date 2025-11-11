"""
Pytest configuration and shared fixtures for config tests.

This module provides fixtures for creating temporary configurations
and cleaning up test artifacts.
"""

import shutil
from pathlib import Path
from typing import Dict

import pytest
import toml


@pytest.fixture
def temp_dir(tmp_path):
    """
    Create a temporary directory for test files.
    
    Args:
        tmp_path: Pytest's built-in temporary directory fixture
        
    Returns:
        Path to temporary directory
    """
    return tmp_path


@pytest.fixture
def legacy_config_sample() -> Dict:
    """
    Sample legacy config.toml structure for testing.
    
    Returns:
        Dictionary representing a complete legacy config
    """
    return {
        "settings": {
            "allow_nsfw": False,
            "theme": "dark",
            "times_to_run": 1,
            "opacity": 0.9,
            "storymode": False,
            "storymodemethod": 1,
            "storymode_max_length": 1000,
            "resolution_w": 1080,
            "resolution_h": 1920,
            "zoom": 1.0,
            "channel_name": "Reddit Tales",
            "playwright": {
                "reuse_browser": False,
                "launch_timeout": 30000
            },
            "gpu": {
                "enable": False
            },
            "tts": {
                "voice_choice": "googletranslate",
                "random_voice": False,
                "elevenlabs_voice_name": "Adam",
                "elevenlabs_api_key": "",
                "aws_polly_voice": "Joey",
                "streamlabs_polly_voice": "Matthew",
                "tiktok_voice": "en_us_ghostface",
                "tiktok_sessionid": "",
                "python_voice": 1,
                "py_voice_num": 2,
                "piper_model": "en_US-ryan-high.onnx",
                "piper_executable": "piper",
                "parallel_synthesis": False,
                "max_workers": 4,
                "retry_attempts": 3,
                "no_emojis": False,
                "silence_duration": 0.5
            },
            "background": {
                "background_video": "minecraft",
                "background_audio": "lofi",
                "background_audio_volume": 0.15,
                "enable_extra_audio": False,
                "background_thumbnail": False,
                "background_thumbnail_font_family": "arial",
                "background_thumbnail_font_size": 96,
                "background_thumbnail_font_color": "255,255,255"
            }
        },
        "paths": {
            "uploaded_dir": "uploaded"
        },
        "reddit": {
            "creds": {
                "client_id": "test_client_id_1234",
                "client_secret": "test_client_secret_5678",
                "username": "test_user",
                "password": "test_password",
                "2fa": False
            },
            "thread": {
                "random": False,
                "subreddit": "AskReddit",
                "post_id": "",
                "max_comment_length": 500,
                "min_comment_length": 1,
                "post_lang": "",
                "min_comments": 20
            }
        },
        "ai": {
            "ai_similarity_enabled": False,
            "ai_similarity_keywords": ""
        },
        "compilations": {
            "enabled": False,
            "title": "Best of Reddit"
        },
        "uploads": {
            "youtube": {
                "enabled": False,
                "api_key_path": "secrets/youtube_api_key.txt",
                "client_id": "",
                "client_secret": "",
                "refresh_token_path": "secrets/youtube_refresh_token.txt",
                "output_profile": "youtube_1080p",
                "visibility": "private",
                "schedule_offset_minutes": 0,
                "retry_limit": 3,
                "playlist_id": "",
                "tags": ["reddit", "stories"],
                "category": "Entertainment"
            },
            "tiktok": {
                "enabled": False,
                "session_id_path": "secrets/tiktok_session.txt",
                "username": "",
                "password": "",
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
            },
            "instagram": {
                "enabled": False,
                "username": "",
                "password": "",
                "auth_token_path": "secrets/instagram_auth_token.txt",
                "output_profile": "instagram_1080x1350",
                "visibility": "public",
                "schedule_offset_minutes": 0,
                "retry_limit": 3,
                "caption_hashtags": ["reddit", "stories", "redditstories"],
                "use_stories": False,
                "carousel_enabled": False,
                "enable_comments": True,
                "enable_likes": True
            },
            "facebook": {
                "enabled": False,
                "app_id": "",
                "app_secret": "",
                "access_token_path": "secrets/facebook_access_token.txt",
                "page_id": "",
                "output_profile": "facebook_1080x1920",
                "visibility": "EVERYONE",
                "schedule_offset_minutes": 0,
                "retry_limit": 3,
                "post_type": "video",
                "enable_comments": True,
                "enable_shares": True,
                "allow_unknown_users": True
            }
        }
    }


@pytest.fixture
def modular_config_sample() -> Dict[str, Dict]:
    """
    Sample modular config structure with separate module dictionaries.
    
    Returns:
        Dictionary mapping module keys to their config data
    """
    return {
        "app": {
            "settings": {
                "allow_nsfw": False,
                "theme": "dark",
                "times_to_run": 1,
                "opacity": 0.9,
                "storymode": False,
                "storymodemethod": 1,
                "storymode_max_length": 1000,
                "resolution_w": 1080,
                "resolution_h": 1920,
                "zoom": 1.0,
                "channel_name": "Reddit Tales"
            },
            "paths": {
                "uploaded_dir": "uploaded"
            }
        },
        "video_generator": {
            "playwright": {
                "reuse_browser": False,
                "launch_timeout": 30000
            },
            "gpu": {
                "enable": False
            }
        },
        "tts": {
            "voice_choice": "googletranslate",
            "random_voice": False,
            "elevenlabs_voice_name": "Adam",
            "elevenlabs_api_key": "",
            "aws_polly_voice": "Joey",
            "streamlabs_polly_voice": "Matthew",
            "tiktok_voice": "en_us_ghostface",
            "tiktok_sessionid": "",
            "python_voice": 1,
            "py_voice_num": 2,
            "piper_model": "en_US-ryan-high.onnx",
            "piper_executable": "piper",
            "parallel_synthesis": False,
            "max_workers": 4,
            "retry_attempts": 3,
            "no_emojis": False,
            "silence_duration": 0.5
        },
        "background": {
            "background_video": "minecraft",
            "background_audio": "lofi",
            "background_audio_volume": 0.15,
            "enable_extra_audio": False,
            "background_thumbnail": False,
            "background_thumbnail_font_family": "arial",
            "background_thumbnail_font_size": 96,
            "background_thumbnail_font_color": "255,255,255"
        },
        "reddit": {
            "creds": {
                "client_id": "test_client_id_1234",
                "client_secret": "test_client_secret_5678",
                "username": "test_user",
                "password": "test_password",
                "2fa": False
            },
            "thread": {
                "random": False,
                "subreddit": "AskReddit",
                "post_id": "",
                "max_comment_length": 500,
                "min_comment_length": 1,
                "post_lang": "",
                "min_comments": 20
            },
            "ai": {
                "ai_similarity_enabled": False,
                "ai_similarity_keywords": ""
            }
        },
        "compilations": {
            "enabled": False,
            "title": "Best of Reddit"
        },
        "upload": {
            "youtube": {
                "enabled": False,
                "api_key_path": "secrets/youtube_api_key.txt",
                "client_id": "",
                "client_secret": "",
                "refresh_token_path": "secrets/youtube_refresh_token.txt",
                "output_profile": "youtube_1080p",
                "visibility": "private",
                "schedule_offset_minutes": 0,
                "retry_limit": 3,
                "playlist_id": "",
                "tags": ["reddit", "stories"],
                "category": "Entertainment"
            },
            "tiktok": {
                "enabled": False,
                "session_id_path": "secrets/tiktok_session.txt",
                "username": "",
                "password": "",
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
            },
            "instagram": {
                "enabled": False,
                "username": "",
                "password": "",
                "auth_token_path": "secrets/instagram_auth_token.txt",
                "output_profile": "instagram_1080x1350",
                "visibility": "public",
                "schedule_offset_minutes": 0,
                "retry_limit": 3,
                "caption_hashtags": ["reddit", "stories", "redditstories"],
                "use_stories": False,
                "carousel_enabled": False,
                "enable_comments": True,
                "enable_likes": True
            },
            "facebook": {
                "enabled": False,
                "app_id": "",
                "app_secret": "",
                "access_token_path": "secrets/facebook_access_token.txt",
                "page_id": "",
                "output_profile": "facebook_1080x1920",
                "visibility": "EVERYONE",
                "schedule_offset_minutes": 0,
                "retry_limit": 3,
                "post_type": "video",
                "enable_comments": True,
                "enable_shares": True,
                "allow_unknown_users": True
            }
        }
    }


@pytest.fixture
def create_legacy_config_file(temp_dir, legacy_config_sample):
    """
    Create a legacy config.toml file in the temp directory.
    
    Args:
        temp_dir: Temporary directory path
        legacy_config_sample: Sample legacy config data
        
    Returns:
        Path to created config.toml file
    """
    def _create(config_data=None):
        if config_data is None:
            config_data = legacy_config_sample
        config_path = temp_dir / "config.toml"
        with open(config_path, "w") as f:
            toml.dump(config_data, f)
        return config_path
    return _create


@pytest.fixture
def create_modular_config_files(temp_dir, modular_config_sample):
    """
    Create modular config files in a config/ subdirectory.
    
    Args:
        temp_dir: Temporary directory path
        modular_config_sample: Sample modular config data
        
    Returns:
        Path to config directory
    """
    def _create(modules_data=None):
        if modules_data is None:
            modules_data = modular_config_sample
            
        config_dir = temp_dir / "config"
        config_dir.mkdir(exist_ok=True)
        
        module_files = {
            "app": "App.toml",
            "video_generator": "VideoGeneratorConfig.toml",
            "tts": "TTSConfig.toml",
            "reddit": "RedditConfig.toml",
            "background": "BackgroundConfig.toml",
            "compilations": "CompilationsConfig.toml",
            "upload": "UploadConfig.toml",
        }
        
        for module_key, filename in module_files.items():
            if module_key in modules_data:
                module_path = config_dir / filename
                with open(module_path, "w") as f:
                    toml.dump(modules_data[module_key], f)
        
        return config_dir
    return _create


@pytest.fixture
def copy_templates_to_temp(temp_dir):
    """
    Copy template files from config/templates to temp directory.
    
    Args:
        temp_dir: Temporary directory path
        
    Returns:
        Path to templates directory in temp
    """
    source_templates = Path("config/templates")
    if not source_templates.exists():
        return None
        
    dest_config_dir = temp_dir / "config"
    dest_config_dir.mkdir(exist_ok=True)
    dest_templates = dest_config_dir / "templates"
    
    if source_templates.exists():
        shutil.copytree(source_templates, dest_templates)
    
    return dest_templates


@pytest.fixture
def minimal_config_sample() -> Dict:
    """
    Minimal config with only required fields for testing defaults.
    
    Returns:
        Dictionary with minimal config data
    """
    return {
        "settings": {
            "allow_nsfw": False,
            "theme": "dark",
            "times_to_run": 1,
            "opacity": 0.9,
            "resolution_w": 1080,
            "resolution_h": 1920
        },
        "reddit": {
            "creds": {
                "client_id": "test_client_id_1234",
                "client_secret": "test_client_secret_5678",
                "username": "test_user",
                "password": "test_password"
            },
            "thread": {
                "subreddit": "AskReddit",
                "max_comment_length": 500,
                "min_comments": 20
            }
        }
    }
