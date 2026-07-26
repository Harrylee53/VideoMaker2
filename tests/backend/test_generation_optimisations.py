"""Regression tests for generation speed and progress fixes."""

from backend.services.video_service import VideoService


def test_render_progress_maps_into_final_thirty_percent() -> None:
    service = object.__new__(VideoService)

    _, _, halfway, message = service._parse_progress_line("RENDER_PROGRESS: 50", 1)
    _, _, finished, _ = service._parse_progress_line("RENDER_PROGRESS: 100", 1)

    assert halfway == 84
    assert message == "Rendering video: 50%"
    assert finished == 99


def test_parallel_progress_stays_attached_to_tagged_video() -> None:
    service = object.__new__(VideoService)

    current, total, percentage, message = service._parse_progress_line(
        "[VIDEO:3/6] STEP_COMPLETE: TTS 30",
        6,
    )

    assert current == 3
    assert total == 6
    assert percentage == 30
    assert message == "Tts"


def test_stage_timings_are_parsed_for_the_correct_parallel_video() -> None:
    service = object.__new__(VideoService)

    current, total, percentage, message = service._parse_progress_line(
        "[VIDEO:2/4] STAGE_TIMING: render 12500",
        4,
    )
    stage_video, stage, duration_ms = service._parse_stage_event(
        "[VIDEO:2/4] STAGE_TIMING: render 12500",
        4,
    )

    assert (current, total, percentage) == (2, 4, 0)
    assert message == "Encoding final video finished in 12.5s"
    assert (stage_video, stage, duration_ms) == (2, "render", 12500)


def test_renderer_honors_configured_output_fps() -> None:
    source = (
        __import__("pathlib").Path(__file__).resolve().parents[2]
        / "video_creation"
        / "final_video.py"
    ).read_text(encoding="utf-8")

    assert '"r": target_fps' in source
    assert 'output_quality.get("fps", 30)' in source


def test_renderer_profiles_and_hardware_probe_are_wired() -> None:
    source = (
        __import__("pathlib").Path(__file__).resolve().parents[2]
        / "video_creation"
        / "final_video.py"
    ).read_text(encoding="utf-8")

    assert '"fast": {"bitrate": "4M", "x264_preset": "veryfast"' in source
    assert '"balanced": {"bitrate": "6M", "x264_preset": "fast"' in source
    assert 'VIDEOMAKER2_ENCODING_PROFILE' in source
    assert '@lru_cache(maxsize=4)\ndef _encoder_is_usable' in source
    assert "background_clip = prepared_background_stream(reddit_id, W, H)" in source
    assert "ffmpeg.input(prepare_background(reddit_id" not in source
    assert "VIDEOMAKER2_FFMPEG_THREADS" in source
