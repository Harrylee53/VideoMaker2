"""
Tests for upload configuration functionality.

Tests cover:
- Upload module structure and validation
- Multi-platform support (YouTube, TikTok, Instagram, Facebook)
- Per-platform defaults and validation rules
- Nested configuration objects
- Helper accessor functions
"""

import sys
from pathlib import Path

import pytest
import toml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config.validation import upload_checks, module_checks_map
from config.manager import ConfigManager
from utils.settings import get_upload_settings


class TestUploadValidation:
    """Tests for upload configuration validation rules."""
    
    def test_upload_checks_exist(self):
        """Test that upload_checks dictionary is defined and populated."""
        assert upload_checks is not None
        assert len(upload_checks) > 0
    
    def test_upload_checks_in_module_map(self):
        """Test that upload checks are registered in module map."""
        assert "upload" in module_checks_map
        assert module_checks_map["upload"] == upload_checks
    
    def test_youtube_checks_have_required_fields(self):
        """Test YouTube settings have proper validation rules."""
        youtube_fields = [k for k in upload_checks.keys() if k.startswith("youtube.")]
        assert len(youtube_fields) > 0
        
        # Check enabled flag
        assert "youtube.enabled" in upload_checks
        assert upload_checks["youtube.enabled"]["type"] == "bool"
        assert upload_checks["youtube.enabled"]["default"] is False
    
    def test_tiktok_checks_have_required_fields(self):
        """Test TikTok settings have proper validation rules."""
        tiktok_fields = [k for k in upload_checks.keys() if k.startswith("tiktok.")]
        assert len(tiktok_fields) > 0
        
        # Check enabled flag
        assert "tiktok.enabled" in upload_checks
        assert upload_checks["tiktok.enabled"]["type"] == "bool"
        assert upload_checks["tiktok.enabled"]["default"] is False
        
        # Check hashtag limits
        assert "tiktok.max_hashtags" in upload_checks
        assert upload_checks["tiktok.max_hashtags"]["nmin"] == 0
        assert upload_checks["tiktok.max_hashtags"]["nmax"] == 50
    
    def test_instagram_checks_have_required_fields(self):
        """Test Instagram settings have proper validation rules."""
        instagram_fields = [k for k in upload_checks.keys() if k.startswith("instagram.")]
        assert len(instagram_fields) > 0
        
        # Check enabled flag
        assert "instagram.enabled" in upload_checks
        assert upload_checks["instagram.enabled"]["type"] == "bool"
        assert upload_checks["instagram.enabled"]["default"] is False
    
    def test_facebook_checks_have_required_fields(self):
        """Test Facebook settings have proper validation rules."""
        facebook_fields = [k for k in upload_checks.keys() if k.startswith("facebook.")]
        assert len(facebook_fields) > 0
        
        # Check enabled flag
        assert "facebook.enabled" in upload_checks
        assert upload_checks["facebook.enabled"]["type"] == "bool"
        assert upload_checks["facebook.enabled"]["default"] is False
    
    def test_visibility_enum_options(self):
        """Test visibility settings have proper enum options."""
        # YouTube visibility
        assert upload_checks["youtube.visibility"]["options"] == ["private", "unlisted", "public"]
        
        # TikTok visibility
        assert upload_checks["tiktok.visibility"]["options"] == ["public", "friends", "private"]
        
        # Instagram visibility
        assert upload_checks["instagram.visibility"]["options"] == ["public", "private"]
        
        # Facebook visibility
        assert upload_checks["facebook.visibility"]["options"] == ["EVERYONE", "FRIENDS", "SELF", "CUSTOM"]
    
    def test_schedule_offset_numeric_ranges(self):
        """Test schedule offset has proper numeric range validation."""
        for platform in ["youtube", "tiktok", "instagram", "facebook"]:
            key = f"{platform}.schedule_offset_minutes"
            assert key in upload_checks
            assert upload_checks[key]["type"] == "int"
            assert upload_checks[key]["nmin"] == 0
            assert upload_checks[key]["nmax"] == 10080  # 7 days
    
    def test_retry_limit_numeric_ranges(self):
        """Test retry_limit has proper numeric range validation."""
        for platform in ["youtube", "tiktok", "instagram", "facebook"]:
            key = f"{platform}.retry_limit"
            assert key in upload_checks
            assert upload_checks[key]["type"] == "int"
            assert upload_checks[key]["nmin"] == 1
            assert upload_checks[key]["nmax"] == 10
    
    def test_credential_path_defaults(self):
        """Test that credential storage paths have proper defaults."""
        assert upload_checks["youtube.api_key_path"]["default"] == "secrets/youtube_api_key.txt"
        assert upload_checks["youtube.refresh_token_path"]["default"] == "secrets/youtube_refresh_token.txt"
        assert upload_checks["tiktok.access_token_path"]["default"] == "secrets/tiktok_access_token.txt"
        assert upload_checks["instagram.auth_token_path"]["default"] == "secrets/instagram_auth_token.txt"
        assert upload_checks["facebook.access_token_path"]["default"] == "secrets/facebook_access_token.txt"
        assert upload_checks["facebook.user_access_token_path"]["default"] == "secrets/facebook_user_access_token.txt"
    
    def test_all_checks_are_optional(self):
        """Test that all upload checks are marked as optional (no required upload config)."""
        for key, rules in upload_checks.items():
            assert rules.get("optional", True) is True


