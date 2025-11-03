"""
Tests for ConfigManager update functionality.

Tests cover:
- Updating modules in memory
- Partial updates
- Multiple module updates
- Legacy mode updates
"""

import sys
from pathlib import Path

import pytest
import toml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config.manager import ConfigManager


class TestModuleUpdates:
    """Tests for updating modules in memory."""
    
    def test_update_app_module(self, temp_dir, create_modular_config_files):
        """Test updating app module in memory."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        new_app_data = {
            "settings": {
                "theme": "light",
                "resolution_w": 1440,
                "resolution_h": 2560
            },
            "paths": {
                "uploaded_dir": "custom_uploads"
            }
        }
        
        success = manager.update_module("app", new_app_data)
        assert success is True
        
        updated_app = manager.get_module("app")
        assert updated_app["settings"]["theme"] == "light"
        assert updated_app["settings"]["resolution_w"] == 1440
        assert updated_app["paths"]["uploaded_dir"] == "custom_uploads"
        
        unified = manager.unified_config
        assert unified["settings"]["theme"] == "light"
        assert unified["settings"]["resolution_w"] == 1440
        assert unified["paths"]["uploaded_dir"] == "custom_uploads"
    
    def test_update_tts_module(self, temp_dir, create_modular_config_files):
        """Test updating TTS module in memory."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        new_tts_data = {
            "voice_choice": "elevenlabs",
            "elevenlabs_api_key": "test_key_123",
            "parallel_synthesis": True,
            "max_workers": 8
        }
        
        success = manager.update_module("tts", new_tts_data)
        assert success is True
        
        updated_tts = manager.get_module("tts")
        assert updated_tts["voice_choice"] == "elevenlabs"
        assert updated_tts["elevenlabs_api_key"] == "test_key_123"
        
        unified = manager.unified_config
        assert unified["settings"]["tts"]["voice_choice"] == "elevenlabs"
        assert unified["settings"]["tts"]["parallel_synthesis"] is True
    
    def test_update_reddit_module(self, temp_dir, create_modular_config_files):
        """Test updating Reddit module in memory."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        new_reddit_data = {
            "creds": {
                "client_id": "new_client_id",
                "client_secret": "new_secret",
                "username": "new_user",
                "password": "new_pass",
                "2fa": True
            },
            "thread": {
                "random": True,
                "subreddit": "python",
                "max_comment_length": 600,
                "min_comments": 30
            },
            "ai": {
                "ai_similarity_enabled": True,
                "ai_similarity_keywords": "Python, Programming"
            }
        }
        
        success = manager.update_module("reddit", new_reddit_data)
        assert success is True
        
        updated_reddit = manager.get_module("reddit")
        assert updated_reddit["creds"]["username"] == "new_user"
        assert updated_reddit["thread"]["subreddit"] == "python"
        assert updated_reddit["ai"]["ai_similarity_enabled"] is True
        
        unified = manager.unified_config
        assert unified["reddit"]["creds"]["username"] == "new_user"
        assert unified["reddit"]["thread"]["subreddit"] == "python"
        assert unified["ai"]["ai_similarity_enabled"] is True
    
    def test_update_background_module(self, temp_dir, create_modular_config_files):
        """Test updating background module in memory."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        new_background_data = {
            "background_video": "gta",
            "background_audio": "lofi-2",
            "background_audio_volume": 0.2,
            "background_thumbnail": True
        }
        
        success = manager.update_module("background", new_background_data)
        assert success is True
        
        updated_background = manager.get_module("background")
        assert updated_background["background_video"] == "gta"
        assert updated_background["background_audio_volume"] == 0.2
        
        unified = manager.unified_config
        assert unified["settings"]["background"]["background_video"] == "gta"
    
    def test_update_video_generator_module(self, temp_dir, create_modular_config_files):
        """Test updating video generator module in memory."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        new_video_gen_data = {
            "playwright": {
                "reuse_browser": True,
                "launch_timeout": 60000
            },
            "gpu": {
                "enable": True,
                "encoder": "nvidia"
            }
        }
        
        success = manager.update_module("video_generator", new_video_gen_data)
        assert success is True
        
        updated_video_gen = manager.get_module("video_generator")
        assert updated_video_gen["playwright"]["reuse_browser"] is True
        assert updated_video_gen["gpu"]["enable"] is True
        
        unified = manager.unified_config
        assert unified["settings"]["playwright"]["reuse_browser"] is True
        assert unified["settings"]["gpu"]["enable"] is True
    
    def test_update_module_preserves_other_modules(self, temp_dir, create_modular_config_files):
        """Test that updating one module doesn't affect others."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        original_tts = manager.get_module("tts").copy()
        original_reddit = manager.get_module("reddit").copy()
        
        new_app_data = {
            "settings": {"theme": "light"},
            "paths": {"uploaded_dir": "new_uploads"}
        }
        manager.update_module("app", new_app_data)
        
        updated_tts = manager.get_module("tts")
        updated_reddit = manager.get_module("reddit")
        
        assert updated_tts["voice_choice"] == original_tts["voice_choice"]
        assert updated_reddit["creds"]["username"] == original_reddit["creds"]["username"]


