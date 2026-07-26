"""First-run and workflow readiness endpoints."""

from pathlib import Path
from typing import Dict

from fastapi import APIRouter, Request

from backend.api.models.setup import SetupCapabilities, SetupStatusResponse, SetupStep
from utils.browser_runtime import browser_capture_status


router = APIRouter(prefix="/setup", tags=["setup"])
PUBLISHING_PLATFORMS = ("youtube", "tiktok", "instagram", "facebook")


def _step(
    step_id: str,
    label: str,
    configured: bool,
    message: str,
    target: str,
    *,
    required: bool = True,
) -> SetupStep:
    if configured:
        status = "complete"
    elif required:
        status = "action_required"
    else:
        status = "optional"
    return SetupStep(
        id=step_id,
        label=label,
        required=required,
        configured=configured,
        status=status,
        message=message,
        target=target,
    )


@router.get("/status", response_model=SetupStatusResponse)
async def get_setup_status(request: Request) -> SetupStatusResponse:
    """Return workflow readiness using configured/not-configured flags only."""

    config_service = request.app.state.config_service
    video_service = request.app.state.video_service
    config = await config_service.get_config()
    settings = config.get("settings", {})

    results_value = getattr(video_service, "results_dir", None)
    results_dir = Path(results_value) if results_value else None
    storage_ready = bool(results_dir and results_dir.exists() and results_dir.is_dir())
    reddit = settings.get("reddit", {}) if isinstance(settings.get("reddit"), dict) else {}
    thread = reddit.get("thread", {}) if isinstance(reddit.get("thread"), dict) else {}
    subreddit_ready = bool(str(thread.get("subreddit", "")).strip())
    reddit_credentials_ready = config_service.is_credential_configured("reddit")

    tts = settings.get("tts", {}) if isinstance(settings.get("tts"), dict) else {}
    tts_ready = bool(str(tts.get("voice_choice", "")).strip())
    background = settings.get("background", {}) if isinstance(settings.get("background"), dict) else {}
    background_ready = bool(str(background.get("background_video", "")).strip())

    ffmpeg_service = request.app.state.ffmpeg_service
    if not ffmpeg_service.initialized:
        await ffmpeg_service.initialize()
    ffmpeg_ready = bool(ffmpeg_service.available_encoders)
    browser_ready = bool(browser_capture_status()["ready"])
    capture_tools_ready = ffmpeg_ready and browser_ready

    credential_flags = config.get("credentials_configured", {})
    publish: Dict[str, bool] = {
        platform: bool(credential_flags.get(platform, False))
        for platform in PUBLISHING_PLATFORMS
    }

    steps = [
        _step("storage", "Results storage", storage_ready, "Choose a writable results location.", "/setup?step=storage"),
        _step("reddit_source", "Reddit source", subreddit_ready, "Choose a default subreddit.", "/setup?step=reddit"),
        _step(
            "reddit_credentials",
            "Reddit credentials",
            reddit_credentials_ready,
            "Add write-only Reddit API credentials.",
            "/setup?step=reddit-credentials",
        ),
        _step("tts", "Voice", tts_ready, "Choose a text-to-speech provider.", "/setup?step=voice"),
        _step("background", "Background", background_ready, "Choose a background video.", "/setup?step=background"),
        _step(
            "capture_tools",
            "Video tools",
            capture_tools_ready,
            "FFmpeg and a compatible Chromium browser are required to render videos.",
            "/settings/system",
        ),
        _step(
            "publishing",
            "Publishing accounts",
            any(publish.values()),
            "Connect at least one platform when you are ready to publish.",
            "/setup?step=publishing",
            required=False,
        ),
    ]
    required_ready = all(step.configured for step in steps if step.required)

    return SetupStatusResponse(
        ready=required_ready,
        first_run=not required_ready,
        steps=steps,
        capabilities=SetupCapabilities(
            create=required_ready,
            preview=storage_ready,
            publish=publish,
            tools={"ffmpeg": ffmpeg_ready, "browser": browser_ready},
        ),
        version=str(config.get("version", "unknown")),
    )
