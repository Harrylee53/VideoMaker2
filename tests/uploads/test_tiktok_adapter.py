"""Tests for the current TikTok Content Posting API adapter."""

from unittest.mock import MagicMock

import pytest
import requests

from uploads.exceptions import AuthenticationError, QuotaExceededError, ValidationError
from uploads.models import UploadJob, UploadStatus
from uploads.tiktok import TikTokAdapter


def _response(payload=None, status_code=200):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload or {}
    response.raise_for_status.return_value = None
    return response


def _job(video_path, visibility="public"):
    return UploadJob(
        job_id="test-123",
        platform="tiktok",
        video_path=str(video_path),
        title="Test Video",
        description="Test description",
        tags=["test", "video"],
        visibility=visibility,
    )


class TestTikTokAdapter:
    def test_platform_name(self, tiktok_config):
        assert TikTokAdapter(tiktok_config).platform_name == "tiktok"

    def test_authentication_requires_oauth_access_token(self, tiktok_config):
        adapter = TikTokAdapter(tiktok_config)
        adapter._read_token_file = MagicMock(return_value=None)
        with pytest.raises(AuthenticationError, match="access token not found"):
            adapter.authenticate()

    def test_browser_assisted_authentication_requires_no_token(self, tmp_path):
        adapter = TikTokAdapter({
            "upload_mode": "browser_assisted",
            "profile_dir": str(tmp_path / "profiles"),
            "browser_profile": "Main Account",
        })

        assert adapter.authenticate() is True
        assert adapter._authenticated is True
        assert adapter._browser_profile_dir() == tmp_path / "profiles" / "Main-Account"

    def test_browser_assisted_upload_dispatches_without_api(self, tmp_path, test_video_file):
        adapter = TikTokAdapter({
            "upload_mode": "browser_assisted",
            "profile_dir": str(tmp_path / "profiles"),
        })
        adapter._upload_with_browser = MagicMock(return_value={
            "platform_id": "browser-job",
            "platform_url": "https://www.tiktok.com/tiktokstudio/content",
        })

        result = adapter.upload(_job(test_video_file))

        assert result["platform_id"] == "browser-job"
        adapter._upload_with_browser.assert_called_once()

    def test_browser_login_attempt_limit_stops_without_retrying(self, event_collector):
        adapter = TikTokAdapter(
            {"upload_mode": "browser_assisted"},
            event_callback=event_collector,
        )
        page = MagicMock()
        page.is_closed.return_value = False
        page.locator.return_value.inner_text.return_value = (
            "Maximum number of attempts reached. Try again later."
        )

        with pytest.raises(QuotaExceededError, match="temporarily blocked"):
            adapter._wait_for_upload_page(page, _job("video.mp4"))

        assert any(event.event_type == "action_required" for event in event_collector.events)
        page.goto.assert_not_called()

    def test_legacy_string_hashtags_are_normalized(self):
        adapter = TikTokAdapter({
            "max_hashtags": 3,
            "default_hashtags": "['reddit', 'storytime']",
        })
        adapter.creator_info = {"privacy_level_options": ["PUBLIC_TO_EVERYONE"]}

        payload = adapter.prepare_payload(_job("video.mp4"))

        assert "#test" in payload["title"]
        assert "#reddit" in payload["title"]

    def test_authentication_queries_creator_permissions(self):
        adapter = TikTokAdapter({"access_token": "oauth-token"})
        adapter.session = MagicMock()
        adapter._read_token_file = MagicMock(side_effect=AssertionError("legacy file read"))
        adapter.session.post.return_value = _response({
            "data": {
                "creator_username": "creator",
                "privacy_level_options": ["PUBLIC_TO_EVERYONE", "SELF_ONLY"],
            },
            "error": {"code": "ok", "message": ""},
        })

        assert adapter.authenticate() is True
        assert adapter._auth_token == "oauth-token"
        assert adapter.creator_info["creator_username"] == "creator"
        assert adapter.session.post.call_args.args[0].endswith("/creator_info/query/")

    def test_prepare_payload_honors_creator_privacy(self):
        adapter = TikTokAdapter({})
        adapter.creator_info = {"privacy_level_options": ["SELF_ONLY"]}
        with pytest.raises(ValidationError, match="does not allow public"):
            adapter.prepare_payload(_job("video.mp4"))

    def test_prepare_payload_and_hashtag_limit(self):
        adapter = TikTokAdapter({"max_hashtags": 2})
        adapter.creator_info = {"privacy_level_options": ["PUBLIC_TO_EVERYONE"]}
        payload = adapter.prepare_payload(_job("video.mp4"))
        assert payload["privacy_level"] == "PUBLIC_TO_EVERYONE"
        assert payload["title"].count("#") == 2
        assert payload["is_aigc"] is True

    def test_chunk_plan_merges_small_final_remainder(self):
        adapter = TikTokAdapter({})
        chunk_size, count = adapter._chunk_plan(65 * 1024 * 1024)
        assert chunk_size == 32 * 1024 * 1024
        assert count == 2

    def test_upload_uses_init_and_sequential_content_ranges(self, test_video_file, event_collector):
        adapter = TikTokAdapter({"access_token": "oauth-token"}, event_callback=event_collector)
        adapter.session = MagicMock()
        adapter._authenticated = True
        adapter.creator_info = {"privacy_level_options": ["PUBLIC_TO_EVERYONE"]}
        adapter.session.post.return_value = _response({
            "data": {"publish_id": "publish-123", "upload_url": "https://upload.example/video"},
            "error": {"code": "ok", "message": ""},
        })
        adapter.session.put.return_value = _response(status_code=201)

        result = adapter.upload(_job(test_video_file))

        assert result["platform_id"] == "publish-123"
        assert adapter.session.post.call_args.kwargs["json"]["source_info"]["source"] == "FILE_UPLOAD"
        headers = adapter.session.put.call_args.kwargs["headers"]
        assert headers["Content-Range"].startswith("bytes 0-")
        assert headers["Content-Length"] == str(len(adapter.session.put.call_args.kwargs["data"]))
        assert len(event_collector.events) > 0

    def test_upload_maps_rate_limit(self, test_video_file):
        adapter = TikTokAdapter({"access_token": "oauth-token"})
        adapter.session = MagicMock()
        adapter._authenticated = True
        adapter.creator_info = {"privacy_level_options": ["PUBLIC_TO_EVERYONE"]}
        response = _response(status_code=429)
        adapter.session.post.side_effect = requests.exceptions.HTTPError(response=response)
        with pytest.raises(QuotaExceededError):
            adapter.upload(_job(test_video_file))

    def test_uploaded_job_enters_processing(self, test_video_file):
        adapter = TikTokAdapter({"access_token": "oauth-token"})
        adapter.session = MagicMock()
        adapter._authenticated = True
        adapter.creator_info = {"privacy_level_options": ["PUBLIC_TO_EVERYONE"]}
        adapter.session.post.return_value = _response({
            "data": {"publish_id": "publish-123", "upload_url": "https://upload.example/video"},
            "error": {"code": "ok", "message": ""},
        })
        adapter.session.put.return_value = _response(status_code=201)
        job = _job(test_video_file)
        adapter.upload(job)
        assert job.status == UploadStatus.PROCESSING
