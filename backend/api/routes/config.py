"""Configuration endpoints."""

import asyncio
import logging
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from typing import Optional

from backend.api.models.config import AccountSetRequest, ConfigResponse, ConfigUpdateRequest, CredentialSetRequest
from backend.services.api_test_service import APITestService

router = APIRouter(prefix="/config", tags=["config"])
logger = logging.getLogger("backend.api.config")


class APITestPayload(BaseModel):
    api_key: Optional[str] = None
    voice: Optional[str] = "en-US-GuyNeural"
    model: Optional[str] = "openai/gpt-4o-mini"
    free_only: Optional[bool] = False


@router.get("", response_model=ConfigResponse)
async def get_config(request: Request):
    logger.info(f"[API] [INFO] GET /config - Fetching current config")
    service = request.app.state.config_service
    data = await service.get_config()
    logger.info(f"[API] [INFO] Returning current config from disk")
    return ConfigResponse(**data)


@router.patch("", response_model=dict)
async def update_config(payload: ConfigUpdateRequest, request: Request):
    logger.info(f"[API] [INFO] PATCH /config - Updating config section: {payload.section}")
    service = request.app.state.config_service
    result = await service.update_config(payload.section, payload.data)
    if result.get("success"):
        logger.info(f"[API] [INFO] Config updated and persisted successfully")
    else:
        logger.error(f"[API] [ERROR] Config update failed: {result.get('message')}")
    return result


@router.get("/sections")
async def list_config_sections(request: Request):
    service = request.app.state.config_service
    config = await service.get_config()
    settings = config.get("settings", {})
    return list(settings.keys())


@router.get("/sections/{section}")
async def get_config_section(section: str, request: Request):
    logger.info(f"[API] [INFO] GET /config/{section} - Fetching section")
    service = request.app.state.config_service
    return await service.get_config_section(section)


@router.post("/sections/{section}")
async def update_config_section(section: str, data: dict, request: Request):
    logger.info(f"[API] [INFO] POST /config/{section} - Updating section")
    service = request.app.state.config_service
    result = await service.update_config(section, data)
    if result.get("success"):
        logger.info(f"[API] [INFO] Section '{section}' updated and persisted")
    else:
        logger.error(f"[API] [ERROR] Section update failed: {result.get('message')}")
    return result


@router.post("/validate")
async def validate_config(request: Request):
    service = request.app.state.config_service
    return await service.validate_config()


@router.post("/backup")
async def backup_config(request: Request):
    service = request.app.state.config_service
    return await service.backup_config()


@router.get("/profiles")
async def list_profiles(request: Request):
    service = request.app.state.config_service
    return await service.list_profiles()


@router.post("/profiles/{name}")
async def save_profile(name: str, request: Request):
    service = request.app.state.config_service
    return await service.save_profile(name)


@router.post("/profiles/{name}/load")
async def load_profile(name: str, request: Request):
    service = request.app.state.config_service
    return await service.load_profile(name)


@router.delete("/profiles/{name}")
async def delete_profile(name: str, request: Request):
    service = request.app.state.config_service
    return await service.delete_profile(name)


@router.post("/export")
async def export_config(request: Request):
    service = request.app.state.config_service
    return {"content": await service.export_config()}


@router.post("/import")
async def import_config(request: Request):
    body = await request.json()
    content = body.get("content")
    if not content:
        return {"success": False, "message": "No content provided"}
    service = request.app.state.config_service
    return await service.import_config(content)


@router.get("/credentials")
async def get_credentials_status(request: Request):
    """Get credentials status."""
    service = request.app.state.config_service
    config = await service.get_config()
    return {"credentials_configured": config.get("credentials_configured", {})}


@router.post("/credentials/{platform}", response_model=dict)
async def set_platform_credentials(platform: str, payload: CredentialSetRequest, request: Request):
    service = request.app.state.config_service
    return await service.set_credentials(platform, payload.credentials)


@router.get("/accounts", response_model=dict)
async def list_platform_accounts(request: Request):
    """List redacted named accounts for every supported source/publish platform."""
    service = request.app.state.config_service
    return {"accounts": service.credential_store.list_accounts()}


