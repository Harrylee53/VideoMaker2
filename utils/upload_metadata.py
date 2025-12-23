"""
Upload metadata management for per-video upload settings and persistent storage.

This module provides functionality to:
- Store and retrieve per-video upload metadata
- Handle atomic file operations with backup creation
- Manage upload status and retry information
- Integrate with the upload workflow system
"""

import json
import logging
import os
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict, field
from enum import Enum

logger = logging.getLogger(__name__)


class UploadStatus(str, Enum):
    """Upload status enumeration."""
    PENDING = "pending"
    UPLOADING = "uploading"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PlatformStatus(str, Enum):
    """Platform-specific upload status."""
    NOT_STARTED = "not_started"
    QUEUED = "queued"
    UPLOADING = "uploading"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class PlatformUploadInfo:
    """Per-platform upload information."""
    status: PlatformStatus = PlatformStatus.NOT_STARTED
    progress: float = 0.0
    error_message: Optional[str] = None
    retry_count: int = 0
    last_attempt: Optional[str] = None
    platform_url: Optional[str] = None
    scheduled_time: Optional[str] = None
    
    # Per-platform override settings
    use_custom_settings: bool = False
    custom_title: str = ""
    custom_description: str = ""
    custom_hashtags: List[str] = field(default_factory=list)
    custom_visibility: str = ""
    custom_scheduled_time: Optional[str] = None


@dataclass
class VideoUploadMetadata:
    """Complete metadata for a video's upload settings and status."""
    # Basic video information
    video_path: str
    video_name: str
    video_size: int = 0
    created_at: str = ""
    
    # Upload settings
    title: str = ""
    description: str = ""
    hashtags: List[str] = field(default_factory=list)
    visibility: str = "private"
    max_retries: int = 3
    
    # Per-platform settings and status
    platforms: Dict[str, PlatformUploadInfo] = field(default_factory=dict)
    
    # Global scheduling
    scheduled_for: Optional[str] = None
    
    # Upload workflow
    status: UploadStatus = UploadStatus.PENDING
    total_platforms: int = 0
    completed_platforms: int = 0
    failed_platforms: int = 0
    last_updated: str = ""
    
    # Metadata version for future compatibility
    metadata_version: str = "1.0"
    
    def __post_init__(self):
        """Initialize default values after dataclass creation."""
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if not self.last_updated:
            self.last_updated = self.created_at
        
        # Initialize platform info for common platforms
        common_platforms = ["youtube", "tiktok", "instagram", "facebook"]
        for platform in common_platforms:
            if platform not in self.platforms:
                self.platforms[platform] = PlatformUploadInfo()
    
    def update_platform_status(self, platform: str, status: PlatformStatus, 
                              progress: float = 0.0, error_message: Optional[str] = None,
                              platform_url: Optional[str] = None):
        """Update status for a specific platform."""
        if platform not in self.platforms:
            self.platforms[platform] = PlatformUploadInfo()
        
        platform_info = self.platforms[platform]
        platform_info.status = status
        platform_info.progress = progress
        platform_info.error_message = error_message
        platform_info.last_attempt = datetime.now().isoformat()
        platform_info.platform_url = platform_url
        
        # Update overall status
        self._update_overall_status()
        self.last_updated = datetime.now().isoformat()
    
    def increment_retry(self, platform: str):
        """Increment retry count for a platform."""
        if platform in self.platforms:
            self.platforms[platform].retry_count += 1
            self.platforms[platform].last_attempt = datetime.now().isoformat()
    
    def get_platform_status(self, platform: str) -> PlatformStatus:
        """Get status for a specific platform."""
        if platform in self.platforms:
            return self.platforms[platform].status
        return PlatformStatus.NOT_STARTED
    
    def get_platform_progress(self, platform: str) -> float:
        """Get progress for a specific platform."""
        if platform in self.platforms:
            return self.platforms[platform].progress
        return 0.0
    
    def get_platform_error(self, platform: str) -> Optional[str]:
        """Get error message for a specific platform."""
        if platform in self.platforms:
            return self.platforms[platform].error_message
        return None
    
    def is_platform_completed(self, platform: str) -> bool:
        """Check if a platform upload is completed."""
        return self.get_platform_status(platform) == PlatformStatus.COMPLETED
    
    def is_platform_failed(self, platform: str) -> bool:
        """Check if a platform upload has failed."""
        return self.get_platform_status(platform) == PlatformStatus.FAILED
    
    def is_platform_cancelled(self, platform: str) -> bool:
        """Check if a platform upload has been cancelled."""
        return self.get_platform_status(platform) == PlatformStatus.CANCELLED
    
    def _update_overall_status(self):
        """Update the overall upload status based on platform statuses."""
        total_platforms = len([p for p in self.platforms.values() if p.status != PlatformStatus.NOT_STARTED])
        completed_platforms = len([p for p in self.platforms.values() if p.status == PlatformStatus.COMPLETED])
        failed_platforms = len([p for p in self.platforms.values() if p.status == PlatformStatus.FAILED])
        cancelled_platforms = len([p for p in self.platforms.values() if p.status == PlatformStatus.CANCELLED])
        
        self.total_platforms = total_platforms
        self.completed_platforms = completed_platforms
        self.failed_platforms = failed_platforms
        
        # Determine overall status
        if total_platforms == 0:
            self.status = UploadStatus.PENDING
        elif completed_platforms == total_platforms:
            self.status = UploadStatus.COMPLETED
        elif failed_platforms > 0 or cancelled_platforms > 0:
            self.status = UploadStatus.FAILED
        else:
            self.status = UploadStatus.UPLOADING


