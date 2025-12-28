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


@router.get("/credentials")
async def get_credentials_status(request: Request):
    service = request.app.state.config_service
    config = await service.get_config()
    return {"credentials_configured": config.get("credentials_configured", {})}


@router.get("/config/sections")
async def list_config_sections(request: Request):
    service = request.app.state.config_service
    config = await service.get_config()
    settings = config.get("settings", {})
    return list(settings.keys())


@router.get("/config/{section}")
async def get_config_section(section: str, request: Request):
    service = request.app.state.config_service
    return await service.get_config_section(section)


@router.post("/config/{section}")
async def update_config_section(section: str, data: dict, request: Request):
    service = request.app.state.config_service
    return await service.update_config(section, data)


@router.post("/config/validate")
async def validate_config(request: Request):
    service = request.app.state.config_service
    return await service.validate_config()


@router.post("/config/backup")
async def backup_config(request: Request):
    service = request.app.state.config_service
    return await service.backup_config()


@router.get("/config/profiles")
async def list_profiles(request: Request):
    service = request.app.state.config_service
    return await service.list_profiles()


@router.post("/config/profiles/{name}")
async def save_profile(name: str, request: Request):
    service = request.app.state.config_service
    return await service.save_profile(name)


@router.post("/config/profiles/{name}/load")
async def load_profile(name: str, request: Request):
    service = request.app.state.config_service
    return await service.load_profile(name)


@router.delete("/config/profiles/{name}")
async def delete_profile(name: str, request: Request):
    service = request.app.state.config_service
    return await service.delete_profile(name)


@router.post("/config/export")
async def export_config(request: Request):
    service = request.app.state.config_service
    return {"content": await service.export_config()}


@router.post("/config/import")
async def import_config(request: Request):
    body = await request.json()
    content = body.get("content")
    if not content:
        return {"success": False, "message": "No content provided"}
    service = request.app.state.config_service
    return await service.import_config(content)