class TestUploadSettings:
    """Tests for upload settings retrieval and defaults."""
    
    def test_get_upload_settings_returns_dict(self):
        """Test that get_upload_settings returns a dictionary."""
        settings = get_upload_settings()
        assert isinstance(settings, dict)
    
    def test_get_upload_settings_has_all_platforms(self):
        """Test that upload settings include all four platforms."""
        settings = get_upload_settings()
        platforms = ["youtube", "tiktok", "instagram", "facebook"]
        for platform in platforms:
            assert platform in settings
            assert isinstance(settings[platform], dict)
    
    def test_youtube_defaults(self):
        """Test YouTube platform defaults."""
        settings = get_upload_settings()
        youtube = settings["youtube"]
        
        assert youtube["enabled"] is False
        assert youtube["visibility"] == "private"
        assert youtube["output_profile"] == "youtube_1080p"
        assert youtube["schedule_offset_minutes"] == 0
        assert youtube["retry_limit"] == 3
        assert youtube["category"] == "Entertainment"
    
    def test_tiktok_defaults(self):
        """Test TikTok platform defaults."""
        settings = get_upload_settings()
        tiktok = settings["tiktok"]
        
        assert tiktok["enabled"] is False
        assert tiktok["visibility"] == "public"
        assert tiktok["output_profile"] == "tiktok_1080x1920"
        assert tiktok["max_hashtags"] == 8
        assert tiktok["auto_captions"] is True
        assert tiktok["duet_enabled"] is False
        assert tiktok["stitch_enabled"] is False
        assert "reddit" in tiktok["default_hashtags"]
    
    def test_instagram_defaults(self):
        """Test Instagram platform defaults."""
        settings = get_upload_settings()
        instagram = settings["instagram"]
        
        assert instagram["enabled"] is False
        assert instagram["visibility"] == "public"
        assert instagram["output_profile"] == "instagram_1080x1350"
        assert instagram["use_stories"] is False
        assert instagram["carousel_enabled"] is False
        assert instagram["enable_comments"] is True
        assert instagram["enable_likes"] is True
    
    def test_facebook_defaults(self):
        """Test Facebook platform defaults."""
        settings = get_upload_settings()
        facebook = settings["facebook"]
        
        assert facebook["enabled"] is False
        assert facebook["visibility"] == "EVERYONE"
        assert facebook["output_profile"] == "facebook_1080x1920"
        assert facebook["user_access_token_path"] == "secrets/facebook_user_access_token.txt"
        assert facebook["post_type"] == "video"
        assert facebook["enable_comments"] is True
        assert facebook["enable_shares"] is True


