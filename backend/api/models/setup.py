"""Models for redacted first-run setup readiness."""

from typing import Dict, List, Literal

from pydantic import BaseModel, Field


class SetupStep(BaseModel):
    """One user-actionable setup requirement."""

    id: str
    label: str
    required: bool
    configured: bool
    status: Literal["complete", "action_required", "optional"]
    message: str
    target: str


class SetupCapabilities(BaseModel):
    """Capabilities enabled by the current redacted configuration state."""

    create: bool = False
    preview: bool = False
    publish: Dict[str, bool] = Field(default_factory=dict)
    tools: Dict[str, bool] = Field(default_factory=dict)


class SetupStatusResponse(BaseModel):
    """Safe setup response containing flags only, never credential values."""

    ready: bool
    first_run: bool
    steps: List[SetupStep]
    capabilities: SetupCapabilities
    version: str
