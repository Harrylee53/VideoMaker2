"""
Upload services package for multi-platform video uploads.

Provides a unified interface for uploading videos to YouTube, TikTok,
Instagram, and Facebook with OAuth authentication, resumable uploads,
retry logic, and progress tracking.
"""

from uploads.manager import UploadManager
from uploads.models import UploadJob, UploadStatus, UploadEvent, ErrorCategory, UploadProgress
from uploads.exceptions import (
    UploadException,
    AuthenticationError,
    NetworkError,
    QuotaExceededError,
    ValidationError,
    FileError,
    PlatformError,
    TokenRefreshError
)
from uploads.base import BaseUploadAdapter
from uploads.youtube import YouTubeAdapter
from uploads.tiktok import TikTokAdapter
from uploads.instagram import InstagramAdapter
from uploads.facebook import FacebookAdapter

__all__ = [
    # Manager
    "UploadManager",
    
    # Models
    "UploadJob",
    "UploadStatus",
    "UploadEvent",
    "ErrorCategory",
    "UploadProgress",
    
    # Exceptions
    "UploadException",
    "AuthenticationError",
    "NetworkError",
    "QuotaExceededError",
    "ValidationError",
    "FileError",
    "PlatformError",
    "TokenRefreshError",
    
    # Adapters
    "BaseUploadAdapter",
    "YouTubeAdapter",
    "TikTokAdapter",
    "InstagramAdapter",
    "FacebookAdapter",
]

__version__ = "1.0.0"
