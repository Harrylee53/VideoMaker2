"""
Tests for ConfigManager saving and persistence functionality.

Tests cover:
- Saving unified config to modular modules
- Saving updates to individual modules
- Ensuring only relevant module file changes
- Restoring modules from backup
"""

import time
from pathlib import Path
import sys

import pytest
import toml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config.manager import ConfigManager, MODULE_FILES


class TestConfigPersistence:
    """Tests for config persistence using ConfigManager."""
    
    def test_save_modular_config(self, temp_dir, create_modular_config_files):
        """Test saving unified config to modular files."""
        config_dir = create_modular_config_files()
        
        manager = ConfigManager(str(config_dir))
        unified_config = manager.load()
        
        unified_config["settings"]["theme"] = "light"
        unified_config["settings"]["tts"]["voice_choice"] = "tiktok"
        unified_config["reddit"]["thread"]["subreddit"] = "python"
        
        success = manager.save(unified_config)
        assert success is True
        
        app_path = config_dir / MODULE_FILES["app"]
        tts_path = config_dir / MODULE_FILES["tts"]
        reddit_path = config_dir / MODULE_FILES["reddit"]
        
        app_data = toml.load(app_path)
        tts_data = toml.load(tts_path)
        reddit_data = toml.load(reddit_path)
        
        assert app_data["settings"]["theme"] == "light"
        assert tts_data["voice_choice"] == "tiktok"
        assert reddit_data["thread"]["subreddit"] == "python"
    
    def test_save_module_updates_only_target(self, temp_dir, create_modular_config_files):
        """Test that updating a single module only changes its file.""" 
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        app_path = config_dir / MODULE_FILES["app"]
        tts_path = config_dir / MODULE_FILES["tts"]
        
        original_tts_data = toml.load(tts_path)
        original_mtime = app_path.stat().st_mtime
        
        new_app_data = manager.get_module("app")
        new_app_data["settings"]["theme"] = "light"
        
        time.sleep(1) 
        manager.save_module("app", new_app_data)
        
        updated_app_data = toml.load(app_path)
        updated_tts_data = toml.load(tts_path)
        
        assert updated_app_data["settings"]["theme"] == "light"
        assert updated_tts_data == original_tts_data
        assert app_path.stat().st_mtime > original_mtime
    
    def test_save_modules_multiple(self, temp_dir, create_modular_config_files):
        """Test saving multiple modules at once."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        new_app_data = manager.get_module("app")
        new_app_data["settings"]["theme"] = "light"
        
        new_tts_data = manager.get_module("tts")
        new_tts_data["voice_choice"] = "tiktok"
        
        manager.save_modules({"app": new_app_data, "tts": new_tts_data})
        
        app_path = config_dir / MODULE_FILES["app"]
        tts_path = config_dir / MODULE_FILES["tts"]
        
        app_data = toml.load(app_path)
        tts_data = toml.load(tts_path)
        
        assert app_data["settings"]["theme"] == "light"
        assert tts_data["voice_choice"] == "tiktok"
    
    def test_restore_module_from_backup(self, temp_dir, create_modular_config_files):
        """Test restoring a module from backup."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        app_path = config_dir / MODULE_FILES["app"]
        backup_path = app_path.with_suffix('.toml.backup')
        
        app_data = toml.load(app_path)
        manager.save_module("app", app_data)
        
        assert backup_path.exists()
        
        with open(app_path, "w") as f:
            toml.dump({"settings": {"theme": "broken"}}, f)
        
        manager.restore_module_from_backup("app")
        restored_data = toml.load(app_path)
        assert restored_data["settings"]["theme"] == app_data["settings"]["theme"]

    def test_save_module_legacy_mode_error(self, temp_dir, create_legacy_config_file):
        """Test that save_module raises error in legacy mode."""
        legacy_path = create_legacy_config_file()
        manager = ConfigManager(str(legacy_path))
        manager.load()
        
        with pytest.raises(ValueError):
            manager.save_module("app", {"settings": {"theme": "light"}})
