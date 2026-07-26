"""Contracts for persistent batch creation and publishing campaigns."""

from datetime import datetime
from string import Formatter
from typing import Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from backend.api.models.upload import SUPPORTED_UPLOAD_PLATFORMS


ALLOWED_TEMPLATE_FIELDS = {"index", "subreddit"}


def validate_content_template(value: str) -> str:
    """Accept only the placeholders that the campaign renderer can supply."""
    try:
        parsed = Formatter().parse(value)
        for _, field_name, format_spec, conversion in parsed:
            if field_name is None:
                continue
            if field_name not in ALLOWED_TEMPLATE_FIELDS:
                allowed = ", ".join(f"{{{name}}}" for name in sorted(ALLOWED_TEMPLATE_FIELDS))
                raise ValueError(f"unsupported placeholder {{{field_name}}}; use only {allowed}")
            if format_spec or conversion:
                raise ValueError("template formatting and conversions are not supported")
    except ValueError as error:
        if "unsupported placeholder" in str(error) or "not supported" in str(error):
            raise
        raise ValueError("template contains unmatched braces") from error
    return value


class CampaignCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    subreddit: str = Field(..., min_length=2, max_length=100)
    video_count: int = Field(default=7, ge=1, le=100)
    start_at: datetime
    cadence: str = Field(default="daily")
    timezone: str = Field(default="UTC", max_length=80)
    platforms: List[str] = Field(default_factory=list)
    accounts: Dict[str, str] = Field(default_factory=dict)
    title_template: str = Field(default="{subreddit} story #{index}", max_length=500)
    description_template: str = Field(default="From r/{subreddit}", max_length=10_000)
    tags: List[str] = Field(default_factory=list)
    max_parallel: int = Field(default=1, ge=1, le=4)
    auto_start_uploads: bool = True
    hardware_acceleration: str = Field(default="auto", pattern="^(auto|cpu|nvidia|amd)$")

    _validate_title_template = field_validator("title_template")(validate_content_template)
    _validate_description_template = field_validator("description_template")(validate_content_template)

    @field_validator("cadence")
    @classmethod
    def validate_cadence(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in {"daily", "weekdays", "weekly"}:
            raise ValueError("cadence must be daily, weekdays, or weekly")
        return value

    @field_validator("start_at")
    @classmethod
    def validate_start_at(cls, value: datetime) -> datetime:
        comparable = value if value.tzinfo else value.replace(tzinfo=datetime.now().astimezone().tzinfo)
        if comparable.astimezone().timestamp() <= datetime.now().astimezone().timestamp():
            raise ValueError("start_at must be in the future")
        return value

    @field_validator("platforms")
    @classmethod
    def validate_platforms(cls, value: List[str]) -> List[str]:
        cleaned = list(dict.fromkeys(item.strip().lower() for item in value))
        invalid = set(cleaned) - SUPPORTED_UPLOAD_PLATFORMS
        if invalid:
            raise ValueError(f"unsupported platforms: {', '.join(sorted(invalid))}")
        return cleaned


class CampaignUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    title_template: Optional[str] = Field(None, max_length=500)
    description_template: Optional[str] = Field(None, max_length=10_000)
    tags: Optional[List[str]] = None

    _validate_title_template = field_validator("title_template")(validate_content_template)
    _validate_description_template = field_validator("description_template")(validate_content_template)