@router.post("/accounts/{platform}", response_model=dict)
async def create_platform_account(platform: str, payload: AccountSetRequest, request: Request):
    """Create a named account; credential fields are write-only."""
    service = request.app.state.config_service
    return await service.save_account(platform, payload.name, payload.credentials, make_default=payload.make_default)


@router.put("/accounts/{platform}/{account_id}", response_model=dict)
async def update_platform_account(platform: str, account_id: str, payload: AccountSetRequest, request: Request):
    """Rename an account and optionally replace submitted credential fields."""
    service = request.app.state.config_service
    return await service.save_account(platform, payload.name, payload.credentials, account_id=account_id, make_default=payload.make_default)


@router.post("/accounts/{platform}/{account_id}/default", response_model=dict)
async def set_default_platform_account(platform: str, account_id: str, request: Request):
    """Set the default account used when a publishing draft has no override."""
    service = request.app.state.config_service
    return await service.set_default_account(platform, account_id)


@router.post("/accounts/{platform}/{account_id}/validate", response_model=dict)
async def validate_platform_account(platform: str, account_id: str, request: Request):
    """Verify stored credentials without returning or logging any secret values."""
    from uploads.facebook import FacebookAdapter
    from uploads.instagram import InstagramAdapter
    from uploads.tiktok import TikTokAdapter
    from uploads.youtube import YouTubeAdapter

    adapters = {
        "youtube": YouTubeAdapter,
        "tiktok": TikTokAdapter,
        "instagram": InstagramAdapter,
        "facebook": FacebookAdapter,
    }
    normalized = platform.lower().strip()
    if normalized not in adapters:
        raise HTTPException(status_code=404, detail="Unsupported publishing platform")

    service = request.app.state.config_service
    try:
        credentials = service.credential_store.load_account(normalized, account_id)
        adapter = adapters[normalized](credentials)
        await asyncio.to_thread(adapter.authenticate)
        return {
            "ready": True,
            "platform": normalized,
            "message": f"{normalized.title()} account verified and ready to publish",
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Configured account not found") from exc
    except Exception as exc:
        logger.warning("Publishing account validation failed for %s: %s", normalized, type(exc).__name__)
        raise HTTPException(
            status_code=422,
            detail=f"{normalized.title()} could not be verified. Check the token, account ID, and required permissions.",
        ) from exc


@router.delete("/accounts/{platform}/{account_id}", response_model=dict)
async def delete_platform_account(platform: str, account_id: str, request: Request):
    """Delete one named account and its credential file."""
    service = request.app.state.config_service
    return await service.delete_account(platform, account_id)


@router.post("/test/edge-tts")
async def test_edge_tts(payload: Optional[APITestPayload] = None, request: Request = None):
    """Test Edge TTS connection."""
    service = APITestService()
    voice = payload.voice if payload else "en-US-GuyNeural"
    return await service.test_edge_tts(voice)


@router.post("/test/openrouter")
async def test_openrouter(payload: APITestPayload, request: Request = None):
    """Test OpenRouter API key."""
    if not payload or not payload.api_key:
        return {"success": False, "message": "API key is required"}
    service = APITestService()
    return await service.test_openrouter(payload.api_key, payload.model or "openai/gpt-4o-mini")


@router.post("/test/pexels")
async def test_pexels(payload: APITestPayload, request: Request = None):
    """Test Pexels API key."""
    if not payload or not payload.api_key:
        return {"success": False, "message": "API key is required"}
    service = APITestService()
    return await service.test_pexels(payload.api_key)


@router.post("/test/pixabay")
async def test_pixabay(payload: APITestPayload, request: Request = None):
    """Test Pixabay API key."""
    if not payload or not payload.api_key:
        return {"success": False, "message": "API key is required"}
    service = APITestService()
    return await service.test_pixabay(payload.api_key)


@router.get("/voices/edge-tts")
async def get_edge_tts_voices(request: Request = None):
    """Get list of available Edge TTS voices."""
    service = APITestService()
    return await service.get_edge_tts_voices()


@router.get("/models/openrouter")
async def get_openrouter_models(request: Request = None):
    """Get list of available OpenRouter models."""
    service = APITestService()
    return await service.get_openrouter_models(free_only=False)


@router.get("/defaults")
async def get_config_defaults(request: Request):
    """Get default configuration for all sections."""
    import toml
    from pathlib import Path
    from backend.utils.runtime import app_root

    project_root = app_root()
    templates_dir = project_root / "config" / "templates"
    defaults = {}

    template_section_map = {
        "App.toml": "app",
        "TTSConfig.toml": "tts",
        "BackgroundConfig.toml": "background",
        "RedditConfig.toml": "reddit",
        "CompilationsConfig.toml": "compilations",
        "UploadConfig.toml": "upload",
        "VideoGeneratorConfig.toml": "video_generator",
        "EdgeTTSConfig.toml": "edge_tts",
        "OpenRouterConfig.toml": "openrouter",
        "ExternalMediaConfig.toml": "external_media",
        "FFmpegConfig.toml": "ffmpeg",
        "AITextConfig.toml": "ai_text",
        "VideoQualityConfig.toml": "video_quality",
        "AudioMixingConfig.toml": "audio_mixing",
    }

    for template_file, section_name in template_section_map.items():
        template_path = templates_dir / template_file
        if template_path.exists():
            try:
                with open(template_path, "r", encoding="utf-8") as f:
                    defaults[section_name] = toml.load(f)
            except Exception as e:
                logger.warning(f"Failed to load template {template_file}: {e}")
                defaults[section_name] = {}

    return {"defaults": defaults}


@router.post("/reset/{section}")
async def reset_config_section(section: str, request: Request):
    """Reset a config section to defaults."""
    import toml
    from pathlib import Path
    from backend.utils.runtime import app_root

    project_root = app_root()
    templates_dir = project_root / "config" / "templates"

    template_section_map = {
        "app": "App.toml",
        "tts": "TTSConfig.toml",
        "background": "BackgroundConfig.toml",
        "reddit": "RedditConfig.toml",
        "compilations": "CompilationsConfig.toml",
        "upload": "UploadConfig.toml",
        "video_generator": "VideoGeneratorConfig.toml",
        "edge_tts": "EdgeTTSConfig.toml",
        "openrouter": "OpenRouterConfig.toml",
        "external_media": "ExternalMediaConfig.toml",
        "ffmpeg": "FFmpegConfig.toml",
        "ai_text": "AITextConfig.toml",
        "video_quality": "VideoQualityConfig.toml",
        "audio_mixing": "AudioMixingConfig.toml",
    }

    template_file = template_section_map.get(section)
    if not template_file:
        return {"success": False, "message": f"Unknown section: {section}"}

    template_path = templates_dir / template_file
    if not template_path.exists():
        return {"success": False, "message": f"Template not found for section: {section}"}

    try:
        with open(template_path, "r", encoding="utf-8") as f:
            defaults = toml.load(f)

        service = request.app.state.config_service
        result = await service.update_config(section, defaults)
        return result
    except Exception as e:
        return {"success": False, "message": f"Failed to reset section: {str(e)}"}


@router.get("/health")
async def config_health_check(request: Request):
    """Health check for all configured services."""
    service = request.app.state.config_service
    config = await service.get_config()
    settings = config.get("settings", {})

    checks = {}

    checks["config_file"] = {
        "status": "ok" if service.config_path.exists() else "missing",
        "path": str(service.config_path),
    }

    tts_config = settings.get("tts", {})
    checks["tts"] = {
        "provider": tts_config.get("voice_choice", "not configured"),
        "status": "configured" if tts_config.get("voice_choice") else "not_configured",
    }

    reddit_config = settings.get("reddit", {})
    creds = reddit_config.get("creds", {})
    checks["reddit"] = {
        "status": "configured" if creds.get("client_id") and creds.get("client_secret") else "not_configured",
    }

    openrouter_config = settings.get("openrouter", {})
    checks["openrouter"] = {
        "status": "configured" if openrouter_config.get("api_key") else "not_configured",
    }

    external_media = settings.get("external_media", {})
    checks["pexels"] = {
        "status": "configured" if external_media.get("pexels", {}).get("api_key") else "not_configured",
    }
    checks["pixabay"] = {
        "status": "configured" if external_media.get("pixabay", {}).get("api_key") else "not_configured",
    }

    return {"checks": checks}
