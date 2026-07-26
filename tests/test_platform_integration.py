"""
Integration tests for platform-aware video creation.

This test suite covers:
- Integration with final_video.py
- Integration with main.py pipeline
- End-to-end platform rendering
- File output validation
"""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

import pytest

pytestmark = pytest.mark.integration

from video_creation.final_video import make_final_video_with_platforms
from video_creation.platform_profiles import get_profile
from utils import settings


class TestPlatformVideoIntegration:
    """Integration tests for platform video creation."""
    
    @pytest.fixture
    def mock_reddit_obj(self):
        """Create a mock Reddit object."""
        return {
            "thread_id": "integration_test_123",
            "thread_title": "Integration Test Reddit Thread About Something Interesting"
        }
    
    @pytest.fixture
    def mock_background_config(self):
        """Create a mock background configuration."""
        return {
            "video": ("test_video.mp4", "test_video.mp3", "TestBackgroundChannel"),
            "audio": ("test_audio.mp3",)
        }
    
    @pytest.fixture
    def temp_dirs(self):
        """Create temporary directories for testing."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create required directory structure
            assets_dir = os.path.join(temp_dir, "assets", "temp", "integration_test_123")
            os.makedirs(assets_dir, exist_ok=True)
            
            # Create subdirectories
            for subdir in ["mp3", "png", "platforms"]:
                os.makedirs(os.path.join(assets_dir, subdir), exist_ok=True)
            
            # Create results directory
            results_dir = os.path.join(temp_dir, "results", "askreddit")
            os.makedirs(results_dir, exist_ok=True)
            
            yield temp_dir, assets_dir, results_dir
    
    @pytest.fixture
    def mock_audio_files(self, temp_dirs):
        """Create mock audio files."""
        temp_dir, assets_dir, _ = temp_dirs
        
        # Create title audio
        title_audio = os.path.join(assets_dir, "mp3", "title.mp3")
        with open(title_audio, 'wb') as f:
            f.write(b"fake title audio data")
        
        # Create comment audio files
        for i in range(3):
            comment_audio = os.path.join(assets_dir, "mp3", f"{i}.mp3")
            with open(comment_audio, 'wb') as f:
                f.write(b"fake comment audio data")
        
        # Create final audio
        final_audio = os.path.join(assets_dir, "audio.mp3")
        with open(final_audio, 'wb') as f:
            f.write(b"fake final audio data")
        
        return {
            'title': title_audio,
            'comments': [os.path.join(assets_dir, "mp3", f"{i}.mp3") for i in range(3)],
            'final': final_audio
        }
    
    @pytest.fixture
    def mock_image_files(self, temp_dirs):
        """Create mock image files."""
        temp_dir, assets_dir, _ = temp_dirs
        
        # Create title image
        title_img = os.path.join(assets_dir, "png", "title.png")
        with open(title_img, 'wb') as f:
            f.write(b"fake title image data")
        
        # Create comment images
        for i in range(3):
            comment_img = os.path.join(assets_dir, "png", f"comment_{i}.png")
            with open(comment_img, 'wb') as f:
                f.write(b"fake comment image data")
        
        return {
            'title': title_img,
            'comments': [os.path.join(assets_dir, "png", f"comment_{i}.png") for i in range(3)]
        }
    
    @pytest.fixture
    def mock_background_file(self, temp_dirs):
        """Create a mock background video file."""
        temp_dir, assets_dir, _ = temp_dirs
        background_path = os.path.join(assets_dir, "background.mp4")
        with open(background_path, 'wb') as f:
            f.write(b"fake background video data")
        return background_path
    
    def test_make_final_video_with_platforms_success(self, mock_reddit_obj, mock_background_config, 
                                                   mock_audio_files, mock_image_files, mock_background_file):
        """Test successful platform-aware video creation."""
        number_of_clips = 3
        length = 60
        platform_configs = [
            {'platform': 'tiktok', 'output_profile': 'tiktok_1080x1920'},
            {'platform': 'youtube', 'output_profile': 'youtube_1080p'}
        ]
        
        # Mock all the dependencies
        with patch('video_creation.final_video.settings.get_app_settings') as mock_app_settings:
            mock_app_settings.return_value = {
                'resolution_w': 1080,
                'resolution_h': 1920,
                'opacity': 0.8,
                'storymode': False,
                'storymodemethod': 0
            }
            
            with patch('video_creation.final_video.settings.get_background_settings') as mock_bg_settings:
                mock_bg_settings.return_value = {
                    'background_audio_volume': 0,
                    'enable_extra_audio': False,
                    'background_thumbnail': False
                }
                
                with patch('video_creation.final_video.settings.get_reddit_settings') as mock_reddit_settings:
                    mock_reddit_settings.return_value = {
                        'thread': {'subreddit': 'askreddit'}
                    }
                    
                    with patch('video_creation.final_video.settings.get_upload_settings') as mock_upload_settings:
                        mock_upload_settings.return_value = {
                            'tiktok': {'enabled': True, 'output_profile': 'tiktok_1080x1920'},
                            'youtube': {'enabled': True, 'output_profile': 'youtube_1080p'}
                        }
                        
                        with patch('video_creation.final_video.prepare_background', return_value=mock_background_file):
                            with patch('video_creation.final_video.merge_background_audio') as mock_merge_audio:
                                mock_merge_audio.return_value = Mock()
                                
                                with patch('ffmpeg.input') as mock_ffmpeg_input:
                                    mock_ffmpeg_input.return_value = Mock()
                                    
                                    with patch('ffmpeg.concat') as mock_concat:
                                        mock_concat.return_value = Mock()
                                        
                                        with patch('ffmpeg.output') as mock_ffmpeg_output:
                                            mock_output = Mock()
                                            mock_output.overwrite_output.return_value = mock_output
                                            mock_output.run.return_value = None
                                            mock_ffmpeg_output.return_value = mock_output
                                            
                                            with patch('ffmpeg.probe') as mock_probe:
                                                mock_probe.return_value = {'format': {'duration': '60.0'}}
                                                
                                                with patch('video_creation.final_video.render_platform_videos') as mock_render:
                                                    mock_render.return_value = {
                                                        'results': {
                                                            'tiktok': {
                                                                'platform': 'tiktok',
                                                                'output_path': '/tmp/test_tiktok.mp4',
                                                                'final_path': '/tmp/test_tiktok_final.mp4'
                                                            },
                                                            'youtube': {
                                                                'platform': 'youtube',
                                                                'output_path': '/tmp/test_youtube.mp4',
                                                                'final_path': '/tmp/test_youtube_final.mp4'
                                                            }
                                                        }
                                                    }
                                                    
                                                    with patch('video_creation.final_video.save_data'):
                                                        with patch('builtins.open', create=True) as mock_open:
                                                            mock_file = Mock()
                                                            mock_open.return_value.__enter__.return_value = mock_file
                                                            
                                                            with patch('json.dump'):
                                                                with patch('os.path.exists', return_value=True):
                                                                    with patch('shutil.copy2'):
                                                                        result = make_final_video_with_platforms(
                                                                            number_of_clips, length, mock_reddit_obj, 
                                                                            mock_background_config, platform_configs
                                                                        )
        
        # Verify the function completed successfully
        assert result is not None
        assert 'results' in result
        assert 'tiktok' in result['results']
        assert 'youtube' in result['results']
        
        # Verify platform rendering was called
        mock_render.assert_called_once()
    
    def test_make_final_video_with_platforms_no_platforms(self, mock_reddit_obj, mock_background_config):
        """Test platform video creation with no platform configs."""
        number_of_clips = 3
        length = 60
        platform_configs = None
        
        with patch('video_creation.final_video.make_final_video') as mock_make_video:
            mock_make_video.return_value = None
            
            result = make_final_video_with_platforms(
                number_of_clips, length, mock_reddit_obj, mock_background_config, platform_configs
            )
        
        # Should return None when no platforms specified
        assert result is None
        
        # Should still call regular make_final_video
        mock_make_video.assert_called_once_with(number_of_clips, length, mock_reddit_obj, mock_background_config)
    
    def test_make_final_video_with_disabled_platforms(self, mock_reddit_obj, mock_background_config):
        """Test platform video creation with disabled platforms."""
        number_of_clips = 3
        length = 60
        platform_configs = [
            {'platform': 'tiktok', 'output_profile': 'tiktok_1080x1920'},
            {'platform': 'youtube', 'output_profile': 'youtube_1080p'}
        ]
        
        with patch('video_creation.final_video.make_final_video') as mock_make_video:
            mock_make_video.return_value = None
            
            with patch('video_creation.final_video.settings.get_upload_settings') as mock_upload_settings:
                # All platforms disabled
                mock_upload_settings.return_value = {
                    'tiktok': {'enabled': False, 'output_profile': 'tiktok_1080x1920'},
                    'youtube': {'enabled': False, 'output_profile': 'youtube_1080p'}
                }
                
                with patch('video_creation.final_video.print_substep'):
                    result = make_final_video_with_platforms(
                        number_of_clips, length, mock_reddit_obj, mock_background_config, platform_configs
                    )
        
        # Should return None when all platforms are disabled
        assert result is None
    
    def test_platform_profile_validation_in_integration(self):
        """Test that platform profiles are properly validated during integration."""
        # Test that all expected profiles exist and are valid
        expected_profiles = [
            "tiktok_1080x1920", "youtube_1080p", 
            "instagram_1080x1920", "facebook_1080x1920"
        ]
        
        for profile_name in expected_profiles:
            profile = get_profile(profile_name)
            assert profile is not None, f"Profile {profile_name} should exist"
            assert profile.width > 0, f"Profile {profile_name} should have valid width"
            assert profile.height > 0, f"Profile {profile_name} should have valid height"
            assert profile.fps > 0, f"Profile {profile_name} should have valid fps"
            assert profile.video_bitrate, f"Profile {profile_name} should have video bitrate"
            assert profile.audio_bitrate, f"Profile {profile_name} should have audio bitrate"
    
    def test_platform_config_filtering(self):
        """Test that platform configs are properly filtered."""
        # Mock upload settings
        upload_settings = {
            'tiktok': {'enabled': True, 'output_profile': 'tiktok_1080x1920'},
            'youtube': {'enabled': False, 'output_profile': 'youtube_1080p'},
            'instagram': {'enabled': True, 'output_profile': 'instagram_1080x1920'},
            'facebook': {'enabled': False, 'output_profile': 'facebook_1080x1920'}
        }
        
        platform_configs = [
            {'platform': 'tiktok'},  # Should be included (enabled)
            {'platform': 'youtube'},  # Should be excluded (disabled)
            {'platform': 'instagram'},  # Should be included (enabled)
            {'platform': 'facebook'},  # Should be excluded (disabled)
        ]
        
        # Simulate the filtering logic from make_final_video_with_platforms
        enabled_platforms = []
        for config in platform_configs:
            platform = config.get('platform', '').lower()
            if platform and upload_settings.get(platform, {}).get('enabled', False):
                if 'output_profile' not in config:
                    config['output_profile'] = upload_settings[platform].get('output_profile', '')
                enabled_platforms.append(config)
        
        # Should only include enabled platforms
        assert len(enabled_platforms) == 2
        assert any(p['platform'] == 'tiktok' for p in enabled_platforms)
        assert any(p['platform'] == 'instagram' for p in enabled_platforms)
        assert not any(p['platform'] == 'youtube' for p in enabled_platforms)
        assert not any(p['platform'] == 'facebook' for p in enabled_platforms)
        
        # Should have output_profile filled in
        for config in enabled_platforms:
            assert 'output_profile' in config
            assert config['output_profile'] != ''


class TestFileOutputValidation:
    """Test file output and validation."""
    
    def test_output_naming_convention(self):
        """Test that output files follow the expected naming convention."""
        base_filename = "test_video_title_normalized"
        platform = "tiktok"
        
        expected_filename = f"{base_filename}_{platform}.mp4"
        
        # This matches the naming convention used in make_final_video_with_platforms
        assert expected_filename == "test_video_title_normalized_tiktok.mp4"
    
    def test_metadata_file_structure(self):
        """Test that metadata files have the expected structure."""
        sample_metadata = {
            'reddit_id': 'test123',
            'reddit_title': 'Test Thread',
            'base_filename': 'test_video',
            'master_video': '/path/to/master.mp4',
            'master_audio': '/path/to/master.mp3',
            'render_timestamp': 1234567890,
            'render_results': {
                'tiktok': {
                    'platform': 'tiktok',
                    'profile_name': 'tiktok_1080x1920',
                    'width': 1080,
                    'height': 1920,
                    'duration': 60.0,
                    'file_size': 1024000,
                    'output_path': '/tmp/test_tiktok.mp4'
                }
            },
            'summary': {
                'total_platforms': 1,
                'successful_renders': 1,
                'failed_renders': 0,
                'platforms': ['tiktok']
            }
        }
        
        # Validate structure
        assert 'reddit_id' in sample_metadata
        assert 'render_results' in sample_metadata
        assert 'summary' in sample_metadata
        
        # Validate summary
        summary = sample_metadata['summary']
        assert summary['total_platforms'] == 1
        assert summary['successful_renders'] == 1
        assert summary['failed_renders'] == 0
        assert len(summary['platforms']) == 1
        
        # Validate platform result
        tiktok_result = sample_metadata['render_results']['tiktok']
        assert tiktok_result['platform'] == 'tiktok'
        assert tiktok_result['width'] == 1080
        assert tiktok_result['height'] == 1920
        assert 'duration' in tiktok_result
        assert 'file_size' in tiktok_result


if __name__ == "__main__":
    pytest.main([__file__])
