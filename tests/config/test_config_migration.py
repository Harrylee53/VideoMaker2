"""
Tests for ConfigMigrator migration functionality.

Tests cover:
- Migration from legacy to modular
- Verification of migrated data
- Backup creation
- Template default filling
- Idempotency of migration
"""

import sys
from pathlib import Path

import pytest
import toml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config.migrate import ConfigMigrator, migrate_config, check_needs_migration
from config.manager import MODULE_FILES


class TestMigrationDetection:
    """Tests for migration need detection."""
    
    def test_check_needs_migration_with_legacy_only(self, temp_dir, create_legacy_config_file):
        """Test detection when only legacy config exists."""
        config_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(config_path), str(config_dir), verbose=False)
        needs_migration, reason = migrator.check_migration_needed()
        
        assert needs_migration is True
        assert "Legacy config.toml found" in reason or "no modular files exist" in reason
    
    def test_check_no_migration_needed_when_complete(self, temp_dir, create_legacy_config_file, create_modular_config_files):
        """Test detection when all modular files exist."""
        legacy_path = create_legacy_config_file()
        config_dir = create_modular_config_files()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        needs_migration, reason = migrator.check_migration_needed()
        
        assert needs_migration is False
        assert "already exist" in reason
    
    def test_check_migration_needed_partial(self, temp_dir, create_legacy_config_file, modular_config_sample):
        """Test detection with partial modular migration."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        with open(config_dir / "App.toml", "w") as f:
            toml.dump(modular_config_sample["app"], f)
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        needs_migration, reason = migrator.check_migration_needed()
        
        assert needs_migration is True
        assert "Partial migration" in reason
    
    def test_check_needs_migration_no_legacy(self, temp_dir):
        """Test detection when no legacy config exists."""
        config_path = temp_dir / "config.toml"
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(config_path), str(config_dir), verbose=False)
        needs_migration, reason = migrator.check_migration_needed()
        
        assert needs_migration is False
        assert "not found" in reason


class TestMigrationExecution:
    """Tests for executing the migration process."""
    
    def test_migrate_legacy_to_modular(self, temp_dir, create_legacy_config_file, copy_templates_to_temp):
        """Test complete migration from legacy to modular."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir(exist_ok=True)
        
        copy_templates_to_temp
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        success = migrator.migrate(interactive=False)
        
        assert success is True
        
        for module_key, filename in MODULE_FILES.items():
            module_file = config_dir / filename
            assert module_file.exists(), f"Module file {filename} should be created"
    
    def test_migrated_data_integrity(self, temp_dir, create_legacy_config_file, legacy_config_sample):
        """Test that migrated data matches original legacy config."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        app_module = modules["app"]
        assert app_module["settings"]["theme"] == legacy_config_sample["settings"]["theme"]
        assert app_module["settings"]["resolution_w"] == legacy_config_sample["settings"]["resolution_w"]
        
        reddit_module = modules["reddit"]
        assert reddit_module["creds"]["username"] == legacy_config_sample["reddit"]["creds"]["username"]
        assert reddit_module["thread"]["subreddit"] == legacy_config_sample["reddit"]["thread"]["subreddit"]
        
        tts_module = modules["tts"]
        assert tts_module["voice_choice"] == legacy_config_sample["settings"]["tts"]["voice_choice"]
    
    def test_backup_creation(self, temp_dir, create_legacy_config_file):
        """Test that backup is created during migration."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        success = migrator.create_backup()
        
        assert success is True
        backup_path = legacy_path.with_suffix('.toml.backup')
        assert backup_path.exists()
        
        original_data = toml.load(legacy_path)
        backup_data = toml.load(backup_path)
        assert original_data == backup_data
    
    def test_migration_idempotency(self, temp_dir, create_legacy_config_file):
        """Test that running migration multiple times is safe."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        
        success1 = migrator.migrate(interactive=False)
        assert success1 is True
        
        first_migration_data = {}
        for module_key, filename in MODULE_FILES.items():
            module_file = config_dir / filename
            if module_file.exists():
                first_migration_data[module_key] = toml.load(module_file)
        
        success2 = migrator.migrate(interactive=False)
        assert success2 is True
        
        for module_key, filename in MODULE_FILES.items():
            module_file = config_dir / filename
            if module_file.exists():
                second_data = toml.load(module_file)
                assert second_data == first_migration_data[module_key], f"Module {module_key} should be identical"


class TestConfigSplitting:
    """Tests for config splitting logic."""
    
    def test_split_app_module(self, temp_dir, create_legacy_config_file, legacy_config_sample):
        """Test that app settings are correctly split."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        app_module = modules["app"]
        assert "settings" in app_module
        assert app_module["settings"]["theme"] == "dark"
        assert app_module["settings"]["resolution_w"] == 1080
        assert "paths" in app_module
    
    def test_split_tts_module(self, temp_dir, create_legacy_config_file, legacy_config_sample):
        """Test that TTS settings are correctly split."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        tts_module = modules["tts"]
        assert "voice_choice" in tts_module
        assert tts_module["voice_choice"] == "googletranslate"
        assert "parallel_synthesis" in tts_module
    
    def test_split_reddit_module(self, temp_dir, create_legacy_config_file, legacy_config_sample):
        """Test that Reddit settings are correctly split."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        reddit_module = modules["reddit"]
        assert "creds" in reddit_module
        assert reddit_module["creds"]["username"] == "test_user"
        assert "thread" in reddit_module
        assert reddit_module["thread"]["subreddit"] == "AskReddit"
        assert "ai" in reddit_module
    
    def test_split_video_generator_module(self, temp_dir, create_legacy_config_file, legacy_config_sample):
        """Test that video generator settings are correctly split."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        video_gen_module = modules["video_generator"]
        assert "playwright" in video_gen_module
        assert video_gen_module["playwright"]["reuse_browser"] is False
    
    def test_split_background_module(self, temp_dir, create_legacy_config_file, legacy_config_sample):
        """Test that background settings are correctly split."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        background_module = modules["background"]
        assert "background_video" in background_module
        assert background_module["background_video"] == "minecraft"
        assert "background_audio_volume" in background_module


