"""
Tests for platform renderer functionality.

This test suite covers:
- Platform renderer initialization
- Platform variant rendering
- Metadata generation
- Error handling
- File cleanup
"""

import json
import os
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

import pytest
import ffmpeg

from video_creation.platform_renderer import PlatformRenderer, render_platform_videos
from video_creation.platform_profiles import get_profile, get_master_profile


class TestPlatformRenderer:
    """Test PlatformRenderer class."""
    
    @pytest.fixture(autouse=True)
    def mock_settings_config(self):
        """Mock settings.config to avoid type errors in tests."""
        with patch('video_creation.platform_renderer.settings.config', {
            "settings": {
                "tts": {"no_emojis": False}
            }
        }):
            yield
    
    """Test the PlatformRenderer class."""
    
    @pytest.fixture
    def mock_reddit_obj(self):
        """Create a mock Reddit object."""
        return {
            "thread_id": "test123",
            "thread_title": "Test Reddit Thread"
        }
    
    @pytest.fixture
    def mock_master_video(self):
        """Create a mock master video file."""
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
            # Write some dummy data
            f.write(b"fake video data")
            return f.name
    
    @pytest.fixture
    def mock_master_audio(self):
        """Create a mock master audio file."""
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            # Write some dummy data
            f.write(b"fake audio data")
            return f.name
    
    @pytest.fixture
    def platform_renderer(self, mock_master_video, mock_master_audio, mock_reddit_obj):
        """Create a PlatformRenderer instance for testing."""
        renderer = PlatformRenderer(mock_master_video, mock_master_audio, mock_reddit_obj)
        return renderer
    
    def test_renderer_initialization(self, platform_renderer, mock_reddit_obj):
        """Test PlatformRenderer initialization."""
        assert platform_renderer.reddit_obj == mock_reddit_obj
        assert platform_renderer.reddit_id == "test123"
        assert "platforms" in platform_renderer.output_directory
        assert os.path.exists(platform_renderer.output_directory)
    
    def test_get_master_metadata(self, platform_renderer):
        """Test getting master video metadata."""
        # Mock ffmpeg.probe
        mock_metadata = {
            'streams': [
                {
                    'codec_type': 'video',
                    'width': 1920,
                    'height': 1920
                }
            ],
            'format': {
                'duration': '120.5'
            }
        }
        
        with patch('ffmpeg.probe', return_value=mock_metadata):
            metadata = platform_renderer.get_master_metadata()
            
            assert metadata == mock_metadata
            assert platform_renderer._master_metadata == mock_metadata
    
    def test_render_platform_variant_success(self, platform_renderer):
        """Test successful platform variant rendering."""
        profile_name = "tiktok_1080x1920"
        base_filename = "test_video"
        
        # Mock dependencies
        mock_metadata = {
            'streams': [
                {
                    'codec_type': 'video',
                    'width': 1920,
                    'height': 1920
                },
                {
                    'codec_type': 'audio'
                }
            ],
            'format': {
                'duration': '60.0'
            }
        }
        
        mock_output_metadata = {
            'format': {
                'duration': '60.0'
            }
        }
        
        with patch('ffmpeg.probe') as mock_probe:
            mock_probe.side_effect = [mock_metadata, mock_output_metadata]
            
            with patch('ffmpeg.run') as mock_run:
                with patch('os.path.exists', return_value=True):
                    with patch('os.path.getsize', return_value=1024000):
                        output_path, metadata = platform_renderer.render_platform_variant(
                            profile_name, base_filename
                        )
        
        # Verify results
        profile = get_profile(profile_name)
        expected_filename = f"{base_filename}_{profile_name}.mp4"
        assert expected_filename in output_path
        
        assert metadata['profile_name'] == profile_name
        assert metadata['platform'] == profile.platform
        assert metadata['width'] == profile.width
        assert metadata['height'] == profile.height
        assert metadata['duration'] == 60.0
        assert metadata['file_size'] == 1024000
        assert 'render_time' in metadata
        assert metadata['validation']['duration_valid'] is True
    
    def test_render_platform_variant_invalid_profile(self, platform_renderer):
        """Test rendering with invalid profile name."""
        with pytest.raises(ValueError, match="Unknown profile"):
            platform_renderer.render_platform_variant("invalid_profile", "test")
    
    def test_render_platform_variant_duration_warning(self, platform_renderer):
        """Test rendering with duration that violates constraints."""
        profile_name = "instagram_1080x1920"  # 90 second max
        base_filename = "test_video"
        
        # Mock metadata with duration exceeding limit
        mock_metadata = {
            'streams': [
                {
                    'codec_type': 'video',
                    'width': 1920,
                    'height': 1920
                }
            ],
            'format': {
                'duration': '120.0'  # Exceeds 90 second limit
            }
        }
        
        mock_output_metadata = {
            'format': {
                'duration': '120.0'
            }
        }
        
        with patch('ffmpeg.probe') as mock_probe:
            mock_probe.side_effect = [mock_metadata, mock_output_metadata]
            
            with patch('ffmpeg.run') as mock_run:
                with patch('os.path.exists', return_value=True):
                    with patch('os.path.getsize', return_value=1024000):
                        with patch('builtins.print'):  # Suppress warning print
                            output_path, metadata = platform_renderer.render_platform_variant(
                                profile_name, base_filename
                            )
        
        # Should still render but with validation warning
        profile = get_profile(profile_name)
        assert metadata['validation']['duration_valid'] is False
        assert "exceeds maximum" in metadata['validation']['validation_message']
    
    def test_render_multiple_platforms(self, platform_renderer):
        """Test rendering multiple platform variants."""
        platform_configs = [
            {'platform': 'tiktok', 'output_profile': 'tiktok_1080x1920'},
            {'platform': 'youtube', 'output_profile': 'youtube_1080p'},
            {'platform': 'instagram', 'output_profile': 'instagram_1080x1920'}
        ]
        base_filename = "test_video"
        
        # Mock successful rendering
        def mock_render_variant(profile_name, filename):
            profile = get_profile(profile_name)
            mock_path = f"/tmp/{filename}_{profile_name}.mp4"
            return mock_path, {
                'profile_name': profile_name,
                'platform': profile.platform,
                'output_path': mock_path
            }
        
        with patch.object(platform_renderer, 'render_platform_variant', side_effect=mock_render_variant):
            results = platform_renderer.render_multiple_platforms(platform_configs, base_filename)
        
        # Should have results for all platforms
        assert len(results) == 3
        assert 'tiktok' in results
        assert 'youtube' in results
        assert 'instagram' in results
        
        # Check that each result has correct data
        for platform, metadata in results.items():
            assert metadata['platform'] == platform
            assert 'output_path' in metadata
            assert 'profile_name' in metadata
    
    def test_render_multiple_platforms_with_duplicates(self, platform_renderer):
        """Test rendering with duplicate profiles (should deduplicate)."""
        platform_configs = [
            {'platform': 'tiktok', 'output_profile': 'tiktok_1080x1920'},
            {'platform': 'another_tiktok', 'output_profile': 'tiktok_1080x1920'}  # Same profile
        ]
        base_filename = "test_video"
        
        call_count = 0
        def mock_render_variant(profile_name, filename):
            nonlocal call_count
            call_count += 1
            mock_path = f"/tmp/{filename}_{profile_name}.mp4"
            return mock_path, {
                'profile_name': profile_name,
                'output_path': mock_path
            }
        
        with patch.object(platform_renderer, 'render_platform_variant', side_effect=mock_render_variant):
            results = platform_renderer.render_multiple_platforms(platform_configs, base_filename)
        
        # Should only call render once due to deduplication
        assert call_count == 1
        assert len(results) == 2  # But return results for both platforms
    
    def test_render_multiple_platforms_invalid_configs(self, platform_renderer):
        """Test rendering with invalid platform configurations."""
        platform_configs = [
            {'platform': '', 'output_profile': 'tiktok_1080x1920'},  # Empty platform
            {'platform': 'tiktok', 'output_profile': ''},  # Empty profile
            {'platform': 'invalid', 'output_profile': 'invalid_profile'},  # Invalid profile
        ]
        base_filename = "test_video"
        
        with patch('builtins.print'):  # Suppress warning prints
            results = platform_renderer.render_multiple_platforms(platform_configs, base_filename)
        
        # Should return empty results for invalid configs
        assert len(results) == 0
    
    def test_save_render_metadata(self, platform_renderer):
        """Test saving render metadata to JSON."""
        results = {
            'tiktok': {
                'platform': 'tiktok',
                'profile_name': 'tiktok_1080x1920',
                'output_path': '/tmp/test_tiktok.mp4'
            },
            'youtube': {
                'platform': 'youtube',
                'profile_name': 'youtube_1080p',
                'output_path': '/tmp/test_youtube.mp4'
            }
        }
        base_filename = "test_video"
        
        metadata_path = platform_renderer.save_render_metadata(results, base_filename)
        
        # Verify metadata file was created
        assert os.path.exists(metadata_path)
        
        # Load and verify metadata content
        with open(metadata_path, 'r', encoding='utf-8') as f:
            saved_metadata = json.load(f)
        
        assert saved_metadata['reddit_id'] == "test123"
        assert saved_metadata['reddit_title'] == "Test Reddit Thread"
        assert saved_metadata['base_filename'] == base_filename
        assert saved_metadata['render_results'] == results
        assert saved_metadata['summary']['total_platforms'] == 2
        assert saved_metadata['summary']['successful_renders'] == 2
        assert saved_metadata['summary']['platforms'] == ['tiktok', 'youtube']
    
    def test_cleanup_temp_files(self, platform_renderer):
        """Test cleanup of temporary files."""
        # Create some temp files
        temp_dir = platform_renderer.output_directory
        temp_file1 = os.path.join(temp_dir, "test1.tmp")
        temp_file2 = os.path.join(temp_dir, "test2.tmp")
        
        with open(temp_file1, 'w') as f:
            f.write("test")
        with open(temp_file2, 'w') as f:
            f.write("test")
        
        # Verify files exist
        assert os.path.exists(temp_file1)
        assert os.path.exists(temp_file2)
        
        # Run cleanup
        platform_renderer.cleanup_temp_files()
        
        # Files should be deleted
        assert not os.path.exists(temp_file1)
        assert not os.path.exists(temp_file2)


