"""
Platform-aware video rendering profiles.

This module defines canonical requirements for different social media platforms
including resolution, aspect ratio, codec settings, bitrate, FPS, and duration constraints.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from enum import Enum


class AspectRatio(str, Enum):
    """Standard aspect ratios for video platforms."""
    LANDSCAPE_16_9 = "16:9"
    VERTICAL_9_16 = "9:16"
    VERTICAL_4_5 = "4:5"
    SQUARE_1_1 = "1:1"


@dataclass
class VideoProfile:
    """Video rendering profile for a specific platform."""
    
    # Basic specs
    name: str
    platform: str
    width: int
    height: int
    fps: int = 30
    
    # Quality settings
    codec: str = "libx264"
    video_bitrate: str = "8M"
    audio_bitrate: str = "192k"
    crf: Optional[int] = None  # Constant Rate Factor for quality
    
    # Platform constraints
    max_duration_seconds: Optional[int] = None
    min_duration_seconds: Optional[int] = None
    
    # Processing settings
    preset: str = "medium"
    threads: Optional[int] = None
    pixel_format: str = "yuv420p"
    
    # Metadata
    aspect_ratio: AspectRatio = AspectRatio.VERTICAL_9_16
    description: str = ""
    
    def __post_init__(self):
        """Validate and compute derived values."""
        # Calculate aspect ratio from dimensions if not explicitly set
        if self.aspect_ratio == AspectRatio.VERTICAL_9_16:
            expected_ratio = 9/16
        elif self.aspect_ratio == AspectRatio.LANDSCAPE_16_9:
            expected_ratio = 16/9
        elif self.aspect_ratio == AspectRatio.SQUARE_1_1:
            expected_ratio = 1.0
        elif self.aspect_ratio == AspectRatio.VERTICAL_4_5:
            expected_ratio = 4/5
        else:
            expected_ratio = self.width / self.height
            
        actual_ratio = self.width / self.height
        if abs(actual_ratio - expected_ratio) > 0.01:
            # Update aspect ratio based on actual dimensions
            if abs(actual_ratio - 16/9) < 0.01:
                self.aspect_ratio = AspectRatio.LANDSCAPE_16_9
            elif abs(actual_ratio - 9/16) < 0.01:
                self.aspect_ratio = AspectRatio.VERTICAL_9_16
            elif abs(actual_ratio - 1.0) < 0.01:
                self.aspect_ratio = AspectRatio.SQUARE_1_1
            elif abs(actual_ratio - 4/5) < 0.01:
                self.aspect_ratio = AspectRatio.VERTICAL_4_5
    
    @property
    def resolution_string(self) -> str:
        """Get resolution as 'WxH' string."""
        return f"{self.width}x{self.height}"
    
    @property
    def aspect_ratio_string(self) -> str:
        """Get aspect ratio as string."""
        return self.aspect_ratio.value
    
    def validate_duration(self, duration_seconds: float) -> Tuple[bool, str]:
        """
        Validate if duration meets platform constraints.
        
        Args:
            duration_seconds: Video duration in seconds
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if self.max_duration_seconds and duration_seconds > self.max_duration_seconds:
            return False, f"Duration {duration_seconds:.1f}s exceeds maximum {self.max_duration_seconds}s for {self.platform}"
        
        if self.min_duration_seconds and duration_seconds < self.min_duration_seconds:
            return False, f"Duration {duration_seconds:.1f}s is below minimum {self.min_duration_seconds}s for {self.platform}"
        
        return True, ""
    
    def get_ffmpeg_filters(self, source_width: int, source_height: int) -> List[str]:
        """
        Get ffmpeg filter chain to convert source to this profile.
        
        Args:
            source_width: Source video width
            source_height: Source video height
            
        Returns:
            List of ffmpeg filter strings
        """
        filters = []
        
        # Calculate scaling and padding
        source_ratio = source_width / source_height
        target_ratio = self.width / self.height
        
        if abs(source_ratio - target_ratio) < 0.01:
            # Same aspect ratio, just scale
            filters.append(f"scale={self.width}:{self.height}")
        else:
            # Different aspect ratio, scale and pad/crop
            if source_ratio > target_ratio:
                # Source is wider, scale to target height and pad sides
                scale_width = int(self.height * source_ratio)
                filters.append(f"scale={scale_width}:{self.height}")
                pad_width = (self.width - scale_width) // 2
                filters.append(f"pad={self.width}:{self.height}:{pad_width}:0")
            else:
                # Source is taller, scale to target width and pad top/bottom
                scale_height = int(self.width / source_ratio)
                filters.append(f"scale={self.width}:{scale_height}")
                pad_height = (self.height - scale_height) // 2
                filters.append(f"pad={self.width}:{self.height}:0:{pad_height}")
        
        return filters


