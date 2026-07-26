from pathlib import Path

from PIL import ImageFont

from TTS.engine_wrapper import TTSEngine
from utils.imagenarator import _render_or_restore_image


class _DeterministicEngine:
    supports_parallel = True


def test_tts_cache_is_content_addressed_and_restores_atomically(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEOMAKER2_TTS_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(
        "TTS.engine_wrapper.settings.get_reddit_settings",
        lambda: {"thread": {"post_lang": "en-US"}},
    )
    engine = TTSEngine(
        _DeterministicEngine(),
        {"thread_id": "post", "thread_title": "Title", "comments": []},
        path=str(tmp_path / "work") + "/",
    )
    job = {"text": "Same narration", "filepath": tmp_path / "output.mp3"}
    settings = {"voice_choice": "googletranslate", "random_voice": False}
    cache_path = engine._tts_cache_path(job, settings)
    source = tmp_path / "source.mp3"
    source.write_bytes(b"valid-audio-placeholder")

    engine._store_cached_audio(source, cache_path)
    assert cache_path is not None and cache_path.read_bytes() == source.read_bytes()
    assert engine._restore_cached_audio(cache_path, job["filepath"])
    assert job["filepath"].read_bytes() == source.read_bytes()

    changed = engine._tts_cache_path({**job, "text": "Changed narration"}, settings)
    assert changed != cache_path
    assert engine._tts_cache_path(job, {**settings, "random_voice": True}) is None


def test_story_image_cache_reuses_identical_render(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEOMAKER2_IMAGE_CACHE", str(tmp_path / "cache"))
    font_path = Path("fonts") / "Roboto-Regular.ttf"
    font = ImageFont.truetype(str(font_path), 24)
    first = tmp_path / "first.png"
    second = tmp_path / "second.png"
    kwargs = {
        "theme": "#101010",
        "txtclr": "#ffffff",
        "padding": 5,
        "transparent": False,
        "font": font,
        "font_path": font_path,
        "image_size": (320, 180),
    }

    assert not _render_or_restore_image(first, "Reusable card", **kwargs)
    assert _render_or_restore_image(second, "Reusable card", **kwargs)
    assert first.read_bytes() == second.read_bytes()
