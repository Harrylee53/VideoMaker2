"""
Data models for upload jobs and status tracking.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any


class UploadStatus(Enum):
    """Status of an upload job."""
    PENDING = "pending"
    AUTHENTICATING = "authenticating"
    PREPARING = "preparing"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    CANCELLED = "cancelled"


class ErrorCategory(Enum):
    """Categories of upload errors."""
    AUTHENTICATION = "authentication"
    NETWORK = "network"
    QUOTA = "quota"
    VALIDATION = "validation"
    FILE = "file"
    PLATFORM = "platform"
    UNKNOWN = "unknown"


@dataclass
class UploadProgress:
    """Progress information for an upload."""
    bytes_uploaded: int = 0
    bytes_total: int = 0
    percentage: float = 0.0
    status_message: str = ""
    
    @property
    def is_complete(self) -> bool:
        """Check if upload is complete."""
        return self.bytes_uploaded >= self.bytes_total > 0


@dataclass
class UploadJob:
    """Represents a video upload job."""
    job_id: str
    platform: str
    video_path: str
    title: str
    description: str
    tags: List[str] = field(default_factory=list)
    visibility: str = "private"
    schedule_time: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    status: UploadStatus = UploadStatus.PENDING
    progress: UploadProgress = field(default_factory=UploadProgress)
    error_message: Optional[str] = None
    error_category: Optional[ErrorCategory] = None
    retry_count: int = 0
    max_retries: int = 3
    
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    
    platform_id: Optional[str] = None
    platform_url: Optional[str] = None
    
    def update_progress(self, bytes_uploaded: int, bytes_total: int, message: str = ""):
        """Update upload progress."""
        self.progress.bytes_uploaded = bytes_uploaded
        self.progress.bytes_total = bytes_total
        if bytes_total > 0:
            self.progress.percentage = (bytes_uploaded / bytes_total) * 100
        self.progress.status_message = message
        self.updated_at = datetime.now()
    
    def mark_completed(self, platform_id: str, platform_url: str):
        """Mark job as completed."""
        self.status = UploadStatus.COMPLETED
        self.platform_id = platform_id
        self.platform_url = platform_url
        self.completed_at = datetime.now()
        self.updated_at = datetime.now()
    
    def mark_failed(self, error_message: str, error_category: ErrorCategory):
        """Mark job as failed."""
        self.status = UploadStatus.FAILED
        self.error_message = error_message
        self.error_category = error_category
        self.updated_at = datetime.now()
    
    def increment_retry(self):
        """Increment retry counter and update status."""
        self.retry_count += 1
        self.status = UploadStatus.RETRYING
        self.updated_at = datetime.now()
    
    @property
    def can_retry(self) -> bool:
        """Check if job can be retried."""
        return self.retry_count < self.max_retries
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert job to dictionary."""
        return {
            "job_id": self.job_id,
            "platform": self.platform,
            "video_path": self.video_path,
            "title": self.title,
            "description": self.description,
            "tags": self.tags,
            "visibility": self.visibility,
            "schedule_time": self.schedule_time.isoformat() if self.schedule_time else None,
            "metadata": self.metadata,
            "status": self.status.value,
            "progress": {
                "bytes_uploaded": self.progress.bytes_uploaded,
                "bytes_total": self.progress.bytes_total,
                "percentage": self.progress.percentage,
                "status_message": self.progress.status_message,
            },
            "error_message": self.error_message,
            "error_category": self.error_category.value if self.error_category else None,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "platform_id": self.platform_id,
            "platform_url": self.platform_url,
        }


@dataclass
class UploadEvent:
    """Event emitted during upload process."""
    event_type: str
    job_id: str
    platform: str
    timestamp: datetime = field(default_factory=datetime.now)
    data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert event to dictionary."""
        return {
            "event_type": self.event_type,
            "job_id": self.job_id,
            "platform": self.platform,
            "timestamp": self.timestamp.isoformat(),
            "data": self.data,
        }
