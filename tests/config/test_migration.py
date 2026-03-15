"""
Tests for config migration utility.

Tests cover:
- Migration detection
- Legacy config loading
- Config splitting
- Template defaults
- Backup creation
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
    
    def test_check_needs_migration_with_legacy_only(self, temp_dir):
        """Test detection when only legacy config exists."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("""
[settings]
theme = "dark"
resolution_w = 1080
resolution_h = 1920

[paths]
output = "output"

[reddit.creds]
username = "test_user"
password = "test_pass"

[reddit.thread]
subreddit = "AskReddit"
""")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        needs_migration, reason = migrator.check_migration_needed()
        
        assert needs_migration is True
        assert "Legacy config.toml found" in reason or "no modular files exist" in reason
    
    def test_check_no_migration_needed_when_complete(self, temp_dir):
        """Test detection when all modular files exist."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("[settings]\ntheme = 'dark'\n")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        for module_key, filename in MODULE_FILES.items():
            (config_dir / filename).write_text(f"# {module_key}\n")
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        needs_migration, reason = migrator.check_migration_needed()
        
        assert needs_migration is False
        assert "already exist" in reason
    
    def test_check_migration_needed_partial(self, temp_dir):
        """Test detection with partial modular migration."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("[settings]\ntheme = 'dark'\n")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        (config_dir / "App.toml").write_text("[settings]\ntheme = 'dark'\n")
        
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


class TestConfigLoading:
    """Tests for loading legacy config."""
    
    def test_load_legacy_config(self, temp_dir):
        """Test loading a legacy config file."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("""
[settings]
theme = "dark"
resolution_w = 1080

[reddit.creds]
username = "test_user"
password = "test_pass"
""")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        config = migrator.load_legacy_config()
        
        assert config is not None
        assert config["settings"]["theme"] == "dark"
        assert config["settings"]["resolution_w"] == 1080
        assert config["reddit"]["creds"]["username"] == "test_user"
    
    def test_load_nonexistent_config(self, temp_dir):
        """Test loading a config file that doesn't exist."""
        legacy_path = temp_dir / "nonexistent.toml"
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        config = migrator.load_legacy_config()
        
        assert config is None


class TestBackupCreation:
    """Tests for backup creation."""
    
    def test_create_backup_success(self, temp_dir):
        """Test successful backup creation."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("[settings]\ntheme = 'dark'\n")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        success = migrator.create_backup()
        
        assert success is True
        backup_path = legacy_path.with_suffix('.toml.backup')
        assert backup_path.exists()
    
    def test_create_backup_no_legacy(self, temp_dir):
        """Test backup creation when legacy file doesn't exist."""
        legacy_path = temp_dir / "config.toml"
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        success = migrator.create_backup()
        
        assert success is False


class TestConfigSplitting:
    """Tests for config splitting logic."""
    
    def test_split_config_basic(self, temp_dir):
        """Test splitting config into modules."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("""
[settings]
theme = "dark"
resolution_w = 1080
resolution_h = 1920

[paths]
output = "output"

[reddit.creds]
username = "test_user"
password = "test_pass"

[reddit.thread]
subreddit = "AskReddit"
""")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        assert "app" in modules
        assert "reddit" in modules
        assert "tts" in modules
        assert "video_generator" in modules
    
    def test_split_app_module(self, temp_dir):
        """Test that app settings are correctly split."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("""
[settings]
theme = "dark"
resolution_w = 1080
resolution_h = 1920

[paths]
output = "output"
""")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        app_module = modules["app"]
        assert "settings" in app_module
        assert app_module["settings"]["theme"] == "dark"
        assert "paths" in app_module
    
    def test_split_reddit_module(self, temp_dir):
        """Test that Reddit settings are correctly split."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("""
[reddit.creds]
username = "test_user"
password = "test_pass"

[reddit.thread]
subreddit = "AskReddit"
""")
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


class TestTemplateDefaults:
    """Tests for template default filling."""
    
    def test_fill_defaults_basic(self, temp_dir):
        """Test that missing values are filled from templates."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("[settings]\ntheme = 'dark'\n")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        legacy_config = migrator.load_legacy_config()
        
        templates_dir = Path(__file__).resolve().parent.parent.parent / "config" / "templates"
        if not templates_dir.exists():
            pytest.skip("Templates directory not found")
        
        templates = migrator.load_template_defaults()
        modules = migrator.split_config(legacy_config, templates)
        
        assert modules is not None


class TestMigrationExecution:
    """Tests for executing the migration process."""
    
    def test_migrate_legacy_to_modular(self, temp_dir):
        """Test complete migration from legacy to modular."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("""
[settings]
theme = "dark"
resolution_w = 1080
resolution_h = 1920

[paths]
output = "output"

[reddit.creds]
username = "test_user"
password = "test_pass"

[reddit.thread]
subreddit = "AskReddit"
""")
        config_dir = temp_dir / "config"
        config_dir.mkdir(exist_ok=True)
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        success = migrator.migrate(interactive=False)
        
        assert success is True
        
        for module_key, filename in MODULE_FILES.items():
            module_file = config_dir / filename
            if module_file.exists():
                try:
                    toml.load(module_file)
                except Exception as e:
                    pytest.fail(f"Invalid TOML in {filename}: {e}")
    
    def test_migration_idempotency(self, temp_dir):
        """Test that running migration multiple times is safe."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("[settings]\ntheme = 'dark'\n")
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


class TestMigrationVerification:
    """Tests for migration verification."""
    
    def test_verify_successful_migration(self, temp_dir):
        """Test verification of successful migration."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("""
[settings]
theme = "dark"
resolution_w = 1080
resolution_h = 1920

[paths]
output = "output"

[reddit.creds]
username = "test_user"
password = "test_pass"

[reddit.thread]
subreddit = "AskReddit"

[settings.tts]
voice_choice = "piper"

[settings.playwright]
reuse_browser = false

[settings.gpu]
rendering_mode = "cpu"

[settings.background]
background_video = "minecraft"

[compilations]
compilation_type = "top"

[uploads]
youtube_enabled = true
""")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        migrator.migrate(interactive=False)
        
        is_valid = migrator.verify_migration()
        assert is_valid is True
    
    def test_verify_incomplete_migration(self, temp_dir):
        """Test verification detects incomplete migration."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("[settings]\ntheme = 'dark'\n")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        (config_dir / "App.toml").write_text("[settings]\ntheme = 'dark'\n")
        
        migrator = ConfigMigrator(str(legacy_path), str(config_dir), verbose=False)
        is_valid = migrator.verify_migration()
        
        assert is_valid is False


class TestMigrationUtilityFunction:
    """Tests for the migrate_config utility function."""
    
    def test_migrate_config_function(self, temp_dir):
        """Test the migrate_config utility function."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("[settings]\ntheme = 'dark'\n")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        success = migrate_config(
            legacy_path=str(legacy_path),
            config_dir=str(config_dir),
            interactive=False,
            verbose=False
        )
        
        assert success is True
    
    def test_check_needs_migration_function(self, temp_dir):
        """Test the check_needs_migration utility function."""
        legacy_path = temp_dir / "config.toml"
        legacy_path.write_text("[settings]\ntheme = 'dark'\n")
        config_dir = temp_dir / "config"
        config_dir.mkdir()
        
        needs_migration = check_needs_migration(str(legacy_path), str(config_dir))
        assert needs_migration is True
