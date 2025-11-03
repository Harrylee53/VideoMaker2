"""
Tests for ConfigManager loading functionality.

Tests cover:
- Loading with full set of module TOMLs (happy path)
- Loading with missing module files and verifying defaults
- Loading from legacy config.toml (backward compatibility)
- Module-specific loading
"""

import sys
from pathlib import Path

import toml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config.manager import ConfigManager


class TestConfigLoaderModular:
    """Tests for modular configuration loading."""
    
    def test_load_full_modular_config(self, temp_dir, create_modular_config_files, modular_config_sample):
        """Test loading with a full set of module TOML files (happy path)."""
        config_dir = create_modular_config_files()
        
        manager = ConfigManager(str(config_dir))
        assert manager.is_modular is True
        
        config = manager.load()
        
        assert config is not None
        assert "settings" in config
        assert "reddit" in config
        assert "paths" in config
        
        assert config["settings"]["theme"] == "dark"
        assert config["settings"]["resolution_w"] == 1080
        assert config["settings"]["resolution_h"] == 1920
        assert config["settings"]["tts"]["voice_choice"] == "googletranslate"
        assert config["settings"]["background"]["background_video"] == "minecraft"
        assert config["reddit"]["creds"]["username"] == "test_user"
        assert config["reddit"]["thread"]["subreddit"] == "AskReddit"
    
    def test_load_modular_config_with_missing_modules(self, temp_dir, modular_config_sample):
        """Test loading when some module files are missing."""
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        app_data = modular_config_sample["app"]
        reddit_data = modular_config_sample["reddit"]
        
        with open(config_dir / "App.toml", "w") as f:
            toml.dump(app_data, f)
        with open(config_dir / "RedditConfig.toml", "w") as f:
            toml.dump(reddit_data, f)
        
        manager = ConfigManager(str(config_dir))
        assert manager.is_modular is True
        
        config = manager.load()
        
        assert config is not None
        assert "settings" in config
        assert config["settings"]["theme"] == "dark"
        assert "reddit" in config
        assert config["reddit"]["creds"]["username"] == "test_user"
        
        assert "tts" not in config.get("settings", {})
    
    def test_get_module_data(self, temp_dir, create_modular_config_files):
        """Test retrieving individual module data."""
        config_dir = create_modular_config_files()
        
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        app_module = manager.get_module("app")
        assert app_module is not None
        assert "settings" in app_module
        assert app_module["settings"]["theme"] == "dark"
        
        tts_module = manager.get_module("tts")
        assert tts_module is not None
        assert tts_module["voice_choice"] == "googletranslate"
        
        reddit_module = manager.get_module("reddit")
        assert reddit_module is not None
        assert "creds" in reddit_module
        assert "thread" in reddit_module
        assert reddit_module["creds"]["username"] == "test_user"
    
    def test_get_section_by_path(self, temp_dir, create_modular_config_files):
        """Test retrieving config sections by dot-separated path."""
        config_dir = create_modular_config_files()
        
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        tts_section = manager.get_section("settings.tts")
        assert tts_section is not None
        assert tts_section["voice_choice"] == "googletranslate"
        
        reddit_creds = manager.get_section("reddit.creds")
        assert reddit_creds is not None
        assert reddit_creds["username"] == "test_user"
        
        background_section = manager.get_section("settings.background")
        assert background_section is not None
        assert background_section["background_video"] == "minecraft"
        
        nonexistent = manager.get_section("settings.nonexistent")
        assert nonexistent is None


