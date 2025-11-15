"""Smoke tests for the uploads tab UI."""

import os
import tkinter as tk
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# For headless testing, we may need to set a virtual display
os.environ.setdefault("DISPLAY", ":99")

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

    # Patch the _load_initial_data before creating GUI
    monkeypatch.setattr(OptimizedRedditVideoMakerGUI, "_load_initial_data", _fake_load_initial_data)
    
    try:
        app = OptimizedRedditVideoMakerGUI()
        yield app
        try:
            app.root.destroy()
        except Exception:
            pass
    except Exception as e:
        # If we can't create a display, skip the test
        pytest.skip(f"Cannot create GUI (no display): {e}")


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


def test_manage_credentials_frame_exists(gui_app):
    """The 'Manage Credentials' frame should be created and stored."""
    assert gui_app.upload_manage_credentials_frame is not None
    assert isinstance(gui_app.upload_manage_credentials_frame, tk.Widget)


def test_all_platform_rows_have_widgets(gui_app):
    """Each platform in UPLOAD_PLATFORM_ORDER should have a complete row of widgets."""
    assert set(gui_app.upload_platform_widgets.keys()) == set(UPLOAD_PLATFORM_ORDER)
    
    for platform in UPLOAD_PLATFORM_ORDER:
        widgets = gui_app.upload_platform_widgets[platform]
        
        # Verify all required widget keys are present
        required_keys = [
            "container_frame",
            "checkbox",
            "status_label",
            "badge_label",
            "progress_bar",
            "button_row",
            "manage_btn",
            "connect_btn",
            "test_btn",
        ]
        for key in required_keys:
            assert key in widgets, f"Missing {key} for {platform}"
            assert widgets[key] is not None, f"{key} is None for {platform}"


def test_all_platforms_have_status_and_badge_defaults(gui_app):
    """Each platform should have default status and badge text initialized."""
    for platform in UPLOAD_PLATFORM_ORDER:
        # Check status variable exists and has a default value
        status_var = gui_app.upload_status_vars.get(platform)
        assert status_var is not None
        status_text = status_var.get()
        assert status_text is not None
        assert len(status_text) > 0
        
        # Check badge variable exists and has default value
        badge_var = gui_app.upload_badge_vars.get(platform)
        assert badge_var is not None
        badge_text = badge_var.get()
        assert badge_text is not None
        assert len(badge_text) > 0


def test_all_platforms_have_action_buttons(gui_app):
    """Each platform should have Manage Credentials, Connect/OAuth, and Test Status buttons."""
    for platform in UPLOAD_PLATFORM_ORDER:
        widgets = gui_app.upload_platform_widgets[platform]
        
        # Verify buttons exist and are ttk.Button instances
        manage_btn = widgets["manage_btn"]
        assert manage_btn is not None
        assert isinstance(manage_btn, tk.Widget)
        
        connect_btn = widgets["connect_btn"]
        assert connect_btn is not None
        assert isinstance(connect_btn, tk.Widget)
        
        test_btn = widgets["test_btn"]
        assert test_btn is not None
        assert isinstance(test_btn, tk.Widget)


def test_platform_status_formats_correctly(gui_app):
    """_format_platform_status should return informative strings for each state."""
    # Test disabled platform
    status = gui_app._format_platform_status("youtube", {"enabled": False})
    assert "Disabled" in status
    
    # Test enabled platform with missing credentials
    status = gui_app._format_platform_status("youtube", {"enabled": True})
    assert "missing" in status.lower() or "Enabled" in status
    
    # Test enabled platform with credentials
    status = gui_app._format_platform_status("youtube", {
        "enabled": True,
        "refresh_token_path": "secrets/youtube_token.txt"
    })
    # Should indicate either found or missing credentials
    assert "Status" in status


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
