#!/usr/bin/env python3
"""
Unit tests for the background cache manager.
Tests cache population, reuse, and invalidation scenarios.
"""

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from utils.background_cache import BackgroundCacheManager, CacheEntry, get_cache_manager, reset_cache_manager


class TestBackgroundCacheManager(unittest.TestCase):
    """Test cases for BackgroundCacheManager."""
    
    def setUp(self):
        """Set up test environment."""
        self.test_dir = Path(tempfile.mkdtemp())
        self.cache_dir = self.test_dir / "cache"
        self.metadata_file = self.cache_dir / "cache_metadata.json"
        
        # Create test background files
        self.test_video = self.test_dir / "test_video.mp4"
        self.test_audio = self.test_dir / "test_audio.mp3"
        
        # Create dummy files
        self.test_video.write_bytes(b"fake video content" * 1000)
        self.test_audio.write_bytes(b"fake audio content" * 1000)
        
        # Mock settings
        self.mock_settings = {
            "settings": {
                "background": {
                    "cache": {
                        "enabled": True,
                        "directory": str(self.cache_dir),
                        "max_entries": 5
                    }
                }
            }
        }
    
    def tearDown(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)
        reset_cache_manager()
    
    @patch('utils.background_cache.settings')
    def test_cache_initialization(self, mock_settings):
        """Test cache manager initialization."""
        mock_settings.config = self.mock_settings
        
        manager = BackgroundCacheManager()
        
        self.assertTrue(manager.enabled)
        self.assertEqual(manager.cache_dir, self.cache_dir)
        self.assertEqual(manager.max_entries, 5)
        self.assertTrue(self.cache_dir.exists())
    
    @patch('utils.background_cache.settings')
    def test_cache_disabled(self, mock_settings):
        """Test cache manager when disabled."""
        self.mock_settings["settings"]["background"]["cache"]["enabled"] = False
        mock_settings.config = self.mock_settings
        
        manager = BackgroundCacheManager()
        
        self.assertFalse(manager.enabled)
        self.assertFalse(self.cache_dir.exists())
    
    @patch('utils.background_cache.settings')
    def test_cache_segment_storage_and_retrieval(self, mock_settings):
        """Test caching and retrieving a segment."""
        mock_settings.config = self.mock_settings
        
        manager = BackgroundCacheManager()
        
        # Cache a segment
        start_time = 10.0
        end_time = 20.0
        cached_audio = self.test_dir / "cached_audio.mp3"
        cached_video = self.test_dir / "cached_video.mp4"
        
        cached_audio.write_bytes(b"cached audio")
        cached_video.write_bytes(b"cached video")
        
        manager.cache_segment(
            str(self.test_video), start_time, end_time,
            str(cached_audio), str(cached_video)
        )
        
        # Retrieve the segment
        result = manager.get_cached_segment(str(self.test_video), start_time, end_time)
        
        self.assertIsNotNone(result)
        retrieved_audio, retrieved_video = result
        self.assertTrue(Path(retrieved_audio).exists())
        self.assertTrue(Path(retrieved_video).exists())
        
        # Verify content
        self.assertEqual(Path(retrieved_audio).read_bytes(), b"cached audio")
        self.assertEqual(Path(retrieved_video).read_bytes(), b"cached video")
    
    @patch('utils.background_cache.settings')
    def test_cache_miss(self, mock_settings):
        """Test cache miss scenario."""
        mock_settings.config = self.mock_settings
        
        manager = BackgroundCacheManager()
        
        # Try to retrieve non-existent segment
        result = manager.get_cached_segment(str(self.test_video), 10.0, 20.0)
        
        self.assertIsNone(result)
    
    @patch('utils.background_cache.settings')
    def test_cache_invalidation_on_source_change(self, mock_settings):
        """Test cache invalidation when source file changes."""
        mock_settings.config = self.mock_settings
        
        manager = BackgroundCacheManager()
        
        # Cache a segment
        start_time = 10.0
        end_time = 20.0
        cached_audio = self.test_dir / "cached_audio.mp3"
        cached_video = self.test_dir / "cached_video.mp4"
        
        cached_audio.write_bytes(b"cached audio")
        cached_video.write_bytes(b"cached video")
        
        manager.cache_segment(
            str(self.test_video), start_time, end_time,
            str(cached_audio), str(cached_video)
        )
        
        # Verify it's cached
        result = manager.get_cached_segment(str(self.test_video), start_time, end_time)
        self.assertIsNotNone(result)
        
        # Modify the source file
        time.sleep(0.1)  # Ensure different mtime
        self.test_video.write_bytes(b"modified video content" * 1000)
        
        # Try to retrieve again (should be invalid)
        result = manager.get_cached_segment(str(self.test_video), start_time, end_time)
        self.assertIsNone(result)
    
    @patch('utils.background_cache.settings')
    def test_max_entries_enforcement(self, mock_settings):
        """Test that cache respects max_entries limit."""
        mock_settings.config = self.mock_settings
        
        manager = BackgroundCacheManager()
        
        # Add more segments than max_entries
        for i in range(7):  # More than max_entries (5)
            start_time = float(i)
            end_time = float(i + 5)
            cached_audio = self.test_dir / f"cached_audio_{i}.mp3"
            cached_video = self.test_dir / f"cached_video_{i}.mp4"
            
            cached_audio.write_bytes(f"cached audio {i}".encode())
            cached_video.write_bytes(f"cached video {i}".encode())
            
            manager.cache_segment(
                str(self.test_video), start_time, end_time,
                str(cached_audio), str(cached_video)
            )
            
            time.sleep(0.01)  # Ensure different timestamps
        
        # Check that only max_entries are kept
        self.assertEqual(len(manager._metadata), manager.max_entries)
        
        # Check that oldest entries are removed
        oldest_key = manager._get_cache_key(str(self.test_video), 0.0, 5.0)
        newest_key = manager._get_cache_key(str(self.test_video), 6.0, 11.0)
        
        self.assertNotIn(oldest_key, manager._metadata)  # Should be removed
        self.assertIn(newest_key, manager._metadata)     # Should be kept
    
    @patch('utils.background_cache.settings')
    def test_copy_cached_files(self, mock_settings):
        """Test copying cached files to target directory."""
        mock_settings.config = self.mock_settings
        
        manager = BackgroundCacheManager()
        
        # Create cached files
        cached_audio = self.test_dir / "cached_audio.mp3"
        cached_video = self.test_dir / "cached_video.mp4"
        target_dir = self.test_dir / "target"
        
        cached_audio.write_bytes(b"cached audio content")
        cached_video.write_bytes(b"cached video content")
        
        # Copy files
        target_audio, target_video = manager.copy_cached_files(
            str(cached_audio), str(cached_video), str(target_dir)
        )
        
        # Verify files were copied
        self.assertTrue(Path(target_audio).exists())
        self.assertTrue(Path(target_video).exists())
        self.assertEqual(Path(target_audio).read_bytes(), b"cached audio content")
        self.assertEqual(Path(target_video).read_bytes(), b"cached video content")
    
    @patch('utils.background_cache.settings')
    def test_clear_cache(self, mock_settings):
        """Test clearing the cache."""
        mock_settings.config = self.mock_settings
        
        manager = BackgroundCacheManager()
        
        # Add some cached segments
        for i in range(3):
            start_time = float(i)
            end_time = float(i + 5)
            cached_audio = self.test_dir / f"cached_audio_{i}.mp3"
            cached_video = self.test_dir / f"cached_video_{i}.mp4"
            
            cached_audio.write_bytes(f"cached audio {i}".encode())
            cached_video.write_bytes(f"cached video {i}".encode())
            
            manager.cache_segment(
                str(self.test_video), start_time, end_time,
                str(cached_audio), str(cached_video)
            )
        
        # Verify cache has entries
        self.assertGreater(len(manager._metadata), 0)
        self.assertTrue(self.metadata_file.exists())
        
        # Clear cache
        manager.clear_cache()
        
        # Verify cache is empty
        self.assertEqual(len(manager._metadata), 0)
        self.assertFalse(self.metadata_file.exists())
    
    @patch('utils.background_cache.settings')
    def test_get_cache_stats(self, mock_settings):
        """Test getting cache statistics."""
        mock_settings.config = self.mock_settings
        
        manager = BackgroundCacheManager()
        
        # Add a cached segment
        start_time = 10.0
        end_time = 20.0
        cached_audio = self.test_dir / "cached_audio.mp3"
        cached_video = self.test_dir / "cached_video.mp4"
        
        cached_audio.write_bytes(b"cached audio" * 100)  # ~1KB
        cached_video.write_bytes(b"cached video" * 1000)  # ~10KB
        
        manager.cache_segment(
            str(self.test_video), start_time, end_time,
            str(cached_audio), str(cached_video)
        )
        
        # Get stats
        stats = manager.get_cache_stats()
        
        self.assertTrue(stats["enabled"])
        self.assertEqual(stats["cache_dir"], str(self.cache_dir))
        self.assertEqual(stats["max_entries"], 5)
        self.assertEqual(stats["current_entries"], 1)
        self.assertGreater(stats["total_size_mb"], 0)
    
    @patch('utils.background_cache.settings')
    def test_thread_safety(self, mock_settings):
        """Test thread safety of cache operations."""
        mock_settings.config = self.mock_settings
        
        manager = BackgroundCacheManager()
        
        import threading
        
        def cache_worker(worker_id):
            """Worker function for threading test."""
            for i in range(10):
                start_time = float(worker_id * 10 + i)
                end_time = start_time + 5.0
                cached_audio = self.test_dir / f"cached_audio_{worker_id}_{i}.mp3"
                cached_video = self.test_dir / f"cached_video_{worker_id}_{i}.mp4"
                
                cached_audio.write_bytes(f"cached audio {worker_id}_{i}".encode())
                cached_video.write_bytes(f"cached video {worker_id}_{i}".encode())
                
                manager.cache_segment(
                    str(self.test_video), start_time, end_time,
                    str(cached_audio), str(cached_video)
                )
                
                # Try to retrieve
                manager.get_cached_segment(str(self.test_video), start_time, end_time)
        
        # Start multiple threads
        threads = []
        for worker_id in range(3):
            thread = threading.Thread(target=cache_worker, args=(worker_id,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Verify cache is in a consistent state
        self.assertLessEqual(len(manager._metadata), manager.max_entries)
        
        # Verify metadata file is valid JSON
        if self.metadata_file.exists():
            with open(self.metadata_file, 'r') as f:
                json.load(f)  # Should not raise exception


class TestGlobalCacheManager(unittest.TestCase):
    """Test cases for global cache manager functions."""
    
    def setUp(self):
        """Set up test environment."""
        reset_cache_manager()
    
    def test_get_cache_manager_singleton(self):
        """Test that get_cache_manager returns the same instance."""
        with patch('utils.background_cache.settings') as mock_settings:
            mock_settings.config = {
                "settings": {
                    "background": {
                        "cache": {
                            "enabled": False,
                            "directory": "test_cache",
                            "max_entries": 10
                        }
                    }
                }
            }
            
            manager1 = get_cache_manager()
            manager2 = get_cache_manager()
            
            self.assertIs(manager1, manager2)
    
    def test_reset_cache_manager(self):
        """Test reset_cache_manager function."""
        with patch('utils.background_cache.settings') as mock_settings:
            mock_settings.config = {
                "settings": {
                    "background": {
                        "cache": {
                            "enabled": False,
                            "directory": "test_cache",
                            "max_entries": 10
                        }
                    }
                }
            }
            
            manager1 = get_cache_manager()
            reset_cache_manager()
            manager2 = get_cache_manager()
            
            self.assertIsNot(manager1, manager2)


if __name__ == "__main__":
    unittest.main()