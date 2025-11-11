"""
Custom exceptions for upload operations.
"""

from typing import Optional
from uploads.models import ErrorCategory


class UploadException(Exception):
    """Base exception for upload operations."""
    
    def __init__(self, message: str, category: ErrorCategory = ErrorCategory.UNKNOWN):
        super().__init__(message)
        self.category = category


class AuthenticationError(UploadException):
    """Authentication failed."""
    
    def __init__(self, message: str, platform: Optional[str] = None):
        super().__init__(message, ErrorCategory.AUTHENTICATION)
        self.platform = platform


class NetworkError(UploadException):
    """Network-related error."""
    
    def __init__(self, message: str, retryable: bool = True):
        super().__init__(message, ErrorCategory.NETWORK)
        self.retryable = retryable


class QuotaExceededError(UploadException):
    """API quota exceeded."""
    
    def __init__(self, message: str, retry_after: Optional[int] = None):
        super().__init__(message, ErrorCategory.QUOTA)
        self.retry_after = retry_after


class ValidationError(UploadException):
    """Validation error for upload data."""
    
    def __init__(self, message: str, field: Optional[str] = None):
        super().__init__(message, ErrorCategory.VALIDATION)
        self.field = field


class FileError(UploadException):
    """File-related error."""
    
    def __init__(self, message: str, file_path: Optional[str] = None):
        super().__init__(message, ErrorCategory.FILE)
        self.file_path = file_path


class PlatformError(UploadException):
    """Platform-specific error."""
    
    def __init__(self, message: str, platform: str, error_code: Optional[str] = None):
        super().__init__(message, ErrorCategory.PLATFORM)
        self.platform = platform
        self.error_code = error_code


class TokenRefreshError(AuthenticationError):
    """Failed to refresh authentication token."""
    
    def __init__(self, message: str, platform: Optional[str] = None):
        super().__init__(message, platform)
