"""Performance regressions for the paged video library."""

from datetime import datetime

import pytest

from backend.services.video_service import VideoService


@pytest.mark.asyncio
async def test_explorer_does_not_probe_media_while_listing_files(tmp_path):
    results_dir = tmp_path / "results"
    folder = results_dir / "stories"
    folder.mkdir(parents=True)
    for index in range(7):
        (folder / f"video-{index}.mp4").write_bytes(b"video")

    service = object.__new__(VideoService)
    service.results_dir = results_dir
    service._get_cached_media_rows_sync = lambda: {}
    probed = []

    async def fake_metadata(video_path, upload_history=None):
        probed.append(video_path.name)
        stat = video_path.stat()
        timestamp = datetime.utcfromtimestamp(stat.st_mtime)
        return {
            "filename": video_path.name,
            "file_size_bytes": stat.st_size,
            "file_size_formatted": "5 B",
            "duration_seconds": 1.0,
            "duration_formatted": "0:01",
            "source_folder": video_path.parent.name,
            "created_at": timestamp,
            "modified_at": timestamp,
            "upload_status": "never_uploaded",
            "upload_history": [],
            "thumbnail_url": None,
        }

    service.get_video_metadata_with_history = fake_metadata
    result = await service.get_explorer_videos(
        sort_by="filename",
        sort_order="asc",
        page=2,
        per_page=3,
    )

    assert result["pagination"] == {
        "page": 2,
        "per_page": 3,
        "total_pages": 3,
        "total_count": 7,
    }
    assert [video["filename"] for video in result["videos"]] == [
        "video-3.mp4",
        "video-4.mp4",
        "video-5.mp4",
    ]
    assert probed == []
