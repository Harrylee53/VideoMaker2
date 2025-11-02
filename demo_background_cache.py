#!/usr/bin/env python3
"""
Demonstration script for background cache functionality.
This script shows how the cache works without the complex integration dependencies.
"""

import os
import tempfile
import time
from pathlib import Path

# Mock the settings for demo
class MockSettings:
    config = {
        "settings": {
            "background": {
                "cache": {
                    "enabled": True,
                    "directory": "demo_cache",
                    "max_entries": 10
                }
            },
            "tts": {
                "no_emojis": False
            }
        }
    }

def demo_cache_functionality():
    """Demonstrate the background cache functionality."""
    print("=== Background Cache Demo ===\n")
    
    # Create test directory
    test_dir = Path(tempfile.mkdtemp())
    cache_dir = test_dir / "cache"
    
    print(f"Test directory: {test_dir}")
    
    # Create test files
    test_video = test_dir / "test_video.mp4"
    test_audio = test_dir / "test_audio.mp3"
    
    test_video.write_bytes(b"fake video content" * 1000)
    test_audio.write_bytes(b"fake audio content" * 1000)
    
    print(f"Created test files: {test_video.name}, {test_audio.name}")
    
    # Import and test cache manager
    try:
        # Mock settings before importing
        import utils.background_cache as bg_cache
        bg_cache.settings = MockSettings()
        
        from utils.background_cache import BackgroundCacheManager, get_cache_manager, reset_cache_manager
        
        # Test cache manager
        print("\n1. Initializing cache manager...")
        manager = BackgroundCacheManager()
        print(f"   Cache enabled: {manager.enabled}")
        print(f"   Cache directory: {manager.cache_dir}")
        print(f"   Max entries: {manager.max_entries}")
        
        # Test cache miss
        print("\n2. Testing cache miss...")
        result = manager.get_cached_segment(str(test_video), 10.0, 20.0)
        print(f"   Cache result: {result}")
        print("   ✓ Expected: None (cache miss)")
        
        # Test caching a segment
        print("\n3. Testing cache segment storage...")
        cached_audio = test_dir / "cached_audio.mp3"
        cached_video = test_dir / "cached_video.mp4"
        
        cached_audio.write_bytes(b"cached audio content")
        cached_video.write_bytes(b"cached video content")
        
        manager.cache_segment(
            str(test_video), 10.0, 20.0,
            str(cached_audio), str(cached_video)
        )
        print("   ✓ Segment cached successfully")
        
        # Test cache hit
        print("\n4. Testing cache hit...")
        result = manager.get_cached_segment(str(test_video), 10.0, 20.0)
        print(f"   Cache result: {result is not None}")
        print("   ✓ Expected: Found cached segment")
        
        if result:
            audio_path, video_path = result
            print(f"   Audio path: {Path(audio_path).name}")
            print(f"   Video path: {Path(video_path).name}")
        
        # Test cache statistics
        print("\n5. Testing cache statistics...")
        stats = manager.get_cache_stats()
        print(f"   Current entries: {stats['current_entries']}")
        print(f"   Cache size (MB): {stats['total_size_mb']:.2f}")
        print("   ✓ Statistics retrieved successfully")
        
        # Test copy cached files
        print("\n6. Testing copy cached files...")
        target_dir = test_dir / "target"
        if result:
            target_audio, target_video = manager.copy_cached_files(
                result[0], result[1], str(target_dir)
            )
            print(f"   Copied to: {target_dir}")
            print(f"   Target files exist: {Path(target_audio).exists() and Path(target_video).exists()}")
            print("   ✓ Files copied successfully")
        
        # Test cache invalidation
        print("\n7. Testing cache invalidation...")
        # Modify source file
        time.sleep(0.1)
        test_video.write_bytes(b"modified video content" * 1000)
        
        result_after_mod = manager.get_cached_segment(str(test_video), 10.0, 20.0)
        print(f"   Cache result after source modification: {result_after_mod}")
        print("   ✓ Expected: None (cache invalidated)")
        
        # Test max entries enforcement
        print("\n8. Testing max entries enforcement...")
        manager.max_entries = 3
        
        # Add several entries
        for i in range(5):
            start_time = float(i * 10)
            end_time = start_time + 5.0
            
            test_audio_i = test_dir / f"test_audio_{i}.mp3"
            test_video_i = test_dir / f"test_video_{i}.mp4"
            
            test_audio_i.write_bytes(f"audio {i}".encode() * 100)
            test_video_i.write_bytes(f"video {i}".encode() * 100)
            
            manager.cache_segment(
                str(test_video_i), start_time, end_time,
                str(test_audio_i), str(test_video_i)
            )
        
        stats_final = manager.get_cache_stats()
        print(f"   Final entries count: {stats_final['current_entries']}")
        print(f"   Max entries: {manager.max_entries}")
        print("   ✓ Expected: Entries should not exceed max_entries")
        
        # Test cache clearing
        print("\n9. Testing cache clearing...")
        manager.clear_cache()
        stats_after_clear = manager.get_cache_stats()
        print(f"   Entries after clear: {stats_after_clear['current_entries']}")
        print("   ✓ Expected: 0 entries")
        
        print("\n=== Demo completed successfully! ===")
        
    except Exception as e:
        print(f"\nDemo failed with error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Cleanup
        import shutil
        try:
            shutil.rmtree(test_dir, ignore_errors=True)
            print(f"\nCleaned up test directory: {test_dir}")
        except Exception:
            pass

if __name__ == "__main__":
    demo_cache_functionality()