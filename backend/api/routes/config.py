"""Configuration endpoints."""

from fastapi import APIRouter, Request

from backend.api.models.config import ConfigResponse, ConfigUpdateRequest, CredentialSetRequest

router = APIRouter(tags=["config"])


@router.get("/config", response_model=ConfigResponse)
async def get_config(request: Request):
    service = request.app.state.config_service
    data = await service.get_config()
    return ConfigResponse(**data)


@router.patch("/config", response_model=dict)
async def update_config(payload: ConfigUpdateRequest, request: Request):
    service = request.app.state.config_service
    return await service.update_config(payload.section, payload.data)


@router.post("/credentials/{platform}", response_model=dict)
async def set_platform_credentials(platform: str, payload: CredentialSetRequest, request: Request):
    service = request.app.state.config_service
    return await service.set_credentials(platform, payload.credentials)


@router.get("/credentials", response_model=dict)
async def check_credentials(request: Request):
    service = request.app.state.config_service
    data = await service.get_config()
    return data.get("credentials_configured", {})