class TestConfigLoaderLegacy:
    """Tests for legacy configuration loading."""
    
    def test_load_legacy_config(self, temp_dir, create_legacy_config_file, legacy_config_sample):
        """Test loading from legacy config.toml (backward compatibility)."""
        config_path = create_legacy_config_file()
        
        manager = ConfigManager(str(config_path))
        assert manager.is_modular is False
        
        config = manager.load()
        
        assert config is not None
        assert "settings" in config
        assert config["settings"]["theme"] == "dark"
        assert config["settings"]["resolution_w"] == 1080
        assert config["settings"]["tts"]["voice_choice"] == "googletranslate"
        assert config["reddit"]["creds"]["username"] == "test_user"
    
    def test_load_minimal_legacy_config(self, temp_dir, create_legacy_config_file, minimal_config_sample):
        """Test loading legacy config with minimal required fields."""
        config_path = create_legacy_config_file(minimal_config_sample)
        
        manager = ConfigManager(str(config_path))
        config = manager.load()
        
        assert config is not None
        assert config["settings"]["allow_nsfw"] is False
        assert config["settings"]["theme"] == "dark"
        assert config["reddit"]["creds"]["client_id"] == "test_client_id_1234"
    
    def test_get_module_from_legacy(self, temp_dir, create_legacy_config_file):
        """Test extracting module data from legacy config."""
        config_path = create_legacy_config_file()
        
        manager = ConfigManager(str(config_path))
        manager.load()
        
        app_module = manager.get_module("app")
        assert app_module is not None
        assert "settings" in app_module
        assert app_module["settings"]["theme"] == "dark"
        
        tts_module = manager.get_module("tts")
        assert tts_module is not None
        assert tts_module["voice_choice"] == "googletranslate"
        
        reddit_module = manager.get_module("reddit")
        assert reddit_module is not None
        assert "creds" in reddit_module
        assert reddit_module["creds"]["username"] == "test_user"
    
    def test_legacy_config_not_found(self, temp_dir):
        """Test handling of missing legacy config file."""
        config_path = temp_dir / "nonexistent.toml"
        
        manager = ConfigManager(str(config_path))
        config = manager.load()
        
        assert config == {}


class TestConfigModeDetection:
    """Tests for automatic config mode detection."""
    
    def test_detect_legacy_mode(self, temp_dir, create_legacy_config_file):
        """Test detection of legacy mode when config.toml exists."""
        config_path = create_legacy_config_file()
        
        manager = ConfigManager(str(config_path))
        assert manager.is_modular is False
    
    def test_detect_modular_mode_by_directory(self, temp_dir, create_modular_config_files):
        """Test detection of modular mode when passed a directory."""
        config_dir = create_modular_config_files()
        
        manager = ConfigManager(str(config_dir))
        assert manager.is_modular is True
    
    def test_detect_modular_mode_by_files(self, temp_dir, modular_config_sample, monkeypatch):
        """Test detection of modular mode when module files exist."""
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        with open(config_dir / "App.toml", "w") as f:
            toml.dump(modular_config_sample["app"], f)
        
        monkeypatch.chdir(temp_dir)
        manager = ConfigManager("config.toml")
        assert manager.is_modular is True


class TestConfigDefaults:
    """Tests for default value handling."""
    
    def test_load_empty_modular_directory(self, temp_dir):
        """Test loading when config directory exists but has no files."""
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        manager = ConfigManager(str(config_dir))
        config = manager.load()
        
        assert config is not None
        assert isinstance(config, dict)
    
    def test_partial_module_loading(self, temp_dir, modular_config_sample):
        """Test that partial modules load without error."""
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        app_data = {"settings": {"theme": "light"}}
        with open(config_dir / "App.toml", "w") as f:
            toml.dump(app_data, f)
        
        manager = ConfigManager(str(config_dir))
        config = manager.load()
        
        assert config is not None
        assert config["settings"]["theme"] == "light"


class TestConfigIntegrity:
    """Tests for config data integrity and structure."""
    
    def test_modular_to_unified_structure(self, temp_dir, create_modular_config_files, legacy_config_sample):
        """Test that modular config merges to same structure as legacy."""
        config_dir = create_modular_config_files()
        
        manager = ConfigManager(str(config_dir))
        modular_unified = manager.load()
        
        legacy_path = temp_dir / "config_legacy.toml"
        with open(legacy_path, "w") as f:
            toml.dump(legacy_config_sample, f)
        
        legacy_manager = ConfigManager(str(legacy_path))
        legacy_config = legacy_manager.load()
        
        assert set(modular_unified.keys()) == set(legacy_config.keys())
        assert modular_unified["settings"]["theme"] == legacy_config["settings"]["theme"]
        assert modular_unified["reddit"]["creds"]["username"] == legacy_config["reddit"]["creds"]["username"]
    
    def test_all_modules_accessible(self, temp_dir, create_modular_config_files):
        """Test that all expected modules can be accessed."""
        config_dir = create_modular_config_files()
        
        manager = ConfigManager(str(config_dir))
        manager.load()
        
        expected_modules = ["app", "video_generator", "tts", "reddit", "background", "compilations", "upload"]
        
        for module_key in expected_modules:
            module_data = manager.get_module(module_key)
            assert module_data is not None, f"Module {module_key} should be accessible"
