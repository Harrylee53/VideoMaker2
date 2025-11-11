#!/usr/bin/env python3
"""
Example script demonstrating platform-aware video rendering.

This script shows how to use the new platform rendering functionality
to create platform-specific video variants.
"""

import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from video_creation.platform_profiles import (
    get_profile, 
    get_platform_profiles, 
    get_all_profiles,
    validate_profile_for_platform,
    get_master_profile
)
from video_creation.platform_renderer import PlatformRenderer
from rich.console import Console
from rich.table import Table

console = Console()


def demo_profile_system():
    """Demonstrate the profile system."""
    console.print("\n[bold blue]Platform Profile System Demo[/bold blue]")
    console.print("=" * 50)
    
    # Show all available profiles
    all_profiles = get_all_profiles()
    console.print(f"\n[green]Total available profiles: {len(all_profiles)}[/green]")
    
    # Create a table showing profiles by platform
    table = Table(title="Available Platform Profiles")
    table.add_column("Platform", style="cyan")
    table.add_column("Profile Name", style="magenta")
    table.add_column("Resolution", style="yellow")
    table.add_column("Aspect Ratio", style="green")
    table.add_column("Max Duration", style="red")
    
    platforms = {}
    for profile_name, profile in all_profiles.items():
        if profile.platform not in platforms:
            platforms[profile.platform] = []
        platforms[profile.platform].append(profile)
    
    for platform in sorted(platforms.keys()):
        for profile in platforms[platform]:
            max_duration = str(profile.max_duration_seconds) if profile.max_duration_seconds else "Unlimited"
            table.add_row(
                platform.capitalize(),
                profile.name,
                profile.resolution_string,
                profile.aspect_ratio_string,
                max_duration
            )
    
    console.print(table)


def demo_duration_validation():
    """Demonstrate duration validation."""
    console.print("\n[bold blue]Duration Validation Demo[/bold blue]")
    console.print("=" * 50)
    
    # Test different durations against platform constraints
    test_durations = [30, 60, 120, 180, 300]  # seconds
    
    table = Table(title="Duration Validation Results")
    table.add_column("Platform", style="cyan")
    table.add_column("Duration", style="yellow")
    table.add_column("Valid", style="green")
    table.add_column("Message", style="red")
    
    profiles_to_test = [
        ("youtube_1080p", "YouTube 1080p"),
        ("tiktok_1080x1920", "TikTok 1080x1920"),
        ("instagram_1080x1920", "Instagram Reel"),
        ("instagram_1080x1350", "Instagram Story")
    ]
    
    for profile_name, platform_name in profiles_to_test:
        profile = get_profile(profile_name)
        for duration in test_durations:
            is_valid, message = profile.validate_duration(duration)
            valid_text = "✓ Yes" if is_valid else "✗ No"
            message_text = message if not is_valid else "OK"
            
            table.add_row(
                platform_name,
                f"{duration}s",
                valid_text,
                message_text
            )
    
    console.print(table)


def demo_ffmpeg_filters():
    """Demonstrate FFmpeg filter generation."""
    console.print("\n[bold blue]FFmpeg Filter Generation Demo[/bold blue]")
    console.print("=" * 50)
    
    # Test converting between different aspect ratios
    test_cases = [
        ("TikTok Vertical", "tiktok_1080x1920", 1920, 1080),  # Landscape to vertical
        ("YouTube Landscape", "youtube_1080p", 1080, 1920),  # Vertical to landscape
        ("Instagram Story", "instagram_1080x1350", 1920, 1080),  # Landscape to 4:5
    ]
    
    for test_name, profile_name, source_w, source_h in test_cases:
        profile = get_profile(profile_name)
        filters = profile.get_ffmpeg_filters(source_w, source_h)
        
        console.print(f"\n[cyan]{test_name}[/cyan]")
        console.print(f"Source: {source_w}x{source_h} -> Target: {profile.resolution_string}")
        console.print("Generated filters:")
        for i, filter_str in enumerate(filters, 1):
            console.print(f"  {i}. {filter_str}")


