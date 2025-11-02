import hashlib
import json
import os
import shutil
import threading
import time
from pathlib import Path
from typing import Dict, Optional, Tuple, Any
from dataclasses import dataclass, asdict
import logging

from utils import settings


def _safe_print(message: str, style: str = "") -> None:
    """Safe print function that doesn't rely on console settings."""
    try:
        from utils.console import print_substep
        print_substep(message, style=style)
    except Exception:
        # Fallback to regular print if console has issues
        print(message)


@dataclass
class CacheEntry:
    """Metadata for a cached background segment."""
    source_path: str
    source_mtime: float
    source_hash: str
    start_time: float
    end_time: float
    duration: float
    cached_audio_path: str
    cached_video_path: str
    created_at: float
    last_accessed: float


class BackgroundCacheManager:
    """Manages caching of trimmed background audio/video segments."""
    
    def __init__(self):
        self.cache_dir = Path(settings.config["settings"]["background"]["cache"]["directory"])
        self.max_entries = settings.config["settings"]["background"]["cache"]["max_entries"]
        self.enabled = settings.config["settings"]["background"]["cache"]["enabled"]
        self.metadata_file = self.cache_dir / "cache_metadata.json"
        self._lock = threading.RLock()
        self._metadata: Dict[str, CacheEntry] = {}
        
        if self.enabled:
            self._initialize_cache()
    
    def _initialize_cache(self) -> None:
        """Initialize cache directory and load metadata."""
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            self._load_metadata()
            self._cleanup_invalid_entries()
            self._enforce_max_entries()
        except Exception as e:
            _safe_print(f"Failed to initialize background cache: {e}", "yellow")
            self.enabled = False
    
    def _load_metadata(self) -> None:
        """Load cache metadata from file."""
        if self.metadata_file.exists():
            try:
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._metadata = {
                        key: CacheEntry(**entry) for key, entry in data.items()
                    }
            except Exception as e:
                _safe_print(f"Failed to load cache metadata: {e}", "yellow")
                self._metadata = {}
    
    def _save_metadata(self) -> None:
        """Save cache metadata to file."""
        try:
            with self._lock:
                data = {key: asdict(entry) for key, entry in self._metadata.items()}
                # Write to temporary file first, then rename to avoid corruption
                temp_file = self.metadata_file.with_suffix('.tmp')
                with open(temp_file, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                temp_file.replace(self.metadata_file)
        except Exception as e:
            _safe_print(f"Failed to save cache metadata: {e}", "yellow")
    
    def _get_file_hash(self, file_path: str) -> str:
        """Calculate SHA256 hash of file."""
        hash_sha256 = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                # Read file in chunks to handle large files
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_sha256.update(chunk)
            return hash_sha256.hexdigest()
        except Exception:
            return ""
    
    def _get_cache_key(self, source_path: str, start_time: float, end_time: float) -> str:
        """Generate cache key for a background segment."""
        path_hash = hashlib.md5(source_path.encode()).hexdigest()[:8]
        time_str = f"{start_time:.3f}_{end_time:.3f}"
        return f"{path_hash}_{time_str}"
    
    def _is_source_valid(self, entry: CacheEntry) -> bool:
        """Check if source file is still valid (exists and unchanged)."""
        try:
            source_path = Path(entry.source_path)
            if not source_path.exists():
                return False
            
            current_mtime = source_path.stat().st_mtime
            current_hash = self._get_file_hash(entry.source_path)
            
            return (abs(current_mtime - entry.source_mtime) < 1.0 and 
                   current_hash == entry.source_hash)
        except Exception:
            return False
    
    def _cleanup_invalid_entries(self) -> None:
        """Remove cache entries with invalid source files."""
        with self._lock:
            invalid_keys = []
            for key, entry in self._metadata.items():
                if not self._is_source_valid(entry):
                    invalid_keys.append(key)
                    # Remove cached files
                    try:
                        for cached_path in [entry.cached_audio_path, entry.cached_video_path]:
                            if Path(cached_path).exists():
                                os.remove(cached_path)
                    except Exception:
                        pass
            
            for key in invalid_keys:
                del self._metadata[key]
            
            if invalid_keys:
                self._save_metadata()
                _safe_print(f"Cleaned up {len(invalid_keys)} invalid cache entries", "blue")
    
    def _enforce_max_entries(self) -> None:
        """Remove oldest entries if cache exceeds max_entries."""
        if len(self._metadata) <= self.max_entries:
            return
        
        with self._lock:
            # Sort by last_accessed time (oldest first)
            sorted_entries = sorted(
                self._metadata.items(),
                key=lambda x: x[1].last_accessed
            )
            
            # Remove oldest entries
            entries_to_remove = len(self._metadata) - self.max_entries
            keys_to_remove = [key for key, _ in sorted_entries[:entries_to_remove]]
            
            for key in keys_to_remove:
                entry = self._metadata[key]
                # Remove cached files
                try:
                    for cached_path in [entry.cached_audio_path, entry.cached_video_path]:
                        if Path(cached_path).exists():
                            os.remove(cached_path)
                except Exception:
                    pass
                del self._metadata[key]
            
            if keys_to_remove:
                self._save_metadata()
                _safe_print(f"Removed {len(keys_to_remove)} oldest cache entries", "blue")
    
    def get_cached_segment(self, source_path: str, start_time: float, end_time: float) -> Optional[Tuple[str, str]]:
        """
        Get cached background segment if available.
        
        Returns:
            Tuple of (cached_audio_path, cached_video_path) if found, None otherwise.
        """
        if not self.enabled:
            return None
        
        cache_key = self._get_cache_key(source_path, start_time, end_time)
        
        with self._lock:
            if cache_key not in self._metadata:
                return None
            
            entry = self._metadata[cache_key]
            
            # Check if source file is still valid
            if not self._is_source_valid(entry):
                # Remove invalid entry
                del self._metadata[cache_key]
                self._save_metadata()
                return None
            
            # Check if cached files exist
            audio_path = Path(entry.cached_audio_path)
            video_path = Path(entry.cached_video_path)
            
            if not (audio_path.exists() and video_path.exists()):
                # Remove entry with missing files
                del self._metadata[cache_key]
                self._save_metadata()
                return None
            
            # Update last accessed time
            entry.last_accessed = time.time()
            self._save_metadata()
            
            _safe_print(f"Cache hit for background segment: {cache_key}", "green")
            return str(audio_path), str(video_path)
    
    def cache_segment(self, source_path: str, start_time: float, end_time: float, 
                     audio_path: str, video_path: str) -> None:
        """
        Cache a background segment.
        
        Args:
            source_path: Original background file path
            start_time: Start time of the segment
            end_time: End time of the segment
            audio_path: Path to the trimmed audio file
            video_path: Path to the trimmed video file
        """
        if not self.enabled:
            return
        
        try:
            source_stat = Path(source_path).stat()
            source_hash = self._get_file_hash(source_path)
            
            cache_key = self._get_cache_key(source_path, start_time, end_time)
            
            # Generate cached file paths
            audio_filename = f"{cache_key}_audio.mp3"
            video_filename = f"{cache_key}_video.mp4"
            cached_audio_path = str(self.cache_dir / audio_filename)
            cached_video_path = str(self.cache_dir / video_filename)
            
            # Copy files to cache directory
            shutil.copy2(audio_path, cached_audio_path)
            shutil.copy2(video_path, cached_video_path)
            
            # Create cache entry
            entry = CacheEntry(
                source_path=source_path,
                source_mtime=source_stat.st_mtime,
                source_hash=source_hash,
                start_time=start_time,
                end_time=end_time,
                duration=end_time - start_time,
                cached_audio_path=cached_audio_path,
                cached_video_path=cached_video_path,
                created_at=time.time(),
                last_accessed=time.time()
            )
            
            with self._lock:
                self._metadata[cache_key] = entry
                self._enforce_max_entries()
                self._save_metadata()
            
            _safe_print(f"Cached background segment: {cache_key}", "blue")
            
        except Exception as e:
            _safe_print(f"Failed to cache background segment: {e}", "yellow")
    
    def copy_cached_files(self, cached_audio_path: str, cached_video_path: str, 
                         target_dir: str) -> Tuple[str, str]:
        """
        Copy cached files to target directory.
        
        Returns:
            Tuple of (target_audio_path, target_video_path)
        """
        target_dir_path = Path(target_dir)
        target_dir_path.mkdir(parents=True, exist_ok=True)
        
        target_audio_path = target_dir_path / "background.mp3"
        target_video_path = target_dir_path / "background.mp4"
        
        try:
            shutil.copy2(cached_audio_path, target_audio_path)
            shutil.copy2(cached_video_path, target_video_path)
            return str(target_audio_path), str(target_video_path)
        except Exception as e:
            _safe_print(f"Failed to copy cached files: {e}", "red")
            raise
    
    def clear_cache(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            try:
                # Remove all cached files
                for entry in self._metadata.values():
                    for cached_path in [entry.cached_audio_path, entry.cached_video_path]:
                        if Path(cached_path).exists():
                            os.remove(cached_path)
                
                # Clear metadata
                self._metadata.clear()
                
                # Remove metadata file
                if self.metadata_file.exists():
                    self.metadata_file.unlink()
                
                _safe_print("Background cache cleared", "green")
            except Exception as e:
                _safe_print(f"Failed to clear cache: {e}", "red")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self._lock:
            return {
                "enabled": self.enabled,
                "cache_dir": str(self.cache_dir),
                "max_entries": self.max_entries,
                "current_entries": len(self._metadata),
                "total_size_mb": self._get_cache_size()
            }
    
    def _get_cache_size(self) -> float:
        """Calculate total cache size in MB."""
        total_size = 0
        try:
            for entry in self._metadata.values():
                for cached_path in [entry.cached_audio_path, entry.cached_video_path]:
                    if Path(cached_path).exists():
                        total_size += Path(cached_path).stat().st_size
            return total_size / (1024 * 1024)  # Convert to MB
        except Exception:
            return 0.0


# Global cache manager instance
_cache_manager: Optional[BackgroundCacheManager] = None


def get_cache_manager() -> BackgroundCacheManager:
    """Get the global cache manager instance."""
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = BackgroundCacheManager()
    return _cache_manager


def reset_cache_manager() -> None:
    """Reset the global cache manager instance (useful for testing)."""
    global _cache_manager
    _cache_manager = None