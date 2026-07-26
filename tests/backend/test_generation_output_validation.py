"""Ensure a zero exit code cannot masquerade as successful generation."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.services.video_service import VideoService


@pytest.mark.asyncio
async def test_generation_requires_a_real_output_file(tmp_path, monkeypatch):
    class FinishedProcess:
        pid = 1
        returncode = 0
        stdout = SimpleNamespace()
        stderr = SimpleNamespace()

        async def wait(self):
            return 0

    async def fake_process(*_args, **_kwargs):
        return FinishedProcess()

    async def monitor(*_args, **_kwargs):
        return None

    service = VideoService.__new__(VideoService)
    service.results_dir = Path(tmp_path)
    service.config_service = SimpleNamespace(get_config=lambda: None)
    service._jobs = {}
    service._generation_history = []
    service._history_file = tmp_path / "history.json"
    service.emit_event = monitor
    service._create_generation_process = fake_process
    service._monitor_stdout = monitor
    service._monitor_stderr = monitor
    service._find_generation = lambda _job_id: {
        "videos": [{"message": "Prerequisite missing"}], "status": "running"
    }
    service._save_history_to_disk = lambda: None

    async def get_config():
        return {"settings": {}}

    service.config_service.get_config = get_config

    with pytest.raises(RuntimeError, match="without producing 1 video"):
        await service._run_real_generation("job", "video", 1)
