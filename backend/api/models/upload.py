"""Typed request and response models for the upload API."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


SUPPORTED_UPLOAD_PLATFORMS = {"youtube", "tiktok", "instagram", "facebook"}


class UploadQueueRequest(BaseModel):
    """Queue one or more library videos for selected platforms."""

    video_ids: List[str] = Field(..., min_length=1)
    platforms: List[str] = Field(..., min_length=1)
    accounts: Dict[str, str] = Field(default_factory=dict)
    title: Optional[str] = Field(None, max_length=500)
    description: Optional[str] = Field(None, max_length=10_000)
    tags: Optional[List[str]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    metadata_by_video: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    scheduled_time: Optional[datetime] = None
    scheduled_times: Dict[str, datetime] = Field(default_factory=dict)

    @field_validator("video_ids")
    @classmethod
    def validate_video_ids(cls, value: List[str]) -> List[str]:
        cleaned: List[str] = []
        for raw_video_id in value:
            video_id = str(raw_video_id).strip()
            if not video_id or any(part in video_id for part in ("..", "\\", "/")):
                raise ValueError("video_ids contains an invalid video identifier")
            if video_id not in cleaned:
                cleaned.append(video_id)
        if not cleaned:
            raise ValueError("video_ids must contain at least one identifier")
        return cleaned

    @field_validator("platforms")
    @classmethod
    def validate_platforms(cls, value: List[str]) -> List[str]:
        cleaned = list(dict.fromkeys(str(platform).strip().lower() for platform in value))
        invalid = sorted(set(cleaned) - SUPPORTED_UPLOAD_PLATFORMS)
        if invalid:
            raise ValueError(f"unsupported upload platforms: {', '.join(invalid)}")
        if not cleaned:
            raise ValueError("platforms must contain at least one platform")
        return cleaned

    @field_validator("accounts")
    @classmethod
    def validate_accounts(cls, value: Dict[str, str]) -> Dict[str, str]:
        cleaned: Dict[str, str] = {}
        for raw_platform, raw_account_id in value.items():
            platform = str(raw_platform).strip().lower()
            account_id = str(raw_account_id).strip().lower()
            if platform not in SUPPORTED_UPLOAD_PLATFORMS:
                raise ValueError(f"unsupported account platform: {platform}")
            if not account_id or any(character not in "abcdefghijklmnopqrstuvwxyz0123456789_-" for character in account_id):
                raise ValueError("accounts contains an invalid account identifier")
            cleaned[platform] = account_id
        return cleaned

    @field_validator("scheduled_time")
    @classmethod
    def validate_scheduled_time(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return None
        comparison_value = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        if comparison_value <= datetime.now(timezone.utc):
            raise ValueError("scheduled_time must be in the future")
        return value

    @field_validator("scheduled_times")
    @classmethod
    def validate_scheduled_times(cls, value: Dict[str, datetime]) -> Dict[str, datetime]:
        now = datetime.now(timezone.utc)
        for video_id, scheduled_time in value.items():
            if not video_id or any(part in video_id for part in ("..", "\\", "/")):
                raise ValueError("scheduled_times contains an invalid video identifier")
            comparison_value = (
                scheduled_time
                if scheduled_time.tzinfo
                else scheduled_time.replace(tzinfo=timezone.utc)
            )
            if comparison_value <= now:
                raise ValueError("scheduled_times must contain future dates")
        return value


class PublishOptimizationRequest(BaseModel):
    """Inputs for local, editable publishing recommendations."""

    video_ids: List[str] = Field(..., min_length=1, max_length=50)
    timezone: str = Field(default="UTC", min_length=1, max_length=100)

    @field_validator("video_ids")
    @classmethod
    def validate_optimization_video_ids(cls, value: List[str]) -> List[str]:
        return UploadQueueRequest.validate_video_ids(value)


class UploadWorkerRequest(BaseModel):
    """Configure how many upload workers to start."""

    num_workers: int = Field(default=1, ge=1, le=8)


class UploadJobResponse(BaseModel):
    """Stable serialized upload job representation."""

    job_id: str
    video_id: Optional[str] = None
    platform: str
    account_id: Optional[str] = None
    account_name: Optional[str] = None
    video_path: str
    title: str
    status: str
    progress: Dict[str, Any]
    retry_count: int
    error_message: Optional[str] = None
    schedule_time: Optional[str] = None
    dispatch_mode: str
    platform_id: Optional[str] = None
    platform_url: Optional[str] = None


class UploadStatusResponse(BaseModel):
    """Canonical upload state returned after reads and mutations."""

    jobs: List[UploadJobResponse]
    statistics: Dict[str, Any]
    running: bool
    workers_alive: int


class UploadActionResponse(BaseModel):
    """Response for worker and cancellation actions."""

    success: bool
    message: str
    status: UploadStatusResponse
