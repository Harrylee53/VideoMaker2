#!/usr/bin/env python3
"""
Integration test for background cache with the video creation pipeline.
Tests the actual cache integration with mocked file operations.
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock, mock_open

from video_creation.background import chop_background
from utils.background_cache import get_cache_manager, reset_cache_manager


class TestBackgroundCacheIntegration(unittest.TestCase):
    """Integration tests for background cache with video creation."""
    
    def setUp(self):
        """Set up test environment."""
        self.test_dir = Path(tempfile.mkdtemp())
        self.cache_dir = self.test_dir / "cache"
        self.temp_dir = self.test_dir / "temp" / "test_reddit_id"
        self.backgrounds_dir = self.test_dir / "assets" / "backgrounds"
        self.video_dir = self.backgrounds_dir / "video"
        self.audio_dir = self.backgrounds_dir / "audio"
        
        # Create directory structure
        self.cache_dir.mkdir(parents=True)
        self.temp_dir.mkdir(parents=True)
        self.video_dir.mkdir(parents=True)
        self.audio_dir.mkdir(parents=True)
        
        # Create test background files
        self.test_video = self.video_dir / "test-credit-video.mp4"
        self.test_audio = self.audio_dir / "test-credit-audio.mp3"
        
        # Create dummy files (larger to simulate real files)
        self.test_video.write_bytes(b"fake video content" * 10000)  # ~160KB
        self.test_audio.write_bytes(b"fake audio content" * 10000)  # ~160KB
        
        # Mock settings
        self.mock_settings = {
            "settings": {
                "background": {
                    "cache": {
                        "enabled": True,
                        "directory": str(self.cache_dir),
                        "max_entries": 10
                    },
                    "background_audio_volume": 0.15
                },
                "tts": {
                    "no_emojis": False
                }
            }
        }
        
        # Mock background config
        self.mock_background_config = {
            "video": ("http://example.com/video", "video.mp4", "test-credit", "center"),
            "audio": ("http://example.com/audio", "audio.mp3", "test-credit")
        }
        
        # Mock reddit object
        self.mock_reddit_object = {
            "thread_id": "test_reddit_id"
        }
        
        reset_cache_manager()
    
    def tearDown(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)
        reset_cache_manager()
    
    @patch('utils.background_cache.settings')
    @patch('video_creation.background.settings')
    @patch('video_creation.background.validate_video_integrity')
    @patch('video_creation.background.AudioFileClip')
    @patch('video_creation.background.VideoFileClip')
    @patch('video_creation.background.ffmpeg_extract_subclip')
    def test_cache_miss_scenario(self, mock_ffmpeg, mock_video_clip_class, 
                                mock_audio_clip_class, mock_validate, mock_bg_settings, mock_cache_settings):
        """Test cache miss - files are generated and cached."""
        mock_cache_settings.config = self.mock_settings
        mock_bg_settings.config = self.mock_settings
        mock_validate.return_value = True
        
        # Mock audio clip
        mock_audio_clip = MagicMock()
        mock_audio_clip.duration = 100.0
        mock_audio_clip.subclip.return_value = MagicMock()
        mock_audio_clip_class.return_value = mock_audio_clip
        
        # Mock video clip
        mock_video_clip = MagicMock()
        mock_video_clip.duration = 100.0
        mock_video_clip_class.return_value = mock_video_clip
        
        # Mock FFmpeg extraction
        mock_ffmpeg.return_value = None
        
        # First call - should be cache miss
        result = chop_background(self.mock_background_config, 30, self.mock_reddit_object)
        
        # Verify FFmpeg was called (cache miss)
        mock_ffmpeg.assert_called()
        
        # Verify cache now has entry
        cache_manager = get_cache_manager()
        self.assertEqual(len(cache_manager._metadata), 1)
        
        # Verify result
        self.assertEqual(result, "test-credit")
    
    @patch('utils.background_cache.settings')
    @patch('video_creation.background.settings')
    @patch('video_creation.background.validate_video_integrity')
    @patch('video_creation.background.AudioFileClip')
    @patch('video_creation.background.VideoFileClip')
    @patch('video_creation.background.ffmpeg_extract_subclip')
    def test_cache_hit_scenario(self, mock_ffmpeg, mock_video_clip_class, 
                               mock_audio_clip_class, mock_validate, mock_bg_settings, mock_cache_settings):
        """Test cache hit - files are copied from cache."""
        mock_cache_settings.config = self.mock_settings
        mock_bg_settings.config = self.mock_settings
        mock_validate.return_value = True
        
        # Mock audio clip for timing calculation
        mock_audio_clip = MagicMock()
        mock_audio_clip.duration = 100.0
        mock_audio_clip_class.return_value = mock_audio_clip
        
        # Mock video clip for timing calculation
        mock_video_clip = MagicMock()
        mock_video_clip.duration = 100.0
        mock_video_clip_class.return_value = mock_video_clip
        
        # Pre-populate cache with a segment
        cache_manager = get_cache_manager()
        cached_audio = self.test_dir / "cached_audio.mp3"
        cached_video = self.test_dir / "cached_video.mp4"
        
        cached_audio.write_bytes(b"cached audio content")
        cached_video.write_bytes(b"cached video content")
        
        cache_manager.cache_segment(
            str(self.test_video), 10.0, 40.0,
            str(cached_audio), str(cached_video)
        )
        
        # Mock timing functions to return matching values
        with patch('video_creation.background.get_start_and_end_times') as mock_timing:
            mock_timing.side_effect = [(10.0, 40.0), (10.0, 40.0)]  # audio, video timing
            
            # Call chop_background - should be cache hit
            result = chop_background(self.mock_background_config, 30, self.mock_reddit_object)
            
            # Verify FFmpeg was NOT called (cache hit)
            mock_ffmpeg.assert_not_called()
            
            # Verify files were copied to temp directory
            temp_audio = self.temp_dir / "background.mp3"
            temp_video = self.temp_dir / "background.mp4"
            
            self.assertTrue(temp_audio.exists())
            self.assertTrue(temp_video.exists())
            
            # Verify content matches cached content
            self.assertEqual(temp_audio.read_bytes(), b"cached audio content")
            self.assertEqual(temp_video.read_bytes(), b"cached video content")
            
            # Verify result
            self.assertEqual(result, "test-credit")
    
    @patch('utils.background_cache.settings')
    @patch('video_creation.background.settings')
    @patch('video_creation.background.validate_video_integrity')
    @patch('video_creation.background.AudioFileClip')
    @patch('video_creation.background.VideoFileClip')
    @patch('video_creation.background.ffmpeg_extract_subclip')
    def test_cache_disabled_scenario(self, mock_ffmpeg, mock_video_clip_class, 
                                   mock_audio_clip_class, mock_validate, mock_bg_settings, mock_cache_settings):
        """Test behavior when cache is disabled."""
        self.mock_settings["settings"]["background"]["cache"]["enabled"] = False
        mock_cache_settings.config = self.mock_settings
        mock_bg_settings.config = self.mock_settings
        mock_validate.return_value = True
        
        # Mock audio clip
        mock_audio_clip = MagicMock()
        mock_audio_clip.duration = 100.0
        mock_audio_clip.subclip.return_value = MagicMock()
        mock_audio_clip_class.return_value = mock_audio_clip
        
        # Mock video clip
        mock_video_clip = MagicMock()
        mock_video_clip.duration = 100.0
        mock_video_clip_class.return_value = mock_video_clip
        
        # Mock FFmpeg extraction
        mock_ffmpeg.return_value = None
        
        # Call with cache disabled
        result = chop_background(self.mock_background_config, 30, self.mock_reddit_object)
        
        # Verify FFmpeg was called (no cache)
        mock_ffmpeg.assert_called()
        
        # Verify no cache entries were created
        cache_manager = get_cache_manager()
        self.assertEqual(len(cache_manager._metadata), 0)
        
        # Verify result
        self.assertEqual(result, "test-credit")
    
    @patch('utils.background_cache.settings')
    @patch('video_creation.background.settings')
    @patch('video_creation.background.validate_video_integrity')
    @patch('video_creation.background.AudioFileClip')
    @patch('video_creation.background.VideoFileClip')
    @patch('video_creation.background.ffmpeg_extract_subclip')
    def test_cache_invalidation_integration(self, mock_ffmpeg, mock_video_clip_class, 
                                          mock_audio_clip_class, mock_validate, mock_bg_settings, mock_cache_settings):
        """Test cache invalidation when source file changes."""
        mock_cache_settings.config = self.mock_settings
        mock_bg_settings.config = self.mock_settings
        mock_validate.return_value = True
        
        # Mock audio clip for timing calculation
        mock_audio_clip = MagicMock()
        mock_audio_clip.duration = 100.0
        mock_audio_clip_class.return_value = mock_audio_clip
        
        # Mock video clip for timing calculation
        mock_video_clip = MagicMock()
        mock_video_clip.duration = 100.0
        mock_video_clip_class.return_value = mock_video_clip
        
        # Pre-populate cache
        cache_manager = get_cache_manager()
        cached_audio = self.test_dir / "cached_audio.mp3"
        cached_video = self.test_dir / "cached_video.mp4"
        
        cached_audio.write_bytes(b"cached audio content")
        cached_video.write_bytes(b"cached video content")
        
        cache_manager.cache_segment(
            str(self.test_video), 10.0, 40.0,
            str(cached_audio), str(cached_video)
        )
        
        # Verify cache has entry
        self.assertEqual(len(cache_manager._metadata), 1)
        
        # Modify source file
        import time
        time.sleep(0.1)
        self.test_video.write_bytes(b"modified video content" * 10000)
        
        # Mock timing functions
        with patch('video_creation.background.get_start_and_end_times') as mock_timing:
            mock_timing.side_effect = [(10.0, 40.0), (10.0, 40.0)]
            
            # Call chop_background - should be cache miss due to invalidation
            result = chop_background(self.mock_background_config, 30, self.mock_reddit_object)
            
            # Verify FFmpeg was called (cache invalidated)
            mock_ffmpeg.assert_called()
            
            # Verify cache entry was removed
            self.assertEqual(len(cache_manager._metadata), 0)
            
            # Verify result
            self.assertEqual(result, "test-credit")


if __name__ == "__main__":
    unittest.main()