class UploadMetadataManager:
    """Manager for handling upload metadata persistence and operations."""
    
    def __init__(self, metadata_dir: Optional[str] = None):
        """
        Initialize the metadata manager.
        
        Args:
            metadata_dir: Directory to store metadata files. If None, uses default location.
        """
        if metadata_dir is None:
            metadata_dir = str(Path(__file__).parent.parent / "upload_metadata")
        
        self.metadata_dir = Path(metadata_dir)
        self.metadata_dir.mkdir(parents=True, exist_ok=True)
        
        # Thread lock for file operations
        self._file_lock = threading.Lock()
        
        # Cache for loaded metadata
        self._metadata_cache: Dict[str, VideoUploadMetadata] = {}
        
        logger.info(f"UploadMetadataManager initialized with directory: {self.metadata_dir}")
    
    def get_metadata_path(self, video_path: str) -> Path:
        """
        Get the metadata file path for a video.
        
        Args:
            video_path: Path to the video file
            
        Returns:
            Path to the metadata file
        """
        video_path_obj = Path(video_path)
        safe_name = self._sanitize_filename(video_path_obj.stem)
        metadata_filename = f"{safe_name}_upload_metadata.json"
        return self.metadata_dir / metadata_filename
    
    def _sanitize_filename(self, filename: str) -> str:
        """
        Sanitize filename for safe use in filesystem.
        
        Args:
            filename: Original filename
            
        Returns:
            Sanitized filename
        """
        # Remove or replace characters that are invalid in filenames
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '_')
        
        # Remove control characters
        filename = ''.join(c for c in filename if c.isprintable())
        
        # Limit length
        if len(filename) > 100:
            filename = filename[:100]
        
        return filename
    
    def save_metadata(self, metadata: VideoUploadMetadata) -> bool:
        """
        Save upload metadata to file with atomic operations and backup.
        
        Args:
            metadata: Metadata to save
            
        Returns:
            True if successful, False otherwise
        """
        metadata_path = self.get_metadata_path(metadata.video_path)
        
        try:
            with self._file_lock:
                # Create backup if file exists
                if metadata_path.exists():
                    backup_path = metadata_path.with_suffix(metadata_path.suffix + '.backup')
                    try:
                        shutil.copy2(metadata_path, backup_path)
                        logger.debug(f"Created backup: {backup_path}")
                    except Exception as e:
                        logger.warning(f"Failed to create backup for {metadata_path}: {e}")
                
                # Write to temporary file first
                temp_path = metadata_path.with_suffix(metadata_path.suffix + '.tmp')
                
                # Convert to dict and save
                metadata_dict = asdict(metadata)
                
                with open(temp_path, 'w', encoding='utf-8') as f:
                    json.dump(metadata_dict, f, indent=2, ensure_ascii=False)
                
                # Atomic move to final location
                temp_path.replace(metadata_path)
                
                # Update cache
                self._metadata_cache[metadata.video_path] = metadata
                
                logger.info(f"Saved metadata for {metadata.video_name}")
                return True
                
        except Exception as e:
            logger.error(f"Failed to save metadata for {metadata.video_path}: {e}")
            return False
    
    def load_metadata(self, video_path: str) -> Optional[VideoUploadMetadata]:
        """
        Load upload metadata from file.
        
        Args:
            video_path: Path to the video file
            
        Returns:
            VideoUploadMetadata instance or None if not found
        """
        # Check cache first
        if video_path in self._metadata_cache:
            return self._metadata_cache[video_path]
        
        metadata_path = self.get_metadata_path(video_path)
        
        try:
            with self._file_lock:
                if not metadata_path.exists():
                    return None
                
                with open(metadata_path, 'r', encoding='utf-8') as f:
                    metadata_dict = json.load(f)
                
                # Convert dict back to dataclass
                metadata = VideoUploadMetadata(**metadata_dict)
                
                # Handle nested PlatformUploadInfo objects
                platforms_dict = metadata_dict.get('platforms', {})
                metadata.platforms = {}
                for platform, platform_data in platforms_dict.items():
                    metadata.platforms[platform] = PlatformUploadInfo(**platform_data)
                
                # Update cache
                self._metadata_cache[video_path] = metadata
                
                logger.debug(f"Loaded metadata for {metadata.video_name}")
                return metadata
                
        except Exception as e:
            logger.error(f"Failed to load metadata for {video_path}: {e}")
            return None
    
    def delete_metadata(self, video_path: str) -> bool:
        """
        Delete upload metadata file.
        
        Args:
            video_path: Path to the video file
            
        Returns:
            True if successful, False otherwise
        """
        metadata_path = self.get_metadata_path(video_path)
        
        try:
            with self._file_lock:
                if metadata_path.exists():
                    metadata_path.unlink()
                
                # Remove from cache
                if video_path in self._metadata_cache:
                    del self._metadata_cache[video_path]
                
                logger.info(f"Deleted metadata for {video_path}")
                return True
                
        except Exception as e:
            logger.error(f"Failed to delete metadata for {video_path}: {e}")
            return False
    
    def get_all_metadata(self) -> List[VideoUploadMetadata]:
        """
        Get all metadata files in the metadata directory.
        
        Returns:
            List of VideoUploadMetadata instances
        """
        metadata_files = list(self.metadata_dir.glob("*_upload_metadata.json"))
        metadata_list = []
        
        for metadata_file in metadata_files:
            try:
                # Extract video path from metadata filename
                # Format: {sanitized_video_name}_upload_metadata.json
                base_name = metadata_file.stem.replace('_upload_metadata', '')
                
                # Try to find the actual video file
                # This is a best-effort approach - in practice, you might want to store
                # the video path in the metadata file itself for more reliability
                video_path = self._find_video_for_metadata(base_name)
                
                if video_path:
                    metadata = self.load_metadata(video_path)
                    if metadata:
                        metadata_list.append(metadata)
                        
            except Exception as e:
                logger.warning(f"Failed to load metadata from {metadata_file}: {e}")
        
        return metadata_list
    
    def _find_video_for_metadata(self, base_name: str) -> Optional[str]:
        """
        Find the video file corresponding to a metadata file.
        This is a best-effort approach that searches common video directories.
        
        Args:
            base_name: Base name from metadata file
            
        Returns:
            Path to video file or None
        """
        # Common video directories to search
        video_dirs = [
            Path(__file__).parent.parent / "results",
            Path(__file__).parent.parent / "compilations",
            Path.home() / "Videos",
        ]
        
        video_extensions = ['.mp4', '.mov', '.mkv', '.avi', '.webm']
        
        for video_dir in video_dirs:
            if not video_dir.exists():
                continue
                
            for ext in video_extensions:
                video_path = video_dir / f"{base_name}{ext}"
                if video_path.exists():
                    return str(video_path)
        
        # If we can't find the exact match, return None
        # In practice, you might want to store the video path in the metadata
        return None
    
    def update_platform_status(self, video_path: str, platform: str, 
                              status: PlatformStatus, progress: float = 0.0,
                              error_message: Optional[str] = None,
                              platform_url: Optional[str] = None) -> bool:
        """
        Update platform-specific upload status.
        
        Args:
            video_path: Path to the video file
            platform: Platform name
            status: New status
            progress: Progress percentage (0.0-100.0)
            error_message: Optional error message
            platform_url: Optional platform URL
            
        Returns:
            True if successful, False otherwise
        """
        metadata = self.load_metadata(video_path)
        if not metadata:
            logger.warning(f"No metadata found for {video_path}")
            return False
        
        metadata.update_platform_status(platform, status, progress, error_message, platform_url)
        return self.save_metadata(metadata)
    
    def increment_retry_count(self, video_path: str, platform: str) -> bool:
        """
        Increment retry count for a platform.
        
        Args:
            video_path: Path to the video file
            platform: Platform name
            
        Returns:
            True if successful, False otherwise
        """
        metadata = self.load_metadata(video_path)
        if not metadata:
            return False
        
        metadata.increment_retry(platform)
        return self.save_metadata(metadata)
    
    def get_upload_summary(self) -> Dict[str, Any]:
        """
        Get a summary of all upload metadata.
        
        Returns:
            Dictionary with upload statistics
        """
        all_metadata = self.get_all_metadata()
        
        summary = {
            'total_videos': len(all_metadata),
            'status_counts': {
                'pending': 0,
                'uploading': 0,
                'completed': 0,
                'failed': 0,
                'cancelled': 0
            },
            'platform_stats': {},
            'recent_activity': []
        }
        
        for metadata in all_metadata:
            # Count overall status
            summary['status_counts'][metadata.status.value] += 1
            
            # Count platform stats
            for platform, platform_info in metadata.platforms.items():
                if platform not in summary['platform_stats']:
                    summary['platform_stats'][platform] = {
                        'total': 0,
                        'completed': 0,
                        'failed': 0,
                        'cancelled': 0,
                        'uploading': 0
                    }
                
                summary['platform_stats'][platform]['total'] += 1
                
                if platform_info.status == PlatformStatus.COMPLETED:
                    summary['platform_stats'][platform]['completed'] += 1
                elif platform_info.status == PlatformStatus.FAILED:
                    summary['platform_stats'][platform]['failed'] += 1
                elif platform_info.status == PlatformStatus.CANCELLED:
                    summary['platform_stats'][platform]['cancelled'] += 1
                elif platform_info.status == PlatformStatus.UPLOADING:
                    summary['platform_stats'][platform]['uploading'] += 1
            
            # Add recent activity (last updated within last 24 hours)
            try:
                last_updated = datetime.fromisoformat(metadata.last_updated)
                if (datetime.now() - last_updated).days < 1:
                    summary['recent_activity'].append({
                        'video_name': metadata.video_name,
                        'status': metadata.status.value,
                        'last_updated': metadata.last_updated,
                        'completed_platforms': metadata.completed_platforms,
                        'total_platforms': metadata.total_platforms
                    })
            except (ValueError, TypeError):
                pass
        
        # Sort recent activity by last updated time
        summary['recent_activity'].sort(key=lambda x: x['last_updated'], reverse=True)
        
        return summary
    
    def cleanup_old_metadata(self, days_old: int = 30) -> int:
        """
        Clean up metadata files older than specified days.
        
        Args:
            days_old: Number of days after which to clean up metadata
            
        Returns:
            Number of files cleaned up
        """
        cutoff_date = datetime.now().timestamp() - (days_old * 24 * 3600)
        cleaned_count = 0
        
        metadata_files = list(self.metadata_dir.glob("*_upload_metadata.json"))
        
        for metadata_file in metadata_files:
            try:
                # Check file modification time
                if metadata_file.stat().st_mtime < cutoff_date:
                    # Load metadata to check creation date
                    with open(metadata_file, 'r', encoding='utf-8') as f:
                        metadata_dict = json.load(f)
                    
                    created_at = metadata_dict.get('created_at')
                    if created_at:
                        try:
                            created_date = datetime.fromisoformat(created_at)
                            if (datetime.now() - created_date).days > days_old:
                                # Remove from cache
                                video_path = metadata_dict.get('video_path')
                                if video_path and video_path in self._metadata_cache:
                                    del self._metadata_cache[video_path]
                                
                                # Delete file
                                metadata_file.unlink()
                                cleaned_count += 1
                                logger.info(f"Cleaned up old metadata: {metadata_file}")
                        except (ValueError, TypeError):
                            # If we can't parse the date, skip this file
                            continue
                            
            except Exception as e:
                logger.warning(f"Failed to check metadata file {metadata_file}: {e}")
        
        logger.info(f"Cleaned up {cleaned_count} old metadata files")
        return cleaned_count
    
    def export_metadata(self, export_path: str) -> bool:
        """
        Export all metadata to a single JSON file.
        
        Args:
            export_path: Path to export file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            all_metadata = self.get_all_metadata()
            export_data = {
                'export_date': datetime.now().isoformat(),
                'metadata_version': '1.0',
                'videos': [asdict(metadata) for metadata in all_metadata]
            }
            
            # Convert PlatformUploadInfo objects to dicts
            for video_data in export_data['videos']:
                platforms_dict = video_data.get('platforms', {})
                video_data['platforms'] = {}
                for platform, platform_data in platforms_dict.items():
                    video_data['platforms'][platform] = dict(platform_data)
            
            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Exported {len(all_metadata)} metadata entries to {export_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to export metadata to {export_path}: {e}")
            return False
    
    def import_metadata(self, import_path: str) -> bool:
        """
        Import metadata from a JSON file.
        
        Args:
            import_path: Path to import file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with open(import_path, 'r', encoding='utf-8') as f:
                import_data = json.load(f)
            
            videos_data = import_data.get('videos', [])
            
            for video_data in videos_data:
                # Convert platforms dict back to PlatformUploadInfo objects
                platforms_dict = video_data.get('platforms', {})
                video_data['platforms'] = {}
                for platform, platform_data in platforms_dict.items():
                    video_data['platforms'][platform] = PlatformUploadInfo(**platform_data)
                
                # Create metadata object
                metadata = VideoUploadMetadata(**video_data)
                
                # Save to file
                self.save_metadata(metadata)
            
            logger.info(f"Imported {len(videos_data)} metadata entries from {import_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to import metadata from {import_path}: {e}")
            return False


