"""Video utilities for metadata extraction and file monitoring."""

import os
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger("backend.video_utils")


def get_video_duration(file_path: Path) -> Optional[float]:
    """Extract video duration in seconds using ffprobe.
    
    Args:
        file_path: Path to video file
        
    Returns:
        Duration in seconds, or None if extraction fails
    """
    try:
        # Use ffprobe to get duration
        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(file_path)
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode == 0 and result.stdout.strip():
            return float(result.stdout.strip())
        
        return None
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError, ValueError, FileNotFoundError) as e:
        logger.warning(f"Failed to get video duration for {file_path}: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error getting video duration: {e}")
        return None


def get_video_file_size_mb(file_path: Path) -> Optional[float]:
    """Get video file size in megabytes.
    
    Args:
        file_path: Path to video file
        
    Returns:
        File size in MB, or None if file doesn't exist
    """
    try:
        if file_path.exists():
            size_bytes = file_path.stat().st_size
            return round(size_bytes / (1024 * 1024), 2)
        return None
    except Exception as e:
        logger.warning(f"Failed to get file size for {file_path}: {e}")
        return None


def watch_for_new_videos(directory: Path, baseline_time: float, timeout: int = 30) -> List[Path]:
    """Monitor directory for newly created video files.
    
    Args:
        directory: Directory to monitor
        baseline_time: Only return files created after this timestamp
        timeout: Maximum time to wait in seconds
        
    Returns:
        List of newly created .mp4 files
    """
    if not directory.exists():
        return []
    
    start_time = time.time()
    new_files = []
    
    while time.time() - start_time < timeout:
        # Find all .mp4 files created after baseline (searching subdirectories)
        for file_path in directory.rglob("*.mp4"):
            try:
                mtime = file_path.stat().st_mtime
                if mtime > baseline_time and file_path not in new_files:
                    new_files.append(file_path)
            except Exception:
                continue
        
        # If we found files, return them immediately
        if new_files:
            return new_files
        
        # Wait a bit before checking again
        time.sleep(1)
    
    return new_files


def extract_video_metadata(file_path: Path) -> Optional[Dict[str, Optional[object]]]:
    """Extract comprehensive metadata from a video file.
    
    Args:
        file_path: Path to video file
        
    Returns:
        Dictionary containing filename, size, duration, and creation time
    """
    if not file_path.exists():
        return None
    
    try:
        file_size_mb = get_video_file_size_mb(file_path)
        duration_seconds = get_video_duration(file_path)
        
        return {
            "filename": file_path.name,
            "file_size_mb": file_size_mb,
            "duration_seconds": duration_seconds,
            "created_at": file_path.stat().st_mtime,
            "path": str(file_path)
        }
    except Exception as e:
        logger.error(f"Failed to extract metadata from {file_path}: {e}")
        return None


def scan_results_directory(results_dir: Path) -> List[Dict[str, object]]:
    """Scan results directory for all video files and extract metadata.
    
    Args:
        results_dir: Path to results directory
        
    Returns:
        List of video metadata dictionaries
    """
    videos = []
    
    if not results_dir.exists():
        return videos
    
    try:
        # Scan subdirectories (subreddits)
        for subreddit_dir in results_dir.iterdir():
            if not subreddit_dir.is_dir():
                continue
            
            # Find all .mp4 files in subreddit directory
            for video_file in subreddit_dir.glob("*.mp4"):
                metadata = extract_video_metadata(video_file)
                if metadata:
                    metadata["subreddit"] = subreddit_dir.name
                    videos.append(metadata)
    
    except Exception as e:
        logger.error(f"Error scanning results directory: {e}")
    
    return videos