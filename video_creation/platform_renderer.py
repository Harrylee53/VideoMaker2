"""
Platform-aware video renderer.

This module handles rendering platform-specific video variants from a master timeline.
It uses ffmpeg to transcode, scale, crop, and pad videos according to platform profiles.
"""

import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import json
import multiprocessing

import ffmpeg
from rich.console import Console
from rich.progress import track

from .platform_profiles import VideoProfile, get_profile, get_master_profile
from utils.console import print_step, print_substep

console = Console()


class PlatformRenderer:
    """Handles platform-specific video rendering from master timeline."""
    
    def __init__(self, master_video_path: str, master_audio_path: str, reddit_obj: dict):
        """
        Initialize the platform renderer.
        
        Args:
            master_video_path: Path to master video file
            master_audio_path: Path to master audio file  
            reddit_obj: Reddit object containing metadata
        """
        self.master_video_path = master_video_path
        self.master_audio_path = master_audio_path
        self.reddit_obj = reddit_obj
        self.reddit_id = reddit_obj["thread_id"]
        self.output_directory = f"assets/temp/{self.reddit_id}/platforms"
        
        # Ensure output directory exists
        Path(self.output_directory).mkdir(parents=True, exist_ok=True)
        
        # Cache for video metadata
        self._master_metadata = None
    
    def get_master_metadata(self) -> dict:
        """Get master video metadata, caching the result."""
        if self._master_metadata is None:
            try:
                self._master_metadata = ffmpeg.probe(self.master_video_path)
            except ffmpeg.Error as e:
                console.print(f"[red]Error probing master video: {e.stderr.decode()}[/red]")
                raise
        return self._master_metadata
    
    def render_platform_variant(self, profile_name: str, base_filename: str) -> Tuple[str, dict]:
        """
        Render a platform-specific variant of the master video.
        
        Args:
            profile_name: Name of the platform profile to use
            base_filename: Base filename for the output (without extension)
            
        Returns:
            Tuple of (output_path, metadata_dict)
        """
        profile = get_profile(profile_name)
        if not profile:
            raise ValueError(f"Unknown profile: {profile_name}")
        
        # Get master video metadata
        master_metadata = self.get_master_metadata()
        video_info = master_metadata.get('streams', [{}])[0]  # First video stream
        audio_info = None
        for stream in master_metadata.get('streams', []):
            if stream.get('codec_type') == 'audio':
                audio_info = stream
                break
        
        source_width = int(video_info.get('width', 1920))
        source_height = int(video_info.get('height', 1920))
        duration = float(master_metadata.get('format', {}).get('duration', 0))
        
        # Validate duration constraints
        is_valid, error_msg = profile.validate_duration(duration)
        if not is_valid:
            console.print(f"[yellow]Warning: {error_msg}[/yellow]")
            # Continue anyway but log the warning
        
        # Generate output filename
        safe_profile_name = profile_name.replace('/', '_').replace('\\', '_')
        output_filename = f"{base_filename}_{safe_profile_name}.mp4"
        output_path = os.path.join(self.output_directory, output_filename)
        
        print_substep(f"Rendering {profile.name} variant...")
        
        # Build ffmpeg filter chain
        filters = profile.get_ffmpeg_filters(source_width, source_height)
        
        # Prepare ffmpeg input
        input_video = ffmpeg.input(self.master_video_path)
        input_audio = ffmpeg.input(self.master_audio_path)
        
        # Apply video filters
        video_stream = input_video
        for filter_str in filters:
            if '=' in filter_str:
                filter_name, args = filter_str.split('=', 1)
                video_stream = video_stream.filter(filter_name, args)
            else:
                video_stream = video_stream.filter(filter_str)
        
        # Set output parameters
        output_args = {
            'c:v': profile.codec,
            'b:v': profile.video_bitrate,
            'c:a': 'aac',
            'b:a': profile.audio_bitrate,
            'preset': profile.preset,
            'pix_fmt': profile.pixel_format,
            'movflags': '+faststart',  # For web streaming
        }
        
        # Add CRF if specified
        if profile.crf is not None:
            output_args['crf'] = str(profile.crf)
        
        # Set threads
        if profile.threads:
            output_args['threads'] = str(profile.threads)
        else:
            output_args['threads'] = str(multiprocessing.cpu_count())
        
        # Render the video
        try:
            start_time = time.time()
            
            (
                ffmpeg
                .concat(video_stream, input_audio, v=1, a=1)
                .output(output_path, f='mp4', **output_args)
                .overwrite_output()
                .run(quiet=True, capture_stdout=True, capture_stderr=True)
            )
            
            render_time = time.time() - start_time
            
            # Verify output
            if not os.path.exists(output_path):
                raise RuntimeError(f"Output file was not created: {output_path}")
            
            # Get output metadata
            output_metadata = ffmpeg.probe(output_path)
            output_duration = float(output_metadata.get('format', {}).get('duration', 0))
            
            # Create metadata dictionary
            metadata = {
                'profile_name': profile_name,
                'platform': profile.platform,
                'width': profile.width,
                'height': profile.height,
                'fps': profile.fps,
                'duration': output_duration,
                'file_size': os.path.getsize(output_path),
                'render_time': render_time,
                'aspect_ratio': profile.aspect_ratio_string,
                'video_bitrate': profile.video_bitrate,
                'audio_bitrate': profile.audio_bitrate,
                'codec': profile.codec,
                'output_path': output_path,
                'validation': {
                    'duration_valid': is_valid,
                    'validation_message': error_msg if not is_valid else "OK"
                }
            }
            
            print_substep(f"✓ {profile.name} rendered in {render_time:.1f}s")
            return output_path, metadata
            
        except ffmpeg.Error as e:
            error_msg = e.stderr.decode('utf8')
            console.print(f"[red]Error rendering {profile.name}: {error_msg}[/red]")
            raise RuntimeError(f"FFmpeg error for {profile_name}: {error_msg}") from e
    
    def render_multiple_platforms(self, platform_configs: List[dict], base_filename: str) -> dict:
        """
        Render multiple platform variants.
        
        Args:
            platform_configs: List of platform configurations with 'platform' and 'output_profile' keys
            base_filename: Base filename for outputs
            
        Returns:
            Dictionary mapping platform names to their render results
        """
        results = {}
        
        # Group configs by profile to avoid duplicate renders
        profiles_to_render = {}
        platform_to_profile = {}
        
        for config in platform_configs:
            platform = config.get('platform', '').lower()
            profile_name = config.get('output_profile', '')
            
            if not platform or not profile_name:
                console.print(f"[yellow]Skipping invalid platform config: {config}[/yellow]")
                continue
            
            if not get_profile(profile_name):
                console.print(f"[red]Unknown profile '{profile_name}' for platform '{platform}'[/red]")
                continue
            
            if profile_name not in profiles_to_render:
                profiles_to_render[profile_name] = []
            profiles_to_render[profile_name].append(platform)
            platform_to_profile[platform] = profile_name
        
        print_step(f"Rendering {len(profiles_to_render)} platform variants...")
        
        # Render each unique profile
        for profile_name, platforms in profiles_to_render.items():
            try:
                output_path, metadata = self.render_platform_variant(profile_name, base_filename)
                
                # Add result for each platform using this profile
                for platform in platforms:
                    platform_metadata = metadata.copy()
                    platform_metadata['platform'] = platform
                    platform_metadata['profile_name'] = profile_name
                    results[platform] = platform_metadata
                    
            except Exception as e:
                console.print(f"[red]Failed to render {profile_name}: {e}[/red]")
                # Add error result for each platform
                for platform in platforms:
                    results[platform] = {
                        'platform': platform,
                        'profile_name': profile_name,
                        'error': str(e),
                        'output_path': None
                    }
        
        return results
    
    def save_render_metadata(self, results: dict, base_filename: str) -> str:
        """
        Save render metadata to JSON file for downstream processing.
        
        Args:
            results: Render results dictionary
            base_filename: Base filename for metadata file
            
        Returns:
            Path to metadata file
        """
        metadata_path = os.path.join(self.output_directory, f"{base_filename}_metadata.json")
        
        metadata = {
            'reddit_id': self.reddit_id,
            'reddit_title': self.reddit_obj.get('thread_title', ''),
            'base_filename': base_filename,
            'master_video': self.master_video_path,
            'master_audio': self.master_audio_path,
            'render_timestamp': time.time(),
            'render_results': results,
            'summary': {
                'total_platforms': len(results),
                'successful_renders': len([r for r in results.values() if r.get('output_path')]),
                'failed_renders': len([r for r in results.values() if r.get('error')]),
                'platforms': list(results.keys())
            }
        }
        
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
        
        return metadata_path
    
    def cleanup_temp_files(self):
        """Clean up temporary files created during rendering."""
        try:
            # Note: We don't delete the rendered videos, just any temporary files
            temp_files = Path(self.output_directory).glob("*.tmp")
            for temp_file in temp_files:
                temp_file.unlink()
        except Exception as e:
            console.print(f"[yellow]Warning: Could not clean up temp files: {e}[/yellow]")


def render_platform_videos(master_video_path: str, master_audio_path: str, 
                          reddit_obj: dict, platform_configs: List[dict], 
                          base_filename: str) -> dict:
    """
    Convenience function to render platform-specific videos.
    
    Args:
        master_video_path: Path to master video
        master_audio_path: Path to master audio
        reddit_obj: Reddit object with metadata
        platform_configs: List of platform configurations
        base_filename: Base filename for outputs
        
    Returns:
        Dictionary with render results and metadata
    """
    renderer = PlatformRenderer(master_video_path, master_audio_path, reddit_obj)
    
    try:
        # Render platform variants
        results = renderer.render_multiple_platforms(platform_configs, base_filename)
        
        # Save metadata
        metadata_path = renderer.save_render_metadata(results, base_filename)
        
        # Clean up
        renderer.cleanup_temp_files()
        
        return {
            'results': results,
            'metadata_path': metadata_path,
            'output_directory': renderer.output_directory
        }
        
    except Exception as e:
        console.print(f"[red]Platform rendering failed: {e}[/red]")
        renderer.cleanup_temp_files()
        raise