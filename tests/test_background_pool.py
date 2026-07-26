"""Tests for shuffled background video and audio pools."""

from video_creation import background


def test_pool_uses_every_selected_item_before_repeating(monkeypatch):
    monkeypatch.setattr(background.random, "shuffle", lambda items: None)
    background._pool_bags["video"] = []
    background._pool_signatures["video"] = ()

    choices = ["minecraft", "gta", "fortnite"]
    first_cycle = [background._choose_from_pool("video", choices) for _ in choices]

    assert set(first_cycle) == set(choices)
    assert len(set(first_cycle)) == len(choices)
    assert background._choose_from_pool("video", choices) in choices


def test_configured_random_pool_ignores_unknown_items(monkeypatch):
    options = {
        "minecraft": {"filename": "minecraft.mp4"},
        "gta": {"filename": "gta.mp4"},
    }
    monkeypatch.setitem(background.background_options, "video", options)
    monkeypatch.setattr(background.settings, "get_background_settings", lambda: {
        "background_video_mode": "random_pool",
        "background_video_pool": ["gta", "missing"],
    })
    background._pool_bags["video"] = []
    background._pool_signatures["video"] = ()

    assert background.get_background_config("video") == options["gta"]
