"""Focused tests for local publishing recommendations."""

from datetime import datetime, timezone

from backend.services.publish_optimizer import generate_metadata, recommend_schedule, score_metadata


def test_generates_youtube_metadata_from_library_video():
    metadata = generate_metadata({"filename": "my_wild_workplace_story.mp4", "source_folder": "AskReddit"})

    assert "Wild Workplace Story" in metadata["title"]
    assert len(metadata["title"]) <= 100
    assert "AskReddit" in metadata["description"]
    assert 5 <= len(metadata["tags"]) <= 12
    assert score_metadata(**metadata)["score"] >= 75


def test_schedule_uses_future_staggered_slots_in_requested_timezone():
    result = recommend_schedule(
        3,
        "Europe/London",
        now=datetime(2026, 7, 19, 12, 0, tzinfo=timezone.utc),
    )

    scheduled = [datetime.fromisoformat(item["scheduled_time"]) for item in result["plan"]]
    assert result["timezone"] == "Europe/London"
    assert len(scheduled) == 3
    assert scheduled == sorted(scheduled)
    assert len(set(scheduled)) == 3
    assert all(item > datetime(2026, 7, 19, 12, 0, tzinfo=timezone.utc) for item in scheduled)


def test_schedule_falls_back_to_utc_for_unknown_timezone():
    result = recommend_schedule(
        1,
        "Mars/Olympus_Mons",
        now=datetime(2026, 7, 19, 12, 0, tzinfo=timezone.utc),
    )

    assert result["timezone"] == "UTC"
    assert result["source"] == "starter_benchmark"
