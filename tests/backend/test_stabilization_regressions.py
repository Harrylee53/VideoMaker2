"""Regression tests for the web stabilization milestone."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.api.routes.uploads import _serialize_job
from backend.api.routes.videos import get_video_explorer
from backend.services.credential_store import CredentialStore, redact_sensitive
from uploads.manager import UploadManager
from uploads.models import UploadJob, UploadStatus


def test_unknown_api_returns_404_not_validation_error():
    response = TestClient(app).get("/api/does-not-exist")
    assert response.status_code == 404


def test_validation_errors_are_serializable_and_do_not_echo_input():
    secret_marker = "must-never-be-returned"
    response = TestClient(app).post(
        "/api/v1/campaigns",
        json={
            "name": "Invalid template",
            "subreddit": "AskReddit",
            "video_count": 7,
            "start_at": "2099-01-01T09:00:00Z",
            "title_template": f"Story {{{secret_marker}}}",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"
    assert "unsupported placeholder" in response.text
    assert f"Story {{{secret_marker}}}" not in response.text


def test_results_mount_precedes_spa_and_serves_existing_file():
    paths = [getattr(route, "path", None) for route in app.routes]
    assert paths.index("/results") < paths.index("")

    results_root = app.state.video_service.results_dir
    fixture_dir = results_root / ".route-test"
    fixture_dir.mkdir(parents=True, exist_ok=True)
    fixture = fixture_dir / "reachable.txt"
    fixture.write_text("reachable", encoding="utf-8")
    try:
        response = TestClient(app).get("/results/.route-test/reachable.txt")
        assert response.status_code == 200
        assert response.text == "reachable"
    finally:
        fixture.unlink(missing_ok=True)
        fixture_dir.rmdir()


def test_single_video_uses_canonical_indexed_metadata(tmp_path, monkeypatch):
    service = app.state.video_service
    original_results = service.results_dir
    original_index = service._media_index_path
    service.results_dir = tmp_path / "results"
    service._media_index_path = tmp_path / "media-index.sqlite3"
    service._initialize_media_index()
    video_dir = service.results_dir / "AskReddit"
    video_dir.mkdir(parents=True)
    video_path = video_dir / "indexed.mp4"
    video_path.write_bytes(b"x" * 4096)
    monkeypatch.setattr(
        "backend.services.video_service.get_video_duration",
        lambda _path: 42.0,
    )
    try:
        response = TestClient(app).get("/api/v1/videos/AskReddit%3Aindexed")
        assert response.status_code == 200
        payload = response.json()
        assert payload["id"] == "AskReddit:indexed"
        assert payload["file_size_bytes"] == 4096
        assert payload["duration_seconds"] == 42.0
        assert payload["duration_formatted"] == "0:42"
        assert payload["upload_status"] == "never_uploaded"
    finally:
        service.results_dir = original_results
        service._media_index_path = original_index


def test_spa_deep_link_serves_frontend_index():
    response = TestClient(app).get("/create?mode=autopilot")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<div id="root">' in response.text


def test_config_redaction_removes_nested_secret_values():
    redacted = redact_sensitive(
        {
            "reddit": {"client_id": "public-id", "client_secret": "secret", "password": "pw"},
            "upload": {"youtube": {"refresh_token": "token", "enabled": True}},
        }
    )
    assert redacted["reddit"]["client_secret"] == ""
    assert redacted["reddit"]["password"] == ""
    assert redacted["upload"]["youtube"]["refresh_token"] == ""
    assert redacted["upload"]["youtube"]["enabled"] is True


def test_configuration_api_returns_status_without_secret_values():
    config_service = app.state.config_service
    original = (
        config_service.config_path.read_bytes()
        if config_service.config_path.exists()
        else None
    )
    config_service._write_raw_config(
        {
            "reddit": {
                "creds": {
                    "client_secret": "must-not-be-returned",
                    "password": "must-not-be-returned",
                }
            }
        }
    )
    client = TestClient(app)
    try:
        config_response = client.get("/api/v1/config")
        status_response = client.get("/api/v1/config/credentials")
        assert config_response.status_code == 200
        assert status_response.status_code == 200
        assert set(status_response.json()) == {"credentials_configured"}

        settings = config_response.json()["settings"]
        assert settings["reddit"]["creds"].get("client_secret", "") == ""
        assert settings["reddit"]["creds"].get("password", "") == ""
        assert "must-not-be-returned" not in config_response.text
    finally:
        if original is None:
            config_service.config_path.unlink(missing_ok=True)
        else:
            config_service.config_path.write_bytes(original)


def test_platform_account_validation_is_redacted(monkeypatch):
    secret = "never-return-this-token"
    monkeypatch.setattr(
        app.state.config_service.credential_store,
        "load_account",
        lambda platform, account_id: {"access_token": secret},
    )
    monkeypatch.setattr("uploads.tiktok.TikTokAdapter.authenticate", lambda self: True)

    response = TestClient(app).post("/api/v1/config/accounts/tiktok/account-1/validate")

    assert response.status_code == 200
    assert response.json()["ready"] is True
    assert secret not in response.text


def test_credential_store_is_write_only_and_supports_clear(tmp_path):
    store = CredentialStore(root=tmp_path / "secrets")
    store.save("youtube", {"client_secret": "do-not-return"})
    assert store.is_configured("youtube") is True
    assert "do-not-return" not in str(store.is_configured("youtube"))

    store.save("youtube", {})
    assert store.is_configured("youtube") is False


def test_credential_store_defaults_to_per_user_app_data(tmp_path, monkeypatch):
    """Bundled app resources are temporary, so credentials live in per-user storage."""

    working_directory = tmp_path / "installed-app"
    working_directory.mkdir()
    monkeypatch.chdir(working_directory)
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.delenv("VIDEOMAKER2_SECRETS_DIR", raising=False)
    monkeypatch.delenv("VIDEOMAKER2_CONFIG_PATH", raising=False)
    monkeypatch.delenv("VIDEOMAKER2_USER_HOME", raising=False)

    store = CredentialStore()
    store.save("reddit", {"client_secret": "persisted-secret"})

    assert store.root == (tmp_path / "roaming" / "VideoMaker2" / "secrets").resolve()
    assert CredentialStore().load("reddit")["client_secret"] == "persisted-secret"


def test_credential_store_follows_config_path_override(tmp_path, monkeypatch):
    config_path = tmp_path / "portable" / "config.toml"
    monkeypatch.delenv("VIDEOMAKER2_SECRETS_DIR", raising=False)
    monkeypatch.setenv("VIDEOMAKER2_CONFIG_PATH", str(config_path))

    assert CredentialStore().root == config_path.parent / "secrets"


def test_upload_routes_have_canonical_contract():
    route_methods = {
        (getattr(route, "path", ""), method)
        for route in app.routes
        for method in (getattr(route, "methods", None) or [])
    }
    expected = {
        ("/api/v1/uploads/status", "GET"),
        ("/api/v1/uploads/queue", "POST"),
        ("/api/v1/uploads/workers/start", "POST"),
        ("/api/v1/uploads/workers/stop", "POST"),
        ("/api/v1/uploads/queue/{job_id}", "DELETE"),
        ("/api/v1/uploads/queue", "DELETE"),
    }
    assert expected <= route_methods

    response = TestClient(app).get("/api/v1/uploads/status")
    assert response.status_code == 200
    assert set(response.json()) == {"jobs", "statistics", "running", "workers_alive"}


def test_scheduled_upload_status_explains_dispatch_ownership(tmp_path):
    schedule_time = datetime.now(timezone.utc) + timedelta(hours=1)
    youtube = UploadJob(
        job_id="youtube-job",
        platform="youtube",
        video_path=str(tmp_path / "video.mp4"),
        title="YouTube",
        description="",
        schedule_time=schedule_time,
    )
    tiktok = UploadJob(
        job_id="tiktok-job",
        platform="tiktok",
        video_path=str(tmp_path / "video.mp4"),
        title="TikTok",
        description="",
        schedule_time=schedule_time,
    )

    assert _serialize_job(youtube)["dispatch_mode"] == "platform_scheduled"
    assert _serialize_job(tiktok)["dispatch_mode"] == "local_scheduled"


@pytest.mark.asyncio
async def test_ready_for_upload_passes_multi_status_filter():
    captured = {}

    class ExplorerService:
        async def get_explorer_videos(self, **kwargs):
            captured.update(kwargs)
            return {
                "videos": [],
                "pagination": {},
                "folders": [],
                "total_count": 0,
                "filtered_count": 0,
            }

    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(video_service=ExplorerService(), upload_history_service=None)
        )
    )
    await get_video_explorer(request=request, ready_for_upload=True)
    assert captured["filter_status"] == "never_uploaded,failed"


def test_upload_queue_survives_manager_restart(tmp_path):
    state_path = tmp_path / "upload_state.json"
    video_path = tmp_path / "video.mp4"
    video_path.write_bytes(b"test-video")
    config = {"youtube": {"enabled": True, "visibility": "private", "retry_limit": 3}}

    manager = UploadManager(config, str(state_path))
    job = manager.create_job(
        platform="youtube",
        video_path=str(video_path),
        title="Persistence test",
        description="",
        metadata={"video_id": "tests:video"},
    )
    manager.queue_job(job)

    restored = UploadManager(config, str(state_path))
    restored_job = restored.get_job(job.job_id)
    assert restored_job is not None
    assert restored_job.status == UploadStatus.PENDING
    assert restored.job_queue.qsize() == 1


def test_browser_video_import_streams_into_managed_library(tmp_path):
    client = TestClient(app)
    original_results = app.state.video_service.results_dir
    app.state.video_service.results_dir = tmp_path / "results"
    try:
        response = client.post(
            "/api/v1/videos/import",
            params={"filename": "local-video.mp4", "source_folder": "My imports"},
            content=b"video-bytes",
            headers={"content-type": "application/octet-stream"},
        )
        assert response.status_code == 201
        assert response.json()["id"] == "My imports:local-video"
        assert (tmp_path / "results" / "My imports" / "local-video.mp4").read_bytes() == b"video-bytes"
    finally:
        app.state.video_service.results_dir = original_results


def test_browser_video_import_rejects_unsafe_filename():
    response = TestClient(app).post(
        "/api/v1/videos/import",
        params={"filename": "../secret.mp4"},
        content=b"not-written",
    )
    assert response.status_code == 422