class TestTemplateDefaults:
    """Tests for template default filling."""
    
    def test_fill_missing_settings_from_templates(self, temp_dir, minimal_config_sample, copy_templates_to_temp):
        """Test that missing settings are filled from templates."""
        legacy_path = temp_dir / "config.toml"
        with open(legacy_path, "w") as f:
            toml.dump(minimal_config_sample, f)
        
        config_dir = temp_dir / "config"
        config_dir.mkdir(exist_ok=True)
        
        # Copy templates to temp directory
        templates_dest = copy_templates_to_temp
        if templates_dest is None:
            pytest.skip("Templates not available")
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        app_module = modules["app"]
        assert "channel_name" in app_module["settings"]
    
    def test_preserve_existing_settings(self, temp_dir, create_legacy_config_file, legacy_config_sample):
        """Test that existing settings are preserved during migration."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        app_module = modules["app"]
        assert app_module["settings"]["theme"] == legacy_config_sample["settings"]["theme"]
        
        reddit_module = modules["reddit"]
        assert reddit_module["creds"]["username"] == legacy_config_sample["reddit"]["creds"]["username"]


class TestMigrationVerification:
    """Tests for migration verification."""
    
    def test_verify_successful_migration(self, temp_dir, create_legacy_config_file):
        """Test verification of successful migration."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        migrator.migrate(interactive=False)
        
        is_valid = migrator.verify_migration()
        assert is_valid is True
    
    def test_verify_incomplete_migration(self, temp_dir, create_legacy_config_file, modular_config_sample):
        """Test verification detects incomplete migration."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        with open(config_dir / "App.toml", "w") as f:
            toml.dump(modular_config_sample["app"], f)
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        is_valid = migrator.verify_migration()
        
        assert is_valid is False


class TestMigrationUtilityFunction:
    """Tests for the migrate_config utility function."""
    
    def test_migrate_config_function(self, temp_dir, create_legacy_config_file):
        """Test the migrate_config utility function."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        success = migrate_config(
            legacy_path=str(legacy_path),
            config_dir=str(config_dir),
            interactive=False,
            verbose=False
        )
        
        assert success is True
        
        for module_key, filename in MODULE_FILES.items():
            module_file = config_dir / filename
            assert module_file.exists(), f"Module file {filename} should be created"
    
    def test_check_needs_migration_function(self, temp_dir, create_legacy_config_file):
        """Test the check_needs_migration utility function."""
        legacy_path = create_legacy_config_file()
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        needs_migration = check_needs_migration(str(legacy_path), str(config_dir))
        assert needs_migration is True


