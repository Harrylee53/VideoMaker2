"""Audio utility functions using ffmpeg/ffprobe for duration detection."""

import subprocess
import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("backend.audio_utils")

def get_audio_duration(file_path: str) -> Optional[float]:
    """Get the actual duration of an audio file using ffprobe."""
    try:
        path = Path(file_path)
        if not path.exists():
            logger.warning(f"Audio file not found: {file_path}")
            return None
            
        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "json",
            str(path)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        duration = float(data["format"]["duration"])
        
        logger.debug(f"Audio duration for {file_path}: {duration}s")
        return duration
        
    except subprocess.CalledProcessError as e:
        logger.error(f"ffprobe failed for {file_path}: {e}")
        return None
    except Exception as e:
        logger.error(f"Error getting audio duration for {file_path}: {e}")
        return None

def get_video_duration(file_path: str) -> Optional[float]:
    """Get the actual duration of a video file using ffprobe."""
    try:
        path = Path(file_path)
        if not path.exists():
            logger.warning(f"Video file not found: {file_path}")
            return None
            
        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "json",
            str(path)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        duration = float(data["format"]["duration"])
        
        logger.debug(f"Video duration for {file_path}: {duration}s")
        return duration
        
    except subprocess.CalledProcessError as e:
        logger.error(f"ffprobe failed for {file_path}: {e}")
        return None
    except Exception as e:
        logger.error(f"Error getting video duration for {file_path}: {e}")
        return None

def format_duration(seconds: Optional[float]) -> Optional[str]:
    """Format duration in seconds to a human-readable string."""
    if seconds is None:
        return None
        
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes}:{secs:02d}"