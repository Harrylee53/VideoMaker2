"""Regression tests for generation launched from the packaged Windows app."""

from types import SimpleNamespace

import pytest

from backend.services.video_service import VideoService


@pytest.mark.asyncio
async def test_frozen_generation_reenters_launcher(tmp_path, monkeypatch):
    captured = {}

    async def fake_process(*args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return SimpleNamespace(pid=1)

    monkeypatch.setattr("backend.services.video_service.sys.frozen", True, raising=False)
    monkeypatch.setattr("backend.services.video_service.sys.executable", "VideoMaker2.exe")
    monkeypatch.setattr("asyncio.create_subprocess_exec", fake_process)
    config_path = tmp_path / "config.toml"
    config_path.write_text("[settings]", encoding="utf-8")
    service = SimpleNamespace(config_service=SimpleNamespace(config_path=config_path))

    await VideoService._create_generation_process(
        service,
        2,
        max_parallel=2,
        subreddit="AskReddit",
        hardware_acceleration="auto",
    )

    assert captured["args"][:4] == (
        "VideoMaker2.exe", "--mode", "generate", "--no-migration-prompt"
    )
    assert "main.py" not in captured["args"]
    assert "--config" in captured["args"]
    assert str(config_path.resolve()) in captured["args"]
    assert captured["kwargs"]["cwd"] == str(tmp_path.resolve())
    assert captured["kwargs"]["env"]["VIDEOMAKER2_SUBREDDIT_OVERRIDE"] == "AskReddit"