# Convenience functions for common operations

def create_video_metadata(video_path: str, title: str = "", description: str = "", 
                         hashtags: List[str] = None, visibility: str = "private",
                         max_retries: int = 3, scheduled_for: Optional[str] = None) -> VideoUploadMetadata:
    """
    Create a new video upload metadata object.
    
    Args:
        video_path: Path to the video file
        title: Video title
        description: Video description
        hashtags: List of hashtags
        visibility: Visibility setting
        max_retries: Maximum retry count
        scheduled_for: Scheduled upload time (ISO format)
        
    Returns:
        VideoUploadMetadata instance
    """
    video_path_obj = Path(video_path)
    
    # Get video size if file exists
    video_size = 0
    if video_path_obj.exists():
        video_size = video_path_obj.stat().st_size
    
    metadata = VideoUploadMetadata(
        video_path=str(video_path),
        video_name=video_path_obj.name,
        video_size=video_size,
        title=title,
        description=description,
        hashtags=hashtags or [],
        visibility=visibility,
        max_retries=max_retries,
        scheduled_for=scheduled_for
    )
    
    return metadata


def get_metadata_manager() -> UploadMetadataManager:
    """
    Get a singleton instance of the metadata manager.
    
    Returns:
        UploadMetadataManager instance
    """
    if not hasattr(get_metadata_manager, '_instance'):
        get_metadata_manager._instance = UploadMetadataManager()
    return get_metadata_manager._instance


# Example usage and testing functions

def example_usage():
    """Example of how to use the upload metadata system."""
    
    # Create metadata manager
    manager = get_metadata_manager()
    
    # Create new metadata
    metadata = create_video_metadata(
        video_path="/path/to/video.mp4",
        title="My Awesome Video",
        description="This is a great video",
        hashtags=["#funny", "#viral"],
        visibility="public",
        max_retries=5,
        scheduled_for="2024-01-01T12:00:00"
    )
    
    # Save metadata
    manager.save_metadata(metadata)
    
    # Update platform status
    manager.update_platform_status(
        video_path="/path/to/video.mp4",
        platform="youtube",
        status=PlatformStatus.UPLOADING,
        progress=50.0
    )
    
    # Increment retry
    manager.increment_retry_count("/path/to/video.mp4", "tiktok")
    
    # Get summary
    summary = manager.get_upload_summary()
    print(f"Total videos: {summary['total_videos']}")
    
    # Cleanup old metadata
    cleaned = manager.cleanup_old_metadata(days_old=7)
    print(f"Cleaned up {cleaned} old metadata files")


if __name__ == "__main__":
    example_usage()