class TestRenderPlatformVideos:
    """Test the convenience function render_platform_videos."""
    
    @pytest.fixture
    def mock_master_files(self):
        """Create mock master video and audio files."""
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as video:
            video.write(b"fake video data")
            video_path = video.name
        
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as audio:
            audio.write(b"fake audio data")
            audio_path = audio.name
        
        yield video_path, audio_path
        
        # Cleanup
        os.unlink(video_path)
        os.unlink(audio_path)
    
    @pytest.fixture
    def mock_reddit_obj(self):
        """Create a mock Reddit object."""
        return {
            "thread_id": "test456",
            "thread_title": "Another Test Thread"
        }
    
    def test_render_platform_videos_success(self, mock_master_files, mock_reddit_obj):
        """Test successful platform video rendering."""
        video_path, audio_path = mock_master_files
        platform_configs = [
            {'platform': 'tiktok', 'output_profile': 'tiktok_1080x1920'},
            {'platform': 'youtube', 'output_profile': 'youtube_1080p'}
        ]
        base_filename = "integration_test"
        
        # Mock the PlatformRenderer
        mock_results = {
            'tiktok': {'platform': 'tiktok', 'output_path': '/tmp/test_tiktok.mp4'},
            'youtube': {'platform': 'youtube', 'output_path': '/tmp/test_youtube.mp4'}
        }
        
        with patch('video_creation.platform_renderer.PlatformRenderer') as mock_renderer_class:
            mock_renderer = Mock()
            mock_renderer.render_multiple_platforms.return_value = mock_results
            mock_renderer.save_render_metadata.return_value = "/tmp/metadata.json"
            mock_renderer.output_directory = "/tmp/platforms"
            mock_renderer_class.return_value = mock_renderer
            
            result = render_platform_videos(
                video_path, audio_path, mock_reddit_obj, 
                platform_configs, base_filename
            )
        
        # Verify renderer was created with correct parameters
        mock_renderer_class.assert_called_once_with(video_path, audio_path, mock_reddit_obj)
        
        # Verify rendering was called
        mock_renderer.render_multiple_platforms.assert_called_once_with(
            platform_configs, base_filename
        )
        
        # Verify metadata was saved
        mock_renderer.save_render_metadata.assert_called_once_with(mock_results, base_filename)
        
        # Verify cleanup was called
        mock_renderer.cleanup_temp_files.assert_called_once()
        
        # Check result structure
        assert 'results' in result
        assert 'metadata_path' in result
        assert 'output_directory' in result
        assert result['results'] == mock_results
    
    def test_render_platform_videos_failure(self, mock_master_files, mock_reddit_obj):
        """Test platform video rendering failure handling."""
        video_path, audio_path = mock_master_files
        platform_configs = [{'platform': 'tiktok', 'output_profile': 'tiktok_1080x1920'}]
        base_filename = "failure_test"
        
        with patch('video_creation.platform_renderer.PlatformRenderer') as mock_renderer_class:
            mock_renderer = Mock()
            mock_renderer.render_multiple_platforms.side_effect = Exception("Render failed")
            mock_renderer_class.return_value = mock_renderer
            
            with pytest.raises(Exception, match="Render failed"):
                render_platform_videos(
                    video_path, audio_path, mock_reddit_obj,
                    platform_configs, base_filename
                )
        
        # Verify cleanup was still called despite failure
        mock_renderer.cleanup_temp_files.assert_called_once()


