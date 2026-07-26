"""Regression coverage for account selection and persistent campaign plans."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from backend.api.models.campaign import CampaignCreateRequest, CampaignUpdateRequest
from backend.services.campaign_service import CampaignService
from backend.services.credential_store import CredentialStore
from uploads.manager import UploadManager
from backend.services.video_service import VideoService


class DummyVideoService:
    def __init__(self, results_dir: Path):
        self.results_dir = results_dir
        self._jobs = {}


class DummyWorkflow:
    pass


class CampaignJob:
    def __init__(self, job_id: str):
        self.job_id = job_id
        self.status = SimpleNamespace(value="pending")
        self.title = ""
        self.description = ""
        self.tags = []


class CampaignManager:
    def __init__(self):
        self.running = False
        self.jobs = {}
        self.saved = False

    def save_state(self):
        self.saved = True

    def get_job(self, job_id):
        return self.jobs.get(job_id)


class CampaignWorkflow:
    def __init__(self):
        self.manager = CampaignManager()
        self.queued = []
        self.workers = 0

    def queue_video_for_platforms(self, **values):
        job = CampaignJob(f"job-{len(self.queued) + 1}")
        self.queued.append({**values, "job": job})
        self.manager.jobs[job.job_id] = job
        return [job]

    def start_upload_workers(self, count):
        self.workers = count
        self.manager.running = True


class SuccessfulCampaignVideoService(DummyVideoService):
    def __init__(self, results_dir: Path, paths):
        super().__init__(results_dir)
        self.paths = paths
        self.request = None

    async def generate_video(self, **values):
        self.request = values
        return {"job_id": "generation-1"}

    def _find_generation(self, job_id):
        return {
            "job_id": job_id,
            "status": "success",
            "videos": [{"path": str(path)} for path in self.paths],
        }


def test_campaign_templates_are_validated_before_rendering():
    values = {
        "name": "Week", "subreddit": "AskReddit", "video_count": 7,
        "start_at": datetime.now(timezone.utc) + timedelta(days=1),
        "title_template": "Video {index} from r/{subreddit}",
        "description_template": "Story {index}",
    }
    request = CampaignCreateRequest(**values)
    assert request.title_template == values["title_template"]

    with pytest.raises(ValidationError, match="unsupported placeholder"):
        CampaignCreateRequest(**{**values, "title_template": "Video {unknown}"})
    with pytest.raises(ValidationError, match="unmatched braces"):
        CampaignUpdateRequest(description_template="Broken {template")


def test_named_accounts_are_redacted_and_default_is_resolved(tmp_path):
    store = CredentialStore(tmp_path / "secrets")
    first = store.save_account("youtube", "Main channel", {"client_secret": "never-return-this"})
    second = store.save_account("youtube", "Clips", {"refresh_token": "also-secret"})
    store.set_default_account("youtube", second["id"])

    accounts = store.list_accounts("youtube")["youtube"]
    assert [item["name"] for item in accounts] == ["Main channel", "Clips"]
    assert next(item for item in accounts if item["is_default"])["id"] == second["id"]
    assert "client_secret" not in str(accounts)
    assert store.load_account("youtube")["refresh_token"] == "also-secret"
    assert store.load_account("youtube", first["id"])["client_secret"] == "never-return-this"


def test_environment_credentials_appear_as_a_selectable_default(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEOMAKER2_TIKTOK_SESSION_ID", "private-session")
    store = CredentialStore(tmp_path / "secrets")
    accounts = store.list_accounts("tiktok")["tiktok"]
    assert accounts == [{
        "id": "environment", "name": "Environment", "configured": True,
        "is_default": True, "created_at": None, "updated_at": None,
    }]
    assert store.load_account("tiktok", "environment") == {"session_id": "private-session"}


def test_campaign_weekday_plan_persists_across_service_instances(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEOMAKER2_DATA_DIR", str(tmp_path / "data"))
    results = tmp_path / "results"
    results.mkdir()
    credentials = CredentialStore(tmp_path / "secrets")
    service = CampaignService(DummyVideoService(results), DummyWorkflow(), credentials)
    start = datetime(2026, 7, 17, 9, tzinfo=timezone.utc)  # Friday
    campaign = service.create_campaign({
        "name": "Working week", "subreddit": "AskReddit", "video_count": 3,
        "start_at": start, "cadence": "weekdays", "timezone": "UTC",
        "platforms": [], "accounts": {}, "title_template": "#{index}",
        "description_template": "r/{subreddit}", "tags": [], "max_parallel": 1,
        "auto_start_uploads": False, "hardware_acceleration": "auto",
    })
    planned = [datetime.fromisoformat(item["scheduled_at"]) for item in campaign["items"]]
    assert [item.weekday() for item in planned] == [4, 0, 1]

    reloaded = CampaignService(DummyVideoService(results), DummyWorkflow(), credentials)
    assert reloaded.get_campaign(campaign["id"])["items"] == campaign["items"]


def test_future_youtube_upload_is_dispatched_for_remote_scheduling(tmp_path):
    manager = UploadManager(
        {"youtube": {"enabled": True, "visibility": "private"}},
        str(tmp_path / "upload-state.json"),
    )
    video = tmp_path / "video.mp4"
    video.write_bytes(b"test")
    job = manager.create_job("youtube", str(video), "Title", "Description")
    job.schedule_time = datetime.now(timezone.utc) + timedelta(hours=1)
    manager.queue_job(job)
    try:
        assert manager.job_queue.qsize() == 1
        assert job.job_id not in manager._scheduled_timers
    finally:
        manager.cancel_job(job.job_id)


def test_future_non_youtube_upload_waits_for_local_schedule(tmp_path):
    manager = UploadManager(
        {"tiktok": {"enabled": True, "visibility": "private"}},
        str(tmp_path / "upload-state.json"),
    )
    video = tmp_path / "video.mp4"
    video.write_bytes(b"test")
    job = manager.create_job("tiktok", str(video), "Title", "Description")
    job.schedule_time = datetime.now(timezone.utc) + timedelta(hours=1)
    manager.queue_job(job)
    try:
        assert manager.job_queue.qsize() == 0
        assert job.job_id in manager._scheduled_timers
    finally:
        manager.cancel_job(job.job_id)


@pytest.mark.asyncio
async def test_generation_subprocess_receives_secrets_only_through_environment(tmp_path, monkeypatch):
    store = CredentialStore(tmp_path / "secrets")
    store.save("reddit", {"client_id": "id", "client_secret": "secret", "username": "user", "password": "pass"})
    captured = {}

    async def fake_process(*args, **kwargs):
        captured["args"] = args
        captured["env"] = kwargs["env"]
        return SimpleNamespace(pid=1)

    monkeypatch.setattr("asyncio.create_subprocess_exec", fake_process)
    service = SimpleNamespace(config_service=SimpleNamespace(credential_store=store))
    await VideoService._create_generation_process(
        service, 7, 2, subreddit="AskReddit", hardware_acceleration="auto"
    )

    assert "secret" not in " ".join(str(item) for item in captured["args"])
    assert captured["env"]["VIDEOMAKER2_REDDIT_CLIENT_SECRET"] == "secret"
    assert captured["env"]["VIDEOMAKER2_SUBREDDIT_OVERRIDE"] == "AskReddit"
    assert captured["env"]["VIDEOMAKER2_GPU_ENCODER"] == "auto"


@pytest.mark.asyncio
async def test_campaign_runs_generation_then_queues_every_scheduled_publish(tmp_path, monkeypatch):
    """Prove the one-shot campaign path from generation through persisted uploads."""

    monkeypatch.setenv("VIDEOMAKER2_DATA_DIR", str(tmp_path / "data"))
    results = tmp_path / "results"
    first_dir = results / "first"
    second_dir = results / "second"
    first_dir.mkdir(parents=True)
    second_dir.mkdir(parents=True)
    paths = [first_dir / "video.mp4", second_dir / "video.mp4"]
    for path in paths:
        path.write_bytes(b"mock video")

    async def no_wait(_seconds):
        return None

    monkeypatch.setattr("backend.services.campaign_service.asyncio.sleep", no_wait)
    store = CredentialStore(tmp_path / "secrets")
    account = store.save_account("youtube", "Main", {"refresh_token": "private"})
    workflow = CampaignWorkflow()
    video_service = SuccessfulCampaignVideoService(results, paths)
    service = CampaignService(video_service, workflow, store)
    campaign = service.create_campaign({
        "name": "Two-week batch", "subreddit": "AskReddit", "video_count": 2,
        "start_at": datetime.now(timezone.utc) + timedelta(days=1),
        "cadence": "weekly", "timezone": "UTC", "platforms": ["youtube"],
        "accounts": {"youtube": account["id"]},
        "title_template": "Video {index} from r/{subreddit}",
        "description_template": "Scheduled item {index}", "tags": ["reddit", "shorts"],
        "max_parallel": 2, "auto_start_uploads": True,
        "hardware_acceleration": "auto",
    })

    await service.start_campaign(campaign["id"])
    await service._tasks[campaign["id"]]
    finished = service.get_campaign(campaign["id"])

    assert video_service.request["times_to_run"] == 2
    assert video_service.request["hardware_acceleration"] == "auto"
    assert len(workflow.queued) == 2
    assert [entry["job"].title for entry in workflow.queued] == [
        "Video 1 from r/AskReddit", "Video 2 from r/AskReddit"
    ]
    assert all(entry["account_map"]["youtube"]["id"] == account["id"] for entry in workflow.queued)
    assert workflow.queued[0]["schedule_time"] < workflow.queued[1]["schedule_time"]
    assert workflow.manager.saved is True
    assert workflow.workers == 1
    assert finished["status"] == "queued"
    assert all(item["status"] == "queued" and item["upload_job_ids"] for item in finished["items"])