# Platform profile definitions
PLATFORM_PROFILES: Dict[str, VideoProfile] = {
    "youtube_1080p": VideoProfile(
        name="YouTube 1080p",
        platform="youtube",
        width=1920,
        height=1080,
        fps=30,
        codec="libx264",
        video_bitrate="8M",
        audio_bitrate="192k",
        crf=23,
        max_duration_seconds=None,  # YouTube allows long videos
        min_duration_seconds=30,
        preset="medium",
        aspect_ratio=AspectRatio.LANDSCAPE_16_9,
        description="Standard YouTube 1080p landscape video"
    ),
    
    "youtube_720p": VideoProfile(
        name="YouTube 720p",
        platform="youtube",
        width=1280,
        height=720,
        fps=30,
        codec="libx264",
        video_bitrate="5M",
        audio_bitrate="128k",
        crf=25,
        max_duration_seconds=None,
        min_duration_seconds=30,
        preset="medium",
        aspect_ratio=AspectRatio.LANDSCAPE_16_9,
        description="YouTube 720p for faster uploads"
    ),
    
    "tiktok_1080x1920": VideoProfile(
        name="TikTok 1080x1920",
        platform="tiktok",
        width=1080,
        height=1920,
        fps=30,
        codec="libx264",
        video_bitrate="8M",
        audio_bitrate="192k",
        crf=23,
        max_duration_seconds=180,  # 3 minutes
        min_duration_seconds=15,
        preset="medium",
        aspect_ratio=AspectRatio.VERTICAL_9_16,
        description="TikTok vertical 1080x1920 video"
    ),
    
    "tiktok_720x1280": VideoProfile(
        name="TikTok 720x1280",
        platform="tiktok",
        width=720,
        height=1280,
        fps=30,
        codec="libx264",
        video_bitrate="5M",
        audio_bitrate="128k",
        crf=25,
        max_duration_seconds=180,
        min_duration_seconds=15,
        preset="medium",
        aspect_ratio=AspectRatio.VERTICAL_9_16,
        description="TikTok vertical 720x1280 for smaller file size"
    ),
    
    "instagram_1080x1920": VideoProfile(
        name="Instagram Reel 1080x1920",
        platform="instagram",
        width=1080,
        height=1920,
        fps=30,
        codec="libx264",
        video_bitrate="8M",
        audio_bitrate="192k",
        crf=23,
        max_duration_seconds=90,  # Instagram Reels: 90 seconds max
        min_duration_seconds=15,
        preset="medium",
        aspect_ratio=AspectRatio.VERTICAL_9_16,
        description="Instagram Reel vertical 1080x1920 video"
    ),
    
    "instagram_1080x1350": VideoProfile(
        name="Instagram Story 1080x1350",
        platform="instagram",
        width=1080,
        height=1350,
        fps=30,
        codec="libx264",
        video_bitrate="6M",
        audio_bitrate="192k",
        crf=23,
        max_duration_seconds=60,  # Instagram Stories: 60 seconds max
        min_duration_seconds=15,
        preset="medium",
        aspect_ratio=AspectRatio.VERTICAL_4_5,
        description="Instagram Story 1080x1350 video"
    ),
    
    "facebook_1080x1920": VideoProfile(
        name="Facebook Vertical 1080x1920",
        platform="facebook",
        width=1080,
        height=1920,
        fps=30,
        codec="libx264",
        video_bitrate="8M",
        audio_bitrate="192k",
        crf=23,
        max_duration_seconds=240,  # Facebook allows longer videos
        min_duration_seconds=15,
        preset="medium",
        aspect_ratio=AspectRatio.VERTICAL_9_16,
        description="Facebook vertical 1080x1920 video"
    ),
    
    "facebook_1280x720": VideoProfile(
        name="Facebook Landscape 1280x720",
        platform="facebook",
        width=1280,
        height=720,
        fps=30,
        codec="libx264",
        video_bitrate="6M",
        audio_bitrate="192k",
        crf=23,
        max_duration_seconds=240,
        min_duration_seconds=15,
        preset="medium",
        aspect_ratio=AspectRatio.LANDSCAPE_16_9,
        description="Facebook landscape 1280x720 video"
    ),
}


def get_profile(profile_name: str) -> Optional[VideoProfile]:
    """
    Get a video profile by name.
    
    Args:
        profile_name: Name of the profile (e.g., 'tiktok_1080x1920')
        
    Returns:
        VideoProfile instance or None if not found
    """
    return PLATFORM_PROFILES.get(profile_name)


def get_platform_profiles(platform: str) -> List[VideoProfile]:
    """
    Get all profiles for a specific platform.
    
    Args:
        platform: Platform name (youtube, tiktok, instagram, facebook)
        
    Returns:
        List of VideoProfile instances for the platform
    """
    return [profile for profile in PLATFORM_PROFILES.values() if profile.platform == platform]


def get_all_profiles() -> Dict[str, VideoProfile]:
    """Get all available platform profiles."""
    return PLATFORM_PROFILES.copy()


def validate_profile_for_platform(profile_name: str, platform: str) -> bool:
    """
    Check if a profile is valid for a specific platform.
    
    Args:
        profile_name: Name of the profile to check
        platform: Platform name to validate against
        
    Returns:
        True if profile is valid for the platform
    """
    profile = get_profile(profile_name)
    return profile is not None and profile.platform == platform


def get_master_profile() -> VideoProfile:
    """
    Get the master rendering profile for highest quality.
    
    This profile is used for rendering the master timeline before
    creating platform-specific variants.
    
    Returns:
        VideoProfile optimized for master rendering
    """
    return VideoProfile(
        name="Master Timeline",
        platform="master",
        width=1920,
        height=1920,  # Square to accommodate all aspect ratios
        fps=30,
        codec="libx264",
        video_bitrate="20M",  # High quality for master
        audio_bitrate="320k",  # High quality audio
        crf=18,  # Best quality
        preset="slow",  # Best compression
        aspect_ratio=AspectRatio.SQUARE_1_1,
        description="Master timeline for platform-specific encoding"
    )
