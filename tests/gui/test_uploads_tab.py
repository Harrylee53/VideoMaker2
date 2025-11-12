"""Smoke tests for the uploads tab UI."""

import tkinter as tk
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from GUInew_optimized import (
    OptimizedRedditVideoMakerGUI,
    UPLOAD_PLATFORM_ORDER,
    UPLOAD_PLATFORM_DISPLAY,
)
from uploads.models import UploadJob, UploadEvent


@pytest.fixture
def gui_app(monkeypatch):
    """Instantiate the GUI with patched initialization for testing."""

    def _fake_load_initial_data(self):
        # Minimal configuration to satisfy UI expectations without touching disk
        self.config = {"upload": {platform: {"enabled": False} for platform in UPLOAD_PLATFORM_ORDER}}
        self.upload_manager = None

    monkeypatch.setattr(OptimizedRedditVideoMakerGUI, "_load_initial_data", _fake_load_initial_data)
    app = OptimizedRedditVideoMakerGUI()
    yield app
    app.root.destroy()


def test_uploads_tab_initial_state(gui_app):
    """The uploads tab should create platform controls and queue tree."""
    # Ensure platform variables exist for each platform
    assert set(gui_app.upload_platform_vars.keys()) == set(UPLOAD_PLATFORM_ORDER)
    for platform in UPLOAD_PLATFORM_ORDER:
        var = gui_app.upload_platform_vars[platform]
        assert isinstance(var, tk.BooleanVar)

    # Queue tree should expose expected columns
    expected_columns = ("platforms", "next_action", "retry", "progress")
    assert gui_app.upload_queue_tree["columns"] == expected_columns


def test_upload_event_updates_queue(gui_app, tmp_path):
    """Upload events should update queue rows, badges, and progress."""
    tmp_file = tmp_path / "video.mp4"
    tmp_file.write_text("data")

    parent_id = gui_app.upload_queue_tree.insert("", tk.END, text=tmp_file.name, values=("", "Queued", "0", "0%"))
    child_id = gui_app.upload_queue_tree.insert(parent_id, tk.END, text="→ YouTube", values=("", "Queued", "0/3", "0%"))
    gui_app.upload_queue_groups[parent_id] = {
        "file": str(tmp_file),
        "platforms": {"youtube": {"job_id": "job-1", "item": child_id}},
    }
    gui_app.upload_job_rows["job-1"] = {"parent": parent_id, "item": child_id, "platform": "youtube"}

    job = UploadJob(
        job_id="job-1",
        platform="youtube",
        video_path=str(tmp_file),
        title="Test",
        description="Description",
    )
    gui_app.upload_manager = MagicMock()
    gui_app.upload_manager.get_job.return_value = job

    gui_app._handle_upload_event(UploadEvent(event_type="upload_start", job_id="job-1", platform="youtube"))
    values = gui_app.upload_queue_tree.item(child_id, "values")
    assert values[1] == "Uploading"
    assert gui_app.upload_badge_vars["youtube"].get() == "Uploading"

    job.update_progress(500, 1000)
    gui_app.upload_manager.get_job.return_value = job
    gui_app._handle_upload_event(UploadEvent(event_type="progress", job_id="job-1", platform="youtube", data={"percentage": 50}))
    values = gui_app.upload_queue_tree.item(child_id, "values")
    assert values[3] == "50.0%"

    completion_data = {"platform_id": "abc123", "platform_url": "https://example.com"}
    gui_app._handle_upload_event(UploadEvent(event_type="job_completed", job_id="job-1", platform="youtube", data=completion_data))
    values = gui_app.upload_queue_tree.item(child_id, "values")
    assert "Completed" in values[1]
    assert gui_app.upload_badge_vars["youtube"].get() == "Completed"
    assert gui_app.upload_progress_vars["youtube"].get() == pytest.approx(100.0)
