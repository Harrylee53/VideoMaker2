"""
Base adapter class for upload services.
"""

import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable, Dict, Optional, Any
from datetime import datetime, timedelta

from uploads.models import UploadJob, UploadStatus, UploadEvent
from uploads.exceptions import UploadException, NetworkError, QuotaExceededError


class BaseUploadAdapter(ABC):
    """
    Base class for platform-specific upload adapters.
    
    Provides common functionality for authentication, retries, progress tracking,
    and event emission.
    """
    
    def __init__(self, config: Dict[str, Any], event_callback: Optional[Callable] = None):
        """
        Initialize the adapter.
        
        Args:
            config: Platform-specific configuration
            event_callback: Optional callback for emitting events
        """
        self.config = config
        self.event_callback = event_callback
        self._authenticated = False
        self._auth_token = None
        self._token_expires_at = None
    
    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Return the platform name."""
        pass
    
    @abstractmethod
    def authenticate(self) -> bool:
        """
        Authenticate with the platform.
        
        Returns:
            True if authentication succeeded, False otherwise
            
        Raises:
            AuthenticationError: If authentication fails
        """
        pass
    
    @abstractmethod
    def refresh_token(self) -> bool:
        """
        Refresh authentication token.
        
        Returns:
            True if refresh succeeded, False otherwise
            
        Raises:
            TokenRefreshError: If token refresh fails
        """
        pass
    
    @abstractmethod
    def prepare_payload(self, job: UploadJob) -> Dict[str, Any]:
        """
        Prepare upload payload from job data.
        
        Args:
            job: Upload job containing video metadata
            
        Returns:
            Platform-specific payload dictionary
            
        Raises:
            ValidationError: If job data is invalid
        """
        pass
    
    @abstractmethod
    def upload(self, job: UploadJob) -> Dict[str, Any]:
        """
        Upload video to platform.
        
        Args:
            job: Upload job to process
            
        Returns:
            Dictionary with platform_id and platform_url
            
        Raises:
            UploadException: If upload fails
        """
        pass
    
    def upload_with_retry(self, job: UploadJob) -> Dict[str, Any]:
        """
        Upload video with automatic retry logic.
        
        Args:
            job: Upload job to process
            
        Returns:
            Dictionary with platform_id and platform_url
            
        Raises:
            UploadException: If all retries fail
        """
        import logging
        logger = logging.getLogger(__name__)
        
        logger.info(f"=== ADAPTER UPLOAD_WITH_RETRY START ===")
        logger.info(f"Job: {job.job_id} on {job.platform}")
        logger.info(f"  Status: {job.status.value}")
        logger.info(f"  Retry count: {job.retry_count}")
        logger.info(f"  Max retries: {job.max_retries}")
        logger.info(f"  Can retry: {job.can_retry}")
        
        last_exception = None
        retry_delay = 1  # Initial delay in seconds
        
        while job.can_retry or job.retry_count == 0:
            # Check if we should stop
            if hasattr(self, '_should_stop') and self._should_stop():
                logger.warning(f"Stopping job {job.job_id} - _should_stop returned True")
                logger.warning(f"  self.running: {getattr(self, 'running', 'not set')}")
                logger.warning(f"  job.status: {job.status.value}")
                raise UploadException("Upload stopped by user")
            
            logger.info(f"Starting attempt for job {job.job_id} (retry_count={job.retry_count})")
            
            try:
                # Ensure authentication
                if not self._authenticated or self._is_token_expired():
                    logger.info(f"Authentication needed for job {job.job_id}")
                    # Check stop before auth
                    if hasattr(self, '_should_stop') and self._should_stop():
                        logger.warning(f"Stopping job {job.job_id} during auth check")
                        raise UploadException("Upload stopped by user")
                    
                    self._emit_event("auth_start", job)
                    job.status = UploadStatus.AUTHENTICATING
                    if not self.authenticate():
                        raise AuthenticationError("Authentication failed", platform=job.platform)
                    self._emit_event("auth_success", job)
                
                logger.info(f"Attempting upload for job {job.job_id}")
                # Attempt upload
                result = self.upload(job)
                logger.info(f"Upload successful for job {job.job_id}: {result}")
                return result
                
            except QuotaExceededError as e:
                # Don't retry quota errors
                logger.error(f"Quota exceeded for job {job.job_id}: {e}")
                self._emit_event("quota_exceeded", job, {"error": str(e)})
                raise
                
            except NetworkError as e:
                if not e.retryable:
                    logger.error(f"Non-retryable network error for job {job.job_id}: {e}")
                    raise
                logger.warning(f"Retryable network error for job {job.job_id}: {e}")
                last_exception = e
                
            except UploadException as e:
                # Check if this is a stop signal
                if "stopped by user" in str(e).lower():
                    logger.warning(f"Upload stopped by user for job {job.job_id}")
                    raise
                logger.error(f"UploadException for job {job.job_id}: {e}")
                last_exception = e
                
            except Exception as e:
                # Check if this is a stop signal
                if "stopped" in str(e).lower():
                    logger.warning(f"Upload stopped by user for job {job.job_id}")
                    raise UploadException("Upload stopped by user")
                logger.error(f"Unexpected exception for job {job.job_id}: {e}", exc_info=True)
                last_exception = UploadException(str(e))
            
            # Check stop before retrying
            if hasattr(self, '_should_stop') and self._should_stop():
                logger.warning(f"Stopping job {job.job_id} before retry")
                raise UploadException("Upload stopped by user")
            
            # Increment retry counter
            job.increment_retry()
            
            if job.can_retry:
                logger.info(f"Retrying job {job.job_id} after {retry_delay}s (attempt {job.retry_count})")
                self._emit_event("retry", job, {
                    "retry_count": job.retry_count,
                    "max_retries": job.max_retries,
                    "delay": retry_delay
                })
                time.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, 60)  # Exponential backoff, max 60s
            else:
                logger.info(f"Job {job.job_id} exhausted all retries")
                break
        
        # All retries exhausted
        if last_exception:
            logger.error(f"Job {job.job_id} failed with: {last_exception}")
            raise last_exception
        logger.error(f"Job {job.job_id} failed after all retries")
        raise UploadException("Upload failed after all retries")
    
    def _is_token_expired(self) -> bool:
        """Check if authentication token is expired."""
        if self._token_expires_at is None:
            return True
        return datetime.now() >= self._token_expires_at
    
    def _read_token_file(self, path: str) -> Optional[str]:
        """
        Read token from file.
        
        Args:
            path: Path to token file
            
        Returns:
            Token string or None if file doesn't exist
        """
        token_path = Path(path)
        if token_path.exists():
            try:
                return token_path.read_text().strip()
            except Exception:
                return None
        return None
    
    def _write_token_file(self, path: str, token: str) -> bool:
        """
        Write token to file.
        
        Args:
            path: Path to token file
            token: Token string to write
            
        Returns:
            True if successful, False otherwise
        """
        try:
            token_path = Path(path)
            token_path.parent.mkdir(parents=True, exist_ok=True)
            token_path.write_text(token)
            return True
        except Exception:
            return False
    
    def _emit_event(self, event_type: str, job: UploadJob, data: Optional[Dict] = None):
        """
        Emit an event for the upload process.
        
        Args:
            event_type: Type of event
            job: Associated upload job
            data: Additional event data
        """
        if self.event_callback:
            event = UploadEvent(
                event_type=event_type,
                job_id=job.job_id,
                platform=job.platform,
                data=data or {}
            )
            self.event_callback(event)
    
    def validate_file(self, file_path: str) -> bool:
        """
        Validate video file exists and is readable.
        
        Args:
            file_path: Path to video file
            
        Returns:
            True if valid, False otherwise
        """
        path = Path(file_path)
        return path.exists() and path.is_file() and path.stat().st_size > 0
    
    def get_file_size(self, file_path: str) -> int:
        """
        Get size of video file in bytes.
        
        Args:
            file_path: Path to video file
            
        Returns:
            File size in bytes
        """
        return Path(file_path).stat().st_size
