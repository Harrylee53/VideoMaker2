"""Prevent the renderer from treating ``True`` as a second output file."""

from pathlib import Path


def test_shortest_is_a_flag_not_a_boolean_output_value():
    source = Path("video_creation/final_video.py").read_text(encoding="utf-8")

    assert '"shortest": None' in source
    assert '"shortest": True' not in source


def test_standard_renderer_uses_web_sized_default_bitrate():
    source = Path("video_creation/final_video.py").read_text(encoding="utf-8")

    assert 'DEFAULT_VIDEO_BITRATE: Final[str] = "8M"' in source
    assert '"b:v": "20M"' not in source
    assert "'b:v': '20M'" not in source


def test_platform_variants_require_an_explicit_upload_workflow():
    source = Path("main.py").read_text(encoding="utf-8")

    assert "if upload_workflow is not None and not disable_uploads:" in source