class TestLegacyModeUpdates:
    """Tests for updating configs in legacy mode."""
    
    def test_update_legacy_config(self, temp_dir, create_legacy_config_file):
        """Test updating legacy config."""
        legacy_path = create_legacy_config_file()
        manager = ConfigManager(str(legacy_path))
        config = manager.load()
        
        config["settings"]["theme"] = "light"
        config["settings"]["resolution_w"] = 1440
        config["reddit"]["thread"]["subreddit"] = "python"
        
        success = manager.save(config)
        assert success is True
        
        reloaded = toml.load(legacy_path)
        assert reloaded["settings"]["theme"] == "light"
        assert reloaded["settings"]["resolution_w"] == 1440
        assert reloaded["reddit"]["thread"]["subreddit"] == "python"
    
    def test_legacy_backup_created_on_save(self, temp_dir, create_legacy_config_file):
        """Test that backup is created when saving legacy config."""
        legacy_path = create_legacy_config_file()
        manager = ConfigManager(str(legacy_path))
        config = manager.load()
        
        config["settings"]["theme"] = "light"
        manager.save(config)
        
        backup_path = legacy_path.with_suffix('.toml.backup')
        assert backup_path.exists()
        
        backup_data = toml.load(backup_path)
        assert "settings" in backup_data


class TestPartialUpdates:
    """Tests for partial configuration updates."""
    
    def test_partial_app_settings_update(self, temp_dir, create_modular_config_files):
        """Test updating only part of app settings."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        app_data = manager.get_module("app")
        original_resolution_w = app_data["settings"]["resolution_w"]
        
        app_data["settings"]["theme"] = "light"
        
        manager.update_module("app", app_data)
        
        updated_app = manager.get_module("app")
        assert updated_app["settings"]["theme"] == "light"
        assert updated_app["settings"]["resolution_w"] == original_resolution_w
    
    def test_partial_reddit_creds_update(self, temp_dir, create_modular_config_files):
        """Test updating only Reddit credentials."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        reddit_data = manager.get_module("reddit")
        original_subreddit = reddit_data["thread"]["subreddit"]
        
        reddit_data["creds"]["username"] = "new_username"
        reddit_data["creds"]["password"] = "new_password"
        
        manager.update_module("reddit", reddit_data)
        
        updated_reddit = manager.get_module("reddit")
        assert updated_reddit["creds"]["username"] == "new_username"
        assert updated_reddit["creds"]["password"] == "new_password"
        assert updated_reddit["thread"]["subreddit"] == original_subreddit


class TestMultiModuleUpdates:
    """Tests for updating multiple modules at once."""
    
    def test_update_multiple_modules_sequentially(self, temp_dir, create_modular_config_files):
        """Test updating multiple modules in sequence."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        app_data = manager.get_module("app")
        app_data["settings"]["theme"] = "light"
        manager.update_module("app", app_data)
        
        tts_data = manager.get_module("tts")
        tts_data["voice_choice"] = "tiktok"
        manager.update_module("tts", tts_data)
        
        reddit_data = manager.get_module("reddit")
        reddit_data["thread"]["subreddit"] = "python"
        manager.update_module("reddit", reddit_data)
        
        unified = manager.unified_config
        assert unified["settings"]["theme"] == "light"
        assert unified["settings"]["tts"]["voice_choice"] == "tiktok"
        assert unified["reddit"]["thread"]["subreddit"] == "python"
    
    def test_save_multiple_modules_batch(self, temp_dir, create_modular_config_files):
        """Test saving multiple modules in a batch."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        app_data = manager.get_module("app")
        app_data["settings"]["theme"] = "light"
        
        tts_data = manager.get_module("tts")
        tts_data["voice_choice"] = "tiktok"
        
        reddit_data = manager.get_module("reddit")
        reddit_data["thread"]["subreddit"] = "python"
        
        modules = {
            "app": app_data,
            "tts": tts_data,
            "reddit": reddit_data
        }
        
        success = manager.save_modules(modules)
        assert success is True
        
        new_manager = ConfigManager(str(config_dir))
        new_config = new_manager.load()
        
        assert new_config["settings"]["theme"] == "light"
        assert new_config["settings"]["tts"]["voice_choice"] == "tiktok"
        assert new_config["reddit"]["thread"]["subreddit"] == "python"