def demo_platform_validation():
    """Demonstrate profile-platform validation."""
    console.print("\n[bold blue]Profile-Platform Validation Demo[/bold blue]")
    console.print("=" * 50)
    
    # Test valid and invalid combinations
    test_cases = [
        ("youtube_1080p", "youtube", True),
        ("youtube_1080p", "tiktok", False),
        ("tiktok_1080x1920", "tiktok", True),
        ("tiktok_1080x1920", "youtube", False),
        ("instagram_1080x1920", "instagram", True),
        ("instagram_1080x1920", "facebook", False),
        ("nonexistent_profile", "youtube", False),
    ]
    
    table = Table(title="Profile-Platform Validation")
    table.add_column("Profile", style="magenta")
    table.add_column("Platform", style="cyan")
    table.add_column("Expected", style="yellow")
    table.add_column("Actual", style="green")
    
    for profile_name, platform, expected in test_cases:
        actual = validate_profile_for_platform(profile_name, platform)
        expected_text = "Valid" if expected else "Invalid"
        actual_text = "✓ Valid" if actual else "✗ Invalid"
        
        table.add_row(profile_name, platform, expected_text, actual_text)
    
    console.print(table)


def demo_master_profile():
    """Demonstrate master profile functionality."""
    console.print("\n[bold blue]Master Profile Demo[/bold blue]")
    console.print("=" * 50)
    
    master = get_master_profile()
    
    console.print("[cyan]Master Timeline Profile:[/cyan]")
    console.print(f"  Name: {master.name}")
    console.print(f"  Resolution: {master.resolution_string}")
    console.print(f"  Aspect Ratio: {master.aspect_ratio_string}")
    console.print(f"  Video Bitrate: {master.video_bitrate}")
    console.print(f"  Audio Bitrate: {master.audio_bitrate}")
    console.print(f"  CRF: {master.crf}")
    console.print(f"  Preset: {master.preset}")
    console.print(f"  Codec: {master.codec}")
    
    console.print("\n[yellow]Purpose:[/yellow]")
    console.print("  The master profile creates a high-quality square timeline")
    console.print("  that can be used as the source for all platform variants.")


def demo_platform_renderer_mock():
    """Demonstrate platform renderer with mock data."""
    console.print("\n[bold blue]Platform Renderer Demo (Mock)[/bold blue]")
    console.print("=" * 50)
    
    # Note: This is a demonstration of the API structure
    # In real usage, this would require actual video/audio files
    
    console.print("[cyan]Example Usage:[/cyan]")
    console.print("""
from video_creation.platform_renderer import render_platform_videos

# Define platform configurations
platform_configs = [
    {'platform': 'tiktok', 'output_profile': 'tiktok_1080x1920'},
    {'platform': 'youtube', 'output_profile': 'youtube_1080p'},
    {'platform': 'instagram', 'output_profile': 'instagram_1080x1920'}
]

# Render platform variants
results = render_platform_videos(
    master_video_path="path/to/master_video.mp4",
    master_audio_path="path/to/master_audio.mp3",
    reddit_obj={"thread_id": "example", "thread_title": "Example Thread"},
    platform_configs=platform_configs,
    base_filename="example_video"
)

# Results contain metadata for each platform
for platform, metadata in results['results'].items():
    if metadata.get('output_path'):
        print(f"✓ {platform}: {metadata['output_path']}")
    else:
        print(f"✗ {platform}: {metadata.get('error', 'Unknown error')}")
    """)


def main():
    """Run all demonstrations."""
    console.print("[bold green]Platform-Aware Video Rendering Demo[/bold green]")
    console.print("=" * 60)
    console.print("This demo showcases the new platform rendering functionality.")
    console.print("It allows creating platform-specific video variants from a master timeline.")
    
    try:
        demo_profile_system()
        demo_duration_validation()
        demo_ffmpeg_filters()
        demo_platform_validation()
        demo_master_profile()
        demo_platform_renderer_mock()
        
        console.print("\n[bold green]Demo completed successfully![/bold green]")
        console.print("\n[yellow]To use in production:[/yellow]")
        console.print("1. Enable platforms in your upload configuration")
        console.print("2. Set desired output profiles for each platform")
        console.print("3. Run the main pipeline - platform variants will be created automatically")
        
    except Exception as e:
        console.print(f"[red]Demo failed: {e}[/red]")
        import traceback
        console.print(traceback.format_exc())


if __name__ == "__main__":
    main()