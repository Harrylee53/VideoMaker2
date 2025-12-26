"""Configuration models."""

from typing import Dict, Any
from pydantic import BaseModel, Field


class ConfigResponse(BaseModel):
    """Configuration data response."""
    version: str = Field(..., description="Config version")
    settings: Dict[str, Any] = Field(default_factory=dict, description="Configuration settings")
    credentials_configured: Dict[str, bool] = Field(
        default_factory=dict, 
        description="Which platform credentials are configured"
    )


class ConfigUpdateRequest(BaseModel):
    """Request to update configuration."""
    section: str = Field(..., description="Config section to update")
    data: Dict[str, Any] = Field(..., description="Configuration data")


class CredentialSetRequest(BaseModel):
    """Request to set platform credentials."""
    platform: str = Field(..., description="Platform name")
    credentials: Dict[str, str] = Field(..., description="Credential data")
