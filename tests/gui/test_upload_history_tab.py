"""Tests for the Upload History tab."""

import datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from GUInew_optimized import OptimizedRedditVideoMakerGUI, UPLOAD_PLATFORM_ORDER
from uploads.models import UploadJob, UploadStatus, UploadEvent


@pytest.fixture
def gui_app(monkeypatch):
    """Instantiate the GUI with patched initialization for testing."""

    def _fake_load_initial_data(self):
        self.config = {"upload": {platform: {"enabled": False} for platform in UPLOAD_PLATFORM_ORDER}}
        self.upload_manager = None

    monkeypatch.setattr(OptimizedRedditVideoMakerGUI, "_load_initial_data", _fake_load_initial_data)
    app = OptimizedRedditVideoMakerGUI()
    yield app
    app.root.destroy()


def _make_job(job_id: str, platform: str, video_path: Path, status: UploadStatus, finalized_at: datetime.datetime):
    job = UploadJob(
        job_id=job_id,
        platform=platform,
        video_path=str(video_path),
        title="Title",
        description="Description",
    )
    job.status = status
    job.updated_at = finalized_at
    if status == UploadStatus.COMPLETED:
        job.completed_at = finalized_at
    if status == UploadStatus.FAILED:
        job.error_message = "Upload failed"
    if status == UploadStatus.CANCELLED:
        job.error_message = "Cancelled"
    return job


def test_upload_history_tree_created(gui_app):
    """History tab should create a Treeview with expected columns."""
    assert gui_app.upload_history_tree is not None
    assert gui_app.upload_history_tree["columns"] == (
        "video",
        "platform",
        "scheduled_for",
        "completed_at",
        "status",
        "error",
    )


def test_refresh_upload_history_view_populates_rows(gui_app, tmp_path):
    """Refreshing should populate only finalized jobs and order by newest first."""
    file_a = tmp_path / "a.mp4"
    file_a.write_text("data")
    file_b = tmp_path / "b.mp4"
    file_b.write_text("data")
    file_c = tmp_path / "c.mp4"
    file_c.write_text("data")

    now = datetime.datetime(2025, 1, 1, 12, 0)
    jobs = [
        _make_job("job-1", "youtube", file_a, UploadStatus.FAILED, now - datetime.timedelta(hours=1)),
        _make_job("job-2", "tiktok", file_b, UploadStatus.COMPLETED, now),
        _make_job("job-3", "instagram", file_c, UploadStatus.CANCELLED, now - datetime.timedelta(minutes=30)),
        _make_job("job-4", "facebook", file_c, UploadStatus.UPLOADING, now),
    ]

    gui_app.upload_manager = MagicMock()
    gui_app.upload_manager.get_all_jobs.return_value = jobs

    gui_app._refresh_upload_history_view(from_disk=False)

    children = gui_app.upload_history_tree.get_children()
    assert list(children) == ["job-2", "job-3", "job-1"]


def test_job_finalized_event_upserts_history(gui_app, tmp_path):
    """Finalized job events should insert/update history entries."""
    video_file = tmp_path / "video.mp4"
    video_file.write_text("data")

    job = _make_job(
        "job-final",
        "youtube",
        video_file,
        UploadStatus.COMPLETED,
        datetime.datetime(2025, 1, 2, 8, 30),
    )

    gui_app.upload_manager = MagicMock()
    gui_app.upload_manager.get_job.return_value = job
    gui_app.upload_manager.get_all_jobs.return_value = [job]

    gui_app._handle_upload_event(UploadEvent(event_type="job_completed", job_id="job-final", platform="youtube"))

    assert gui_app.upload_history_tree.exists("job-final")
    row = gui_app.upload_history_tree.item("job-final", "values")
    assert row[0] == video_file.name
    assert row[1] == "YouTube"
    assert row[4] == "Completed"
