"""
Upload services package for multi-platform video uploads.

Provides a unified interface for uploading videos to YouTube, TikTok,
Instagram, and Facebook with OAuth authentication, resumable uploads,
retry logic, and progress tracking.

Also includes credential automation for browser-driven credential retrieval.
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

_AUTOMATION_EXPORTS = {
    "CredentialAutomationManager",
    "CredentialFlow",
    "CredentialFlowStatus",
    "CredentialFlowResult",
    "CredentialFlowEvent",
    "get_automation_manager",
    "atomic_write_file",
    "persist_config_updates",
}

_FLOW_EXPORTS = {
    "YouTubeOAuthFlow",
    "TikTokCredentialFlow",
    "TikTokManualCredentialFlow",
    "FacebookCredentialFlow",
    "InstagramCredentialFlow",
}


def __getattr__(name):
    """Load optional browser automation only when explicitly requested."""
    if name in _AUTOMATION_EXPORTS:
        from uploads import credential_automation

        return getattr(credential_automation, name)
    if name in _FLOW_EXPORTS:
        from uploads import credential_flows

        return getattr(credential_flows, name)
    raise AttributeError(name)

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
    
    # Credential Automation
    "CredentialAutomationManager",
    "CredentialFlow",
    "CredentialFlowStatus",
    "CredentialFlowResult",
    "CredentialFlowEvent",
    "get_automation_manager",
    "atomic_write_file",
    "persist_config_updates",
    "YouTubeOAuthFlow",
    "TikTokCredentialFlow",
    "TikTokManualCredentialFlow",
    "FacebookCredentialFlow",
    "InstagramCredentialFlow",
]

__version__ = "1.0.0"
