from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.api.models.compilation import CompilationJob


def test_generate_full_starts_generation_and_compilation_workflow():
    app = create_app()
    app.state.video_service.get_config = AsyncMock(
        return_value={"subreddit": "AskReddit", "post_id": None}
    )
    app.state.compilation_service.start_generated_compilation = AsyncMock(
        return_value=CompilationJob(
            job_id="compilation-job",
            status="running",
            stage="generating",
            message="Generating 0 of 10 videos",
            video_paths=[],
            generation_job_id="generation-job",
            created_at="2026-07-19T12:00:00",
        )
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/compilations/generate-full",
            json={"video_count": 10, "max_parallel": 2},
        )

    assert response.status_code == 200
    assert response.json()["stage"] == "generating"
    app.state.compilation_service.start_generated_compilation.assert_awaited_once_with(
        video_service=app.state.video_service,
        subreddit="AskReddit",
        post_id=None,
        video_count=10,
        max_parallel=2,
    )


def test_generate_full_requires_configured_subreddit():
    app = create_app()
    app.state.video_service.get_config = AsyncMock(return_value={})

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/compilations/generate-full",
            json={"video_count": 10, "max_parallel": 1},
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Subreddit is not configured"