class TestIntegration:
    """Integration tests for platform rendering."""
    
    def test_ffmpeg_filter_integration(self):
        """Test that FFmpeg filters are correctly generated."""
        from video_creation.platform_profiles import get_profile
        
        # Test vertical profile with landscape source
        profile = get_profile("tiktok_1080x1920")
        filters = profile.get_ffmpeg_filters(1920, 1080)  # Landscape source
        
        assert len(filters) == 2
        assert any("scale=" in f for f in filters)
        assert any("pad=" in f for f in filters)
        
        # Test landscape profile with vertical source
        profile = get_profile("youtube_1080p")
        filters = profile.get_ffmpeg_filters(1080, 1920)  # Vertical source
        
        assert len(filters) == 2
        assert any("scale=" in f for f in filters)
        assert any("pad=" in f for f in filters)
        
        # Test same aspect ratio
        profile = get_profile("tiktok_1080x1920")
        filters = profile.get_ffmpeg_filters(1080, 1920)  # Same aspect ratio
        
        assert len(filters) == 1
        assert "scale=1080:1920" in filters[0]


class TestPlatformOutputSpecifications:
    """Tests for platform-specific output specifications and rendering behavior."""
    
    @pytest.fixture
    def sample_video_path(self, temp_dir):
        """Create a sample video file for testing."""
        video_path = temp_dir / "sample_video.mp4"
        # Create a minimal valid video file (1 second, black screen)
        (
            ffmpeg
            .input('color=c=black:s=1920x1080:d=1', f='lavfi')
            .output(str(video_path), vcodec='libx264', t=1)
            .overwrite_output()
            .run(quiet=True)
        )
        return video_path
    
    def test_youtube_output_specifications(self, sample_video_path, temp_dir):
        """Test YouTube output profile specifications."""
        from video_creation.platform_profiles import get_profile
        
        profile = get_profile("youtube_1080p")
        
        # Verify YouTube profile specs
        assert profile.width == 1920
        assert profile.height == 1080
        assert profile.aspect_ratio == "16:9"
        
        # Test rendering with YouTube profile
        output_path = temp_dir / "youtube_output.mp4"
        renderer = PlatformRenderer(
            sample_video_path,
            "youtube_1080p",
            temp_dir / "youtube_temp"
        )
        
        result = renderer.render()
        assert result is not None
        assert result.exists()
        
        # Verify output dimensions
        probe = ffmpeg.probe(str(result))
        video_stream = next(s for s in probe['streams'] if s['codec_type'] == 'video')
        assert video_stream['width'] == 1920
        assert video_stream['height'] == 1080
    
    def test_tiktok_output_specifications(self, sample_video_path, temp_dir):
        """Test TikTok output profile specifications."""
        from video_creation.platform_profiles import get_profile
        
        profile = get_profile("tiktok_1080x1920")
        
        # Verify TikTok profile specs
        assert profile.width == 1080
        assert profile.height == 1920
        assert profile.aspect_ratio == "9:16"
        
        # Test rendering with TikTok profile
        output_path = temp_dir / "tiktok_output.mp4"
        renderer = PlatformRenderer(
            sample_video_path,
            "tiktok_1080x1920",
            temp_dir / "tiktok_temp"
        )
        
        result = renderer.render()
        assert result is not None
        assert result.exists()
        
        # Verify output dimensions
        probe = ffmpeg.probe(str(result))
        video_stream = next(s for s in probe['streams'] if s['codec_type'] == 'video')
        assert video_stream['width'] == 1080
        assert video_stream['height'] == 1920
    
    def test_instagram_output_specifications(self, sample_video_path, temp_dir):
        """Test Instagram output profile specifications."""
        from video_creation.platform_profiles import get_profile
        
        profile = get_profile("instagram_1080x1350")
        
        # Verify Instagram profile specs
        assert profile.width == 1080
        assert profile.height == 1350
        assert profile.aspect_ratio == "4:5"
        
        # Test rendering with Instagram profile
        output_path = temp_dir / "instagram_output.mp4"
        renderer = PlatformRenderer(
            sample_video_path,
            "instagram_1080x1350",
            temp_dir / "instagram_temp"
        )
        
        result = renderer.render()
        assert result is not None
        assert result.exists()
        
        # Verify output dimensions
        probe = ffmpeg.probe(str(result))
        video_stream = next(s for s in probe['streams'] if s['codec_type'] == 'video')
        assert video_stream['width'] == 1080
        assert video_stream['height'] == 1350
    
    def test_facebook_output_specifications(self, sample_video_path, temp_dir):
        """Test Facebook output profile specifications."""
        from video_creation.platform_profiles import get_profile
        
        profile = get_profile("facebook_1080x1920")
        
        # Verify Facebook profile specs
        assert profile.width == 1080
        assert profile.height == 1920
        assert profile.aspect_ratio == "9:16"
        
        # Test rendering with Facebook profile
        output_path = temp_dir / "facebook_output.mp4"
        renderer = PlatformRenderer(
            sample_video_path,
            "facebook_1080x1920",
            temp_dir / "facebook_temp"
        )
        
        result = renderer.render()
        assert result is not None
        assert result.exists()
        
        # Verify output dimensions
        probe = ffmpeg.probe(str(result))
        video_stream = next(s for s in probe['streams'] if s['codec_type'] == 'video')
        assert video_stream['width'] == 1080
        assert video_stream['height'] == 1920
    
    def test_platform_profile_video_codec_compatibility(self, sample_video_path, temp_dir):
        """Test that all platform profiles produce compatible video codecs."""
        from video_creation.platform_profiles import get_profile
        
        platforms = [
            ("youtube_1080p", "1920x1080"),
            ("tiktok_1080x1920", "1080x1920"),
            ("instagram_1080x1350", "1080x1350"),
            ("facebook_1080x1920", "1080x1920")
        ]
        
        for profile_name, expected_dims in platforms:
            profile = get_profile(profile_name)
            
            # Render with profile
            renderer = PlatformRenderer(
                sample_video_path,
                profile_name,
                temp_dir / f"{profile_name}_temp"
            )
            
            result = renderer.render()
            assert result is not None, f"Failed to render with profile {profile_name}"
            
            # Verify codec and compatibility
            probe = ffmpeg.probe(str(result))
            video_stream = next(s for s in probe['streams'] if s['codec_type'] == 'video')
            
            # Check for H.264 codec (most compatible)
            assert video_stream['codec_name'] in ['h264', 'avc'], f"Profile {profile_name} should use H.264 codec"
            
            # Verify dimensions
            expected_width, expected_height = map(int, expected_dims.split('x'))
            assert video_stream['width'] == expected_width
            assert video_stream['height'] == expected_height
    
    def test_platform_profile_audio_specifications(self, sample_video_path, temp_dir):
        """Test that platform profiles maintain proper audio specifications."""
        from video_creation.platform_profiles import get_profile
        
        profiles_to_test = ["youtube_1080p", "tiktok_1080x1920", "instagram_1080x1350", "facebook_1080x1920"]
        
        for profile_name in profiles_to_test:
            renderer = PlatformRenderer(
                sample_video_path,
                profile_name,
                temp_dir / f"{profile_name}_audio_temp"
            )
            
            result = renderer.render()
            assert result is not None
            
            # Verify audio stream exists and is properly encoded
            probe = ffmpeg.probe(str(result))
            audio_streams = [s for s in probe['streams'] if s['codec_type'] == 'audio']
            
            assert len(audio_streams) > 0, f"Profile {profile_name} should have audio stream"
            
            audio_stream = audio_streams[0]
            # Check for AAC codec (most compatible)
            assert audio_stream['codec_name'] in ['aac', 'mp3'], f"Profile {profile_name} should use AAC or MP3 audio"
    
    def test_platform_aspect_ratio_handling(self, sample_video_path, temp_dir):
        """Test aspect ratio conversion for different platform profiles."""
        from video_creation.platform_profiles import get_profile
        
        # Test landscape to vertical conversion
        landscape_profile = get_profile("tiktok_1080x1920")  # 9:16 target
        renderer = PlatformRenderer(
            sample_video_path,  # 16:9 source
            "tiktok_1080x1920",
            temp_dir / "aspect_test_temp"
        )
        
        result = renderer.render()
        probe = ffmpeg.probe(str(result))
        video_stream = next(s for s in probe['streams'] if s['codec_type'] == 'video')
        
        # Should maintain vertical aspect ratio
        assert video_stream['width'] == 1080
        assert video_stream['height'] == 1920
        
        # Test vertical to landscape conversion
        vertical_source = temp_dir / "vertical_source.mp4"
        (
            ffmpeg
            .input('color=c=black:s=1080x1920:d=1', f='lavfi')
            .output(str(vertical_source), vcodec='libx264', t=1)
            .overwrite_output()
            .run(quiet=True)
        )
        
        landscape_profile = get_profile("youtube_1080p")  # 16:9 target
        renderer2 = PlatformRenderer(
            vertical_source,  # 9:16 source
            "youtube_1080p",
            temp_dir / "aspect_test_temp2"
        )
        
        result2 = renderer2.render()
        probe2 = ffmpeg.probe(str(result2))
        video_stream2 = next(s for s in probe2['streams'] if s['codec_type'] == 'video')
        
        # Should maintain landscape aspect ratio
        assert video_stream2['width'] == 1920
        assert video_stream2['height'] == 1080


if __name__ == "__main__":
    pytest.main([__file__])