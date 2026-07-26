"""Website account values must be consumed directly by every upload adapter."""

from unittest.mock import Mock

from uploads.facebook import FacebookAdapter
from uploads.instagram import InstagramAdapter
from uploads.tiktok import TikTokAdapter
from uploads.youtube import YouTubeAdapter


def _no_legacy_file(_path):
    raise AssertionError("adapter tried a legacy token file despite direct credentials")


def _response(payload):
    response = Mock()
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


def test_tiktok_accepts_write_only_access_token(monkeypatch):
    adapter = TikTokAdapter({"access_token": "direct-access-token"})
    monkeypatch.setattr(adapter, "_read_token_file", _no_legacy_file)
    post = Mock(return_value=_response({
        "data": {"privacy_level_options": ["SELF_ONLY"]},
        "error": {"code": "ok", "message": ""},
    }))
    monkeypatch.setattr(adapter.session, "post", post)

    assert adapter.authenticate() is True
    assert post.call_args.kwargs["headers"]["Authorization"] == "Bearer direct-access-token"


def test_instagram_accepts_write_only_access_token(monkeypatch):
    adapter = InstagramAdapter({"access_token": "direct-instagram-token"})
    monkeypatch.setattr(adapter, "_read_token_file", _no_legacy_file)
    get = Mock(return_value=_response({"id": "instagram-user", "username": "creator"}))
    monkeypatch.setattr("uploads.instagram.requests.get", get)

    assert adapter.authenticate() is True
    assert get.call_args.kwargs["params"]["access_token"] == "direct-instagram-token"


def test_facebook_accepts_write_only_page_token(monkeypatch):
    adapter = FacebookAdapter({"page_id": "page-1", "access_token": "direct-page-token"})
    monkeypatch.setattr(adapter, "_read_token_file", Mock(return_value=None))
    get = Mock(return_value=_response({"id": "page-1", "name": "Creator page"}))
    monkeypatch.setattr("uploads.facebook.requests.get", get)

    assert adapter.authenticate() is True
    assert get.call_args.kwargs["params"]["access_token"] == "direct-page-token"


def test_youtube_accepts_write_only_refresh_token(monkeypatch):
    adapter = YouTubeAdapter({
        "client_id": "client-id",
        "client_secret": "client-secret",
        "refresh_token": "direct-refresh-token",
    })
    monkeypatch.setattr(adapter, "_read_token_file", _no_legacy_file)
    service = object()
    monkeypatch.setattr("googleapiclient.discovery.build", Mock(return_value=service))

    assert adapter.authenticate() is True
    assert adapter.youtube_service is service
