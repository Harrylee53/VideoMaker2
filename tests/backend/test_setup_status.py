"""Regression tests for the redacted first-run setup contract."""

from types import SimpleNamespace

import pytest

from backend.api.routes.setup import get_setup_status


class FakeConfigService:
    """Provide deterministic redacted settings for setup tests."""

    def __init__(self, *, complete: bool) -> None:
        self.complete = complete

    async def get_config(self):
        value = "configured" if self.complete else ""
        return {
            "version": "test",
            "settings": {
                "reddit": {"thread": {"subreddit": value}},
                "tts": {"voice_choice": value},
                "background": {"background_video": value},
            },
            "credentials_configured": {
                "youtube": self.complete,
                "tiktok": False,
                "instagram": False,
                "facebook": False,
            },
        }

    def is_credential_configured(self, platform: str) -> bool:
        return platform == "reddit" and self.complete


class FakeFFmpegService:
    """Expose deterministic rendering-tool readiness."""

    initialized = True
    available_encoders = {"libx264"}


@pytest.mark.asyncio
async def test_setup_status_derives_readiness_without_returning_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "backend.api.routes.setup.browser_capture_status",
        lambda: {"ready": True, "provider": "test", "path": None},
    )
    app = SimpleNamespace(
        state=SimpleNamespace(
            config_service=FakeConfigService(complete=True),
            video_service=SimpleNamespace(results_dir=tmp_path),
            ffmpeg_service=FakeFFmpegService(),
        )
    )

    response = await get_setup_status(SimpleNamespace(app=app))
    payload = response.model_dump()
    serialized = str(payload).lower()

    assert payload["ready"] is True
    assert payload["first_run"] is False
    assert payload["capabilities"]["create"] is True
    assert payload["capabilities"]["publish"]["youtube"] is True
    assert all(step["configured"] for step in payload["steps"] if step["required"])
    for forbidden in ("client_secret", "password", "refresh_token", "sessionid"):
        assert forbidden not in serialized


@pytest.mark.asyncio
async def test_setup_status_blocks_create_but_not_optional_publishing(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "backend.api.routes.setup.browser_capture_status",
        lambda: {"ready": True, "provider": "test", "path": None},
    )
    missing_results = tmp_path / "missing"
    app = SimpleNamespace(
        state=SimpleNamespace(
            config_service=FakeConfigService(complete=False),
            video_service=SimpleNamespace(results_dir=missing_results),
            ffmpeg_service=FakeFFmpegService(),
        )
    )

    response = await get_setup_status(SimpleNamespace(app=app))
    payload = response.model_dump()

    assert payload["ready"] is False
    assert payload["first_run"] is True
    assert payload["capabilities"]["create"] is False
    assert payload["capabilities"]["preview"] is False
    publishing = next(step for step in payload["steps"] if step["id"] == "publishing")
    assert publishing["required"] is False
    assert publishing["status"] == "optional"