class TestUploadTemplate:
    """Tests for upload configuration template file."""
    
    def test_upload_template_exists(self, copy_templates_to_temp):
        """Test that UploadConfig.toml template exists."""
        template_path = Path("config/templates/UploadConfig.toml")
        assert template_path.exists(), "UploadConfig.toml template not found"
    
    def test_upload_template_valid_toml(self):
        """Test that UploadConfig.toml is valid TOML."""
        template_path = Path("config/templates/UploadConfig.toml")
        if template_path.exists():
            config = toml.load(template_path)
            assert isinstance(config, dict)
            assert "youtube" in config
            assert "tiktok" in config
            assert "instagram" in config
            assert "facebook" in config
    
    def test_upload_template_structure(self):
        """Test the structure of UploadConfig.toml template."""
        template_path = Path("config/templates/UploadConfig.toml")
        if template_path.exists():
            config = toml.load(template_path)
            
            # Check each platform section
            for platform in ["youtube", "tiktok", "instagram", "facebook"]:
                assert platform in config
                platform_config = config[platform]
                
                # Each platform should have enabled flag
                assert "enabled" in platform_config
                assert isinstance(platform_config["enabled"], bool)
                
                # Each platform should have visibility
                assert "visibility" in platform_config
                
                # Each platform should have retry_limit
                assert "retry_limit" in platform_config
                assert isinstance(platform_config["retry_limit"], int)


class TestUploadModuleIntegration:
    """Integration tests for upload module with ConfigManager."""
    
    def test_modular_config_with_upload_module(self, temp_dir, modular_config_sample, copy_templates_to_temp):
        """Test ConfigManager loads modular upload config."""
        # Create modular config files
        config_dir = temp_dir / "config"
        config_dir.mkdir(exist_ok=True)
        
        # Copy templates
        import shutil
        template_src = Path("config/templates")
        if template_src.exists():
            template_dst = config_dir / "templates"
            if template_dst.exists():
                shutil.rmtree(template_dst)
            shutil.copytree(template_src, template_dst)
        
        # Create UploadConfig.toml in modular directory
        upload_config = modular_config_sample.get("upload", {})
        upload_path = config_dir / "UploadConfig.toml"
        with open(upload_path, "w") as f:
            toml.dump(upload_config, f)
        
        # Load with ConfigManager
        manager = ConfigManager(str(config_dir))
        config = manager.load()
        
        # Verify upload module is loaded
        if "upload" in config:
            upload = config.get("upload", {})
            assert "youtube" in upload or "tiktok" in upload or "instagram" in upload or "facebook" in upload
    
    def test_get_upload_settings_with_empty_config(self):
        """Test get_upload_settings provides defaults when config is empty."""
        # This tests the fallback behavior
        settings = get_upload_settings()
        
        # All platforms should be present with defaults
        assert settings["youtube"]["enabled"] is False
        assert settings["tiktok"]["enabled"] is False
        assert settings["instagram"]["enabled"] is False
        assert settings["facebook"]["enabled"] is False


class TestUploadConfigMigration:
    """Tests for upload config migration from legacy format."""
    
    def test_legacy_upload_section_structure(self, legacy_config_sample):
        """Test that legacy config has uploads section."""
        assert "uploads" in legacy_config_sample
        uploads = legacy_config_sample["uploads"]
        
        # Legacy format should have YouTube and TikTok
        assert "youtube" in uploads
        assert "tiktok" in uploads
    
    def test_modular_upload_section_structure(self, modular_config_sample):
        """Test that modular config has upload section."""
        assert "upload" in modular_config_sample
        upload = modular_config_sample["upload"]
        
        # Modular format should have all four platforms
        assert "youtube" in upload
        assert "tiktok" in upload
        assert "instagram" in upload
        assert "facebook" in upload