class TestUploadModuleMigration:
    """Tests for upload module creation during migration."""
    
    def test_migration_creates_upload_module(self, temp_dir):
        """Test that migration creates UploadConfig.toml with proper structure."""
        # Use the conftest legacy_config_sample which has uploads section
        from tests.conftest import legacy_config_sample
        
        config_path = temp_dir / "config.toml"
        with open(config_path, "w") as f:
            toml.dump(legacy_config_sample(), f)
        
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        success = migrate_config(
            legacy_path=str(config_path),
            config_dir=str(config_dir),
            interactive=False,
            verbose=False
        )
        
        assert success is True
        
        # Check that UploadConfig.toml was created
        upload_config_path = config_dir / "UploadConfig.toml"
        assert upload_config_path.exists()
        
        # Load and verify structure
        upload_config = toml.load(upload_config_path)
        
        # Check all platform sections exist
        expected_platforms = ["youtube", "tiktok", "instagram", "facebook"]
        for platform in expected_platforms:
            assert platform in upload_config, f"Missing {platform} section in UploadConfig.toml"
            
            # Check required fields exist
            platform_config = upload_config[platform]
            assert "enabled" in platform_config
            assert "retry_limit" in platform_config
            assert "schedule_offset_minutes" in platform_config
            assert "output_profile" in platform_config
            assert "visibility" in platform_config
    
    def test_migration_preserves_legacy_upload_settings(self, temp_dir):
        """Test that migration preserves existing upload settings from legacy config."""
        # Use the conftest legacy_config_sample which has uploads section
        from tests.conftest import legacy_config_sample
        
        # Override some upload settings to test preservation
        legacy_config = legacy_config_sample()
        legacy_config["uploads"]["youtube"]["enabled"] = True
        legacy_config["uploads"]["youtube"]["visibility"] = "public"
        legacy_config["uploads"]["tiktok"]["enabled"] = False
        
        config_path = temp_dir / "config.toml"
        with open(config_path, "w") as f:
            toml.dump(legacy_config, f)
        
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        success = migrate_config(
            legacy_path=str(config_path),
            config_dir=str(config_dir),
            interactive=False,
            verbose=False
        )
        
        assert success is True
        
        # Check UploadConfig.toml was created with preserved settings
        upload_config_path = config_dir / "UploadConfig.toml"
        assert upload_config_path.exists()
        
        upload_config = toml.load(upload_config_path)
        
        # Check YouTube settings were preserved
        assert upload_config["youtube"]["enabled"] is True
        assert upload_config["youtube"]["visibility"] == "public"
        
        # Check TikTok settings were preserved  
        assert upload_config["tiktok"]["enabled"] is False
        
        # Check defaults were filled for missing fields
        assert "retry_limit" in upload_config["youtube"]
        assert "schedule_offset_minutes" in upload_config["youtube"]
        assert "output_profile" in upload_config["youtube"]
    
    def test_migration_creates_upload_backup(self, temp_dir):
        """Test that migration creates backup of UploadConfig.toml."""
        # Use the conftest legacy_config_sample which has uploads section
        from tests.conftest import legacy_config_sample
        
        config_path = temp_dir / "config.toml"
        with open(config_path, "w") as f:
            toml.dump(legacy_config_sample(), f)
        
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        success = migrate_config(
            legacy_path=str(config_path),
            config_dir=str(config_dir),
            interactive=False,
            verbose=False
        )
        
        assert success is True
        
        # Check that UploadConfig.toml was created
        upload_config_path = config_dir / "UploadConfig.toml"
        assert upload_config_path.exists()
        
        # Check that backup was created
        backup_path = config_dir / "UploadConfig.toml.backup"
        assert backup_path.exists()
        
        # Verify backup contains same content
        upload_config = toml.load(upload_config_path)
        backup_config = toml.load(backup_path)
        
        assert upload_config == backup_config
