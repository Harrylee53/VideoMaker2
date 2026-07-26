"""Configuration models."""

from typing import Any, Dict, List
from pydantic import BaseModel, Field


class ConfigResponse(BaseModel):
    """Configuration data response."""
    version: str = Field(..., description="Config version")
    settings: Dict[str, Any] = Field(default_factory=dict, description="Configuration settings")
    credentials_configured: Dict[str, bool] = Field(
        default_factory=dict, 
        description="Which platform credentials are configured"
    )
    background_video_options: List[Dict[str, Any]] = Field(default_factory=list)
    background_audio_options: List[Dict[str, Any]] = Field(default_factory=list)


class ConfigUpdateRequest(BaseModel):
    """Request to update configuration."""
    section: str = Field(..., description="Config section to update")
    data: Dict[str, Any] = Field(..., description="Configuration data")


class CredentialSetRequest(BaseModel):
    """Request to set platform credentials."""
    credentials: Dict[str, str] = Field(..., description="Credential data")


class AccountSetRequest(BaseModel):
    """Create or update a named write-only platform account."""

    name: str = Field(..., min_length=1, max_length=80)
    credentials: Dict[str, str] = Field(default_factory=dict)
    make_default: bool = False
