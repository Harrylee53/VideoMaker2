"""
Tests for platform profiles functionality.

This test suite covers:
- Profile definitions and validation
- Platform profile retrieval
- Duration validation
- FFmpeg filter generation
- Master profile functionality
"""

import pytest
from video_creation.platform_profiles import (
    VideoProfile, 
    get_profile, 
    get_platform_profiles, 
    get_all_profiles,
    validate_profile_for_platform,
    get_master_profile,
    PLATFORM_PROFILES,
    AspectRatio
)


class TestVideoProfile:
    """Test the VideoProfile class functionality."""
    
    def test_video_profile_creation(self):
        """Test creating a basic video profile."""
        profile = VideoProfile(
            name="Test Profile",
            platform="test",
            width=1080,
            height=1920,
            fps=30
        )
        
        assert profile.name == "Test Profile"
        assert profile.platform == "test"
        assert profile.width == 1080
        assert profile.height == 1920
        assert profile.fps == 30
        assert profile.aspect_ratio == AspectRatio.VERTICAL_9_16
    
    def test_resolution_string(self):
        """Test resolution string generation."""
        profile = VideoProfile("Test", "test", 1920, 1080)
        assert profile.resolution_string == "1920x1080"
    
    def test_aspect_ratio_string(self):
        """Test aspect ratio string generation."""
        profile = VideoProfile("Test", "test", 1920, 1080)
        assert profile.aspect_ratio_string == "16:9"
    
    def test_duration_validation_success(self):
        """Test successful duration validation."""
        profile = VideoProfile(
            "Test", "test", 1080, 1920,
            min_duration_seconds=30,
            max_duration_seconds=180
        )
        
        # Test valid duration
        is_valid, message = profile.validate_duration(60)
        assert is_valid is True
        assert message == ""
        
        # Test boundary values
        is_valid, message = profile.validate_duration(30)
        assert is_valid is True
        
        is_valid, message = profile.validate_duration(180)
        assert is_valid is True
    
    def test_duration_validation_failure(self):
        """Test duration validation failures."""
        profile = VideoProfile(
            "Test", "test", 1080, 1920,
            min_duration_seconds=30,
            max_duration_seconds=180
        )
        
        # Test too short
        is_valid, message = profile.validate_duration(15)
        assert is_valid is False
        assert "below minimum" in message
        
        # Test too long
        is_valid, message = profile.validate_duration(200)
        assert is_valid is False
        assert "exceeds maximum" in message
    
    def test_ffmpeg_filters_same_aspect_ratio(self):
        """Test FFmpeg filter generation for same aspect ratio."""
        profile = VideoProfile("Test", "test", 1080, 1920)
        filters = profile.get_ffmpeg_filters(1080, 1920)
        
        # Should just scale when aspect ratios match
        assert len(filters) == 1
        assert "scale=1080:1920" in filters
    
    def test_ffmpeg_filters_different_aspect_ratio(self):
        """Test FFmpeg filter generation for different aspect ratios."""
        # Test wider source (landscape to vertical)
        profile = VideoProfile("Test", "test", 1080, 1920)
        filters = profile.get_ffmpeg_filters(1920, 1080)
        
        assert len(filters) == 2
        assert any("scale=" in f for f in filters)
        assert any("pad=" in f for f in filters)
        
        # Test taller source (vertical to landscape)
        profile = VideoProfile("Test", "test", 1920, 1080)
        filters = profile.get_ffmpeg_filters(1080, 1920)
        
        assert len(filters) == 2
        assert any("scale=" in f for f in filters)
        assert any("pad=" in f for f in filters)


class TestPlatformProfiles:
    """Test platform profile definitions and retrieval."""
    
    def test_all_profiles_exist(self):
        """Test that all expected profiles are defined."""
        profiles = get_all_profiles()
        assert len(profiles) > 0
        
        # Check for key platforms
        expected_profiles = [
            "youtube_1080p", "youtube_720p",
            "tiktok_1080x1920", "tiktok_720x1280",
            "instagram_1080x1920", "instagram_1080x1350",
            "facebook_1080x1920", "facebook_1280x720"
        ]
        
        for profile_name in expected_profiles:
            assert profile_name in profiles, f"Missing profile: {profile_name}"
    
    def test_get_profile(self):
        """Test retrieving specific profiles."""
        # Test existing profile
        profile = get_profile("youtube_1080p")
        assert profile is not None
        assert profile.platform == "youtube"
        assert profile.width == 1920
        assert profile.height == 1080
        
        # Test non-existent profile
        profile = get_profile("nonexistent")
        assert profile is None
    
    def test_get_platform_profiles(self):
        """Test retrieving all profiles for a platform."""
        youtube_profiles = get_platform_profiles("youtube")
        assert len(youtube_profiles) >= 2  # Should have 1080p and 720p
        
        for profile in youtube_profiles:
            assert profile.platform == "youtube"
            assert profile.aspect_ratio == AspectRatio.LANDSCAPE_16_9
        
        tiktok_profiles = get_platform_profiles("tiktok")
        assert len(tiktok_profiles) >= 2  # Should have 1080x1920 and 720x1280
        
        for profile in tiktok_profiles:
            assert profile.platform == "tiktok"
            assert profile.aspect_ratio == AspectRatio.VERTICAL_9_16
    
    def test_validate_profile_for_platform(self):
        """Test profile-platform validation."""
        # Valid combinations
        assert validate_profile_for_platform("youtube_1080p", "youtube") is True
        assert validate_profile_for_platform("tiktok_1080x1920", "tiktok") is True
        
        # Invalid combinations
        assert validate_profile_for_platform("youtube_1080p", "tiktok") is False
        assert validate_profile_for_platform("tiktok_1080x1920", "youtube") is False
        assert validate_profile_for_platform("nonexistent", "youtube") is False
    
    def test_youtube_profiles(self):
        """Test YouTube-specific profile settings."""
        profile = get_profile("youtube_1080p")
        assert profile.platform == "youtube"
        assert profile.width == 1920
        assert profile.height == 1080
        assert profile.aspect_ratio == AspectRatio.LANDSCAPE_16_9
        assert profile.max_duration_seconds is None  # YouTube allows long videos
        assert profile.min_duration_seconds == 30
        assert profile.video_bitrate == "8M"
        assert profile.codec == "libx264"
    
    def test_tiktok_profiles(self):
        """Test TikTok-specific profile settings."""
        profile = get_profile("tiktok_1080x1920")
        assert profile.platform == "tiktok"
        assert profile.width == 1080
        assert profile.height == 1920
        assert profile.aspect_ratio == AspectRatio.VERTICAL_9_16
        assert profile.max_duration_seconds == 180  # 3 minutes
        assert profile.min_duration_seconds == 15
        assert profile.video_bitrate == "8M"
    
    def test_instagram_profiles(self):
        """Test Instagram-specific profile settings."""
        # Test Reels profile
        reels_profile = get_profile("instagram_1080x1920")
        assert reels_profile.platform == "instagram"
        assert reels_profile.max_duration_seconds == 90  # 90 seconds for Reels
        
        # Test Stories profile
        stories_profile = get_profile("instagram_1080x1350")
        assert stories_profile.platform == "instagram"
        assert stories_profile.width == 1080
        assert stories_profile.height == 1350
        assert stories_profile.aspect_ratio == AspectRatio.VERTICAL_4_5
        assert stories_profile.max_duration_seconds == 60  # 60 seconds for Stories
    
    def test_facebook_profiles(self):
        """Test Facebook-specific profile settings."""
        # Test vertical profile
        vertical_profile = get_profile("facebook_1080x1920")
        assert vertical_profile.platform == "facebook"
        assert vertical_profile.aspect_ratio == AspectRatio.VERTICAL_9_16
        assert vertical_profile.max_duration_seconds == 240  # 4 minutes
        
        # Test landscape profile
        landscape_profile = get_profile("facebook_1280x720")
        assert landscape_profile.platform == "facebook"
        assert landscape_profile.aspect_ratio == AspectRatio.LANDSCAPE_16_9
        assert landscape_profile.width == 1280
        assert landscape_profile.height == 720


class TestMasterProfile:
    """Test master profile functionality."""
    
    def test_get_master_profile(self):
        """Test master profile creation."""
        master = get_master_profile()
        
        assert master.platform == "master"
        assert master.width == 1920
        assert master.height == 1920  # Square format
        assert master.aspect_ratio == AspectRatio.SQUARE_1_1
        assert master.video_bitrate == "20M"  # High quality
        assert master.audio_bitrate == "320k"  # High quality
        assert master.crf == 18  # Best quality
        assert master.preset == "slow"  # Best compression


class TestProfileConstraints:
    """Test platform-specific constraints."""
    
    def test_duration_constraints_by_platform(self):
        """Test that duration constraints match platform requirements."""
        # YouTube should allow long videos
        youtube = get_profile("youtube_1080p")
        assert youtube.max_duration_seconds is None
        assert youtube.min_duration_seconds >= 30
        
        # TikTok should have short max duration
        tiktok = get_profile("tiktok_1080x1920")
        assert tiktok.max_duration_seconds <= 180  # 3 minutes
        assert tiktok.min_duration_seconds >= 15
        
        # Instagram Reels should have 90 second limit
        instagram_reels = get_profile("instagram_1080x1920")
        assert instagram_reels.max_duration_seconds == 90
        
        # Instagram Stories should have 60 second limit
        instagram_stories = get_profile("instagram_1080x1350")
        assert instagram_stories.max_duration_seconds == 60
    
    def test_quality_settings_by_platform(self):
        """Test that quality settings are appropriate for each platform."""
        # All profiles should use H.264
        for profile_name, profile in get_all_profiles().items():
            assert profile.codec == "libx264", f"{profile_name} should use libx264"
            assert profile.video_bitrate.endswith("M"), f"{profile_name} should have bitrate in Mbps"
            assert profile.audio_bitrate.endswith("k"), f"{profile_name} should have audio bitrate in kbps"
    
    def test_aspect_ratio_consistency(self):
        """Test that aspect ratios match dimensions."""
        for profile_name, profile in get_all_profiles().items():
            expected_ratio = profile.width / profile.height
            
            if profile.aspect_ratio == AspectRatio.LANDSCAPE_16_9:
                assert abs(expected_ratio - 16/9) < 0.01, f"{profile_name} aspect ratio mismatch"
            elif profile.aspect_ratio == AspectRatio.VERTICAL_9_16:
                assert abs(expected_ratio - 9/16) < 0.01, f"{profile_name} aspect ratio mismatch"
            elif profile.aspect_ratio == AspectRatio.SQUARE_1_1:
                assert abs(expected_ratio - 1.0) < 0.01, f"{profile_name} aspect ratio mismatch"
            elif profile.aspect_ratio == AspectRatio.VERTICAL_4_5:
                assert abs(expected_ratio - 4/5) < 0.01, f"{profile_name} aspect ratio mismatch"


if __name__ == "__main__":
    pytest.main([__file__])