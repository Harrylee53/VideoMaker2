"""TikTok upload adapter with API and browser-assisted publishing modes."""

import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

from uploads.base import BaseUploadAdapter
from uploads.exceptions import (
    AuthenticationError,
    FileError,
    NetworkError,
    PlatformError,
    QuotaExceededError,
    UploadException,
    ValidationError,
)
from uploads.models import UploadJob, UploadStatus

logger = logging.getLogger(__name__)


class TikTokAdapter(BaseUploadAdapter):
    """Publish with TikTok's API or prepare a post in TikTok Studio."""

    BASE_URL = "https://open.tiktokapis.com"
    CREATOR_INFO_URL = f"{BASE_URL}/v2/post/publish/creator_info/query/"
    UPLOAD_INIT_URL = f"{BASE_URL}/v2/post/publish/video/init/"
    STATUS_URL = f"{BASE_URL}/v2/post/publish/status/fetch/"

    MIN_CHUNK_SIZE = 5 * 1024 * 1024
    DEFAULT_CHUNK_SIZE = 32 * 1024 * 1024
    MAX_CHUNK_SIZE = 64 * 1024 * 1024
    MAX_FILE_SIZE = 4 * 1024 * 1024 * 1024
    BROWSER_UPLOAD_URL = "https://www.tiktok.com/tiktokstudio/upload"
    LOGIN_ATTEMPT_LIMIT_PATTERN = re.compile(
        r"(maximum number of attempts (?:has been )?reached|too many (?:login |sign[- ]?in )?attempts)",
        re.IGNORECASE,
    )

    def __init__(self, config: Dict[str, Any], event_callback: Optional[callable] = None):
        super().__init__(config, event_callback)
        self.session = requests.Session()
        self.creator_info: Dict[str, Any] = {}

    @property
    def platform_name(self) -> str:
        """Return platform name."""
        return "tiktok"

    @property
    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._auth_token}",
            "Content-Type": "application/json; charset=UTF-8",
        }

    @staticmethod
    def _api_error(payload: Dict[str, Any]) -> Tuple[str, str]:
        error = payload.get("error") or {}
        return str(error.get("code", "unknown")), str(error.get("message", "Unknown error"))

    def _checked_json(self, response: requests.Response, action: str) -> Dict[str, Any]:
        response.raise_for_status()
        payload = response.json() or {}
        code, message = self._api_error(payload)
        if code != "ok":
            if code in {"access_token_invalid", "scope_not_authorized"}:
                raise AuthenticationError(f"TikTok {action} failed: {message}", platform="tiktok")
            if code in {"rate_limit_exceeded", "spam_risk_too_many_posts", "reached_active_user_cap"}:
                raise QuotaExceededError(f"TikTok {action} failed: {message}")
            raise PlatformError(
                f"TikTok {action} failed: {message}",
                platform="tiktok",
                error_code=code,
            )
        return payload.get("data") or {}

    @property
    def upload_mode(self) -> str:
        """Return the configured upload implementation."""
        value = str(self.config.get("upload_mode", "official_api")).strip().lower()
        aliases = {
            "api": "official_api",
            "official": "official_api",
            "browser": "browser_assisted",
            "assisted": "browser_assisted",
        }
        return aliases.get(value, value)

    def authenticate(self) -> bool:
        """Validate API access or initialize a durable browser-profile account."""
        if self.upload_mode == "browser_assisted":
            self._browser_profile_dir().mkdir(parents=True, exist_ok=True)
            self._authenticated = True
            return True
        if self.upload_mode != "official_api":
            raise ValidationError(
                "TikTok upload_mode must be browser_assisted or official_api",
                field="upload_mode",
            )

        token_path = self.config.get("access_token_path", "secrets/tiktok_access_token.txt")
        access_token = self.config.get("access_token") or self._read_token_file(token_path)
        if not access_token:
            raise AuthenticationError(
                "TikTok access token not found. Connect a TikTok developer app with video.publish permission.",
                platform="tiktok",
            )

        self._auth_token = access_token
        try:
            response = self.session.post(self.CREATOR_INFO_URL, headers=self._headers, timeout=20)
            self.creator_info = self._checked_json(response, "authentication")
            if not self.creator_info.get("privacy_level_options"):
                raise AuthenticationError(
                    "TikTok did not return publishing permissions for this account.",
                    platform="tiktok",
                )
            self._authenticated = True
            return True
        except UploadException:
            raise
        except requests.exceptions.RequestException as exc:
            raise AuthenticationError(
                f"TikTok authentication failed: {exc}", platform="tiktok"
            ) from exc

    def refresh_token(self) -> bool:
        """Tokens are refreshed through TikTok OAuth, not from a user session cookie."""
        if self.upload_mode == "browser_assisted":
            return True
        logger.info("TikTok access-token refresh must be completed through OAuth")
        return False

    @staticmethod
    def _tag_list(value: Any) -> List[str]:
        """Normalize tags from TOML arrays and legacy stringified arrays."""
        if isinstance(value, (list, tuple)):
            return [str(item).strip().lstrip("#") for item in value if str(item).strip()]
        if isinstance(value, str):
            return [
                item.strip().strip("'\"").lstrip("#")
                for item in value.strip("[]").split(",")
                if item.strip().strip("'\"")
            ]
        return []

    def prepare_payload(self, job: UploadJob) -> Dict[str, Any]:
        """Prepare post metadata while honoring the creator's available privacy choices."""
        visibility = job.visibility.lower()
        privacy_map = {
            "public": "PUBLIC_TO_EVERYONE",
            "friends": "MUTUAL_FOLLOW_FRIENDS",
            "private": "SELF_ONLY",
        }
        if visibility not in privacy_map:
            raise ValidationError(
                f"Invalid visibility: {visibility}. Must be public, friends, or private",
                field="visibility",
            )

        privacy_level = privacy_map[visibility]
        allowed = self.creator_info.get("privacy_level_options") or []
        if allowed and privacy_level not in allowed:
            raise ValidationError(
                f"TikTok does not allow {visibility} posts for this account. Choose an available privacy option.",
                field="visibility",
            )

        max_hashtags = int(self.config.get("max_hashtags", 8))
        hashtags = (self._tag_list(job.tags) + self._tag_list(
            self.config.get("default_hashtags", [])
        ))[:max_hashtags]
        caption = (job.description or job.title)[:2200]
        if hashtags:
            hashtag_text = " ".join(f"#{tag.lstrip('#')}" for tag in hashtags)
            caption = f"{caption[:max(0, 2199 - len(hashtag_text))]} {hashtag_text}".strip()

        return {
            "title": caption,
            "privacy_level": privacy_level,
            "disable_duet": self.creator_info.get("duet_disabled", False)
            or not self.config.get("duet_enabled", False),
            "disable_stitch": self.creator_info.get("stitch_disabled", False)
            or not self.config.get("stitch_enabled", False),
            "disable_comment": self.creator_info.get("comment_disabled", False),
            "video_cover_timestamp_ms": 1000,
            "brand_content_toggle": bool(self.config.get("brand_content", False)),
            "brand_organic_toggle": bool(self.config.get("brand_organic", False)),
            "is_aigc": bool(self.config.get("is_aigc", True)),
        }

    def _browser_profile_dir(self) -> Path:
        """Return a stable, account-specific browser profile directory."""
        base = Path(str(self.config.get("profile_dir", "profiles/tiktok"))).expanduser()
        if not base.is_absolute():
            profiles_root = os.getenv("VIDEOMAKER2_PROFILES_DIR")
            if profiles_root:
                base = Path(profiles_root).expanduser().resolve() / "tiktok"
            else:
                from backend.utils.user_data import resolve_user_data_paths

                base = resolve_user_data_paths().profiles_dir / "tiktok"
        profile_name = re.sub(
            r"[^a-zA-Z0-9_-]",
            "-",
            str(self.config.get("browser_profile", "main")),
        ).strip("-") or "main"
        return base.resolve() / profile_name

    def _launch_browser_context(self, playwright):
        """Launch a visible persistent Edge/Chrome context with Chromium fallback."""
        profile_dir = self._browser_profile_dir()
        profile_dir.mkdir(parents=True, exist_ok=True)
        channel = str(self.config.get("browser_channel", "msedge")).strip() or "msedge"
        options = {
            "headless": False,
            "no_viewport": True,
            "args": ["--start-maximized"],
        }
        try:
            return playwright.chromium.launch_persistent_context(
                str(profile_dir), channel=channel, **options
            )
        except Exception as channel_error:
            logger.warning("Could not launch TikTok browser channel %s: %s", channel, channel_error)
            try:
                return playwright.chromium.launch_persistent_context(
                    str(profile_dir), **options
                )
            except Exception as fallback_error:
                raise PlatformError(
                    "Could not open the TikTok publishing browser. Install Microsoft Edge or run "
                    "'python -m playwright install chromium'.",
                    platform="tiktok",
                ) from fallback_error

    def _wait_for_upload_page(self, page, job: UploadJob):
        """Wait for login to finish and return TikTok Studio's file input."""
        login_timeout = int(self.config.get("browser_login_timeout_seconds", 600))
        deadline = time.monotonic() + max(30, login_timeout)
        redirected_from_urls = set()
        login_notice_sent = False
        while time.monotonic() < deadline:
            if page.is_closed():
                raise PlatformError("TikTok browser was closed before login completed", platform="tiktok")

            try:
                body_text = page.locator("body").inner_text(timeout=1000)
                if self.LOGIN_ATTEMPT_LIMIT_PATTERN.search(body_text):
                    message = (
                        "TikTok has temporarily blocked more sign-in attempts. Stop retrying, "
                        "wait for TikTok's cooldown, then sign in at tiktok.com in a normal "
                        "browser before retrying this upload."
                    )
                    self._emit_event("action_required", job, {"message": message})
                    raise QuotaExceededError(message)
            except QuotaExceededError:
                raise
            except Exception:
                # The body may not be available while TikTok is navigating.
                pass

            file_input = page.locator('input[type="file"]').first
            try:
                # TikTok keeps the native file input visually hidden; Playwright
                # can still assign a file to it once the uploader has rendered.
                if file_input.count():
                    return file_input
            except Exception:
                pass

            if not login_notice_sent:
                self._emit_event("action_required", job, {
                    "message": "Sign in to TikTok in the opened browser. The login will be remembered."
                })
                login_notice_sent = True

            current_url = page.url
            if (
                "/login" not in current_url
                and current_url != self.BROWSER_UPLOAD_URL
                and current_url not in redirected_from_urls
            ):
                try:
                    redirected_from_urls.add(current_url)
                    page.goto(self.BROWSER_UPLOAD_URL, wait_until="domcontentloaded", timeout=30000)
                except Exception:
                    pass
            page.wait_for_timeout(1000)
        raise AuthenticationError(
            "Timed out waiting for TikTok login in the publishing browser",
            platform="tiktok",
        )

    def _fill_browser_caption(self, page, caption: str) -> None:
        """Fill TikTok Studio's current caption editor when it is available."""
        editor = page.locator('div[contenteditable="true"]').first
        try:
            editor.wait_for(state="visible", timeout=120000)
            editor.fill(caption)
        except Exception as exc:
            logger.warning("TikTok caption could not be filled automatically: %s", exc)

    def _wait_for_manual_post(self, page, job: UploadJob) -> None:
        """Keep the browser open until the user clicks TikTok's final Post button."""
        review_timeout = int(self.config.get("browser_review_timeout_seconds", 1800))
        deadline = time.monotonic() + max(60, review_timeout)
        post_was_visible = False
        upload_url = page.url
        self._emit_event("action_required", job, {
            "message": "Review the TikTok post in the browser, then click Post. Do not close the window first."
        })
        while time.monotonic() < deadline:
            if page.is_closed():
                raise PlatformError(
                    "TikTok browser was closed before the post was confirmed",
                    platform="tiktok",
                )
            try:
                post_button = page.get_by_role(
                    "button", name=re.compile(r"^(post|schedule)$", re.IGNORECASE)
                ).first
                visible = bool(post_button.count() and post_button.is_visible())
                post_was_visible = post_was_visible or visible
                current_url = page.url
                success_text = page.get_by_text(
                    re.compile(r"(uploaded to tiktok|upload another video|manage your posts)", re.I)
                ).first
                confirmed = bool(success_text.count() and success_text.is_visible())
                navigated = current_url != upload_url and "tiktokstudio/upload" not in current_url
                if confirmed or (post_was_visible and (navigated or not visible)):
                    page.wait_for_timeout(2000)
                    return
            except Exception:
                if page.is_closed():
                    raise PlatformError(
                        "TikTok browser was closed before the post was confirmed",
                        platform="tiktok",
                    )
            page.wait_for_timeout(1000)
        raise PlatformError(
            "Timed out waiting for the final TikTok Post confirmation",
            platform="tiktok",
        )

    def _upload_with_browser(self, job: UploadJob) -> Dict[str, Any]:
        """Prepare a TikTok Studio upload and leave the final Post click to the user."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise PlatformError(
                "Browser-assisted TikTok upload requires the Playwright package",
                platform="tiktok",
            ) from exc

        metadata = self.prepare_payload(job)
        job.status = UploadStatus.PREPARING
        self._emit_event("preparing", job, {"mode": "browser_assisted"})
        with sync_playwright() as playwright:
            context = self._launch_browser_context(playwright)
            try:
                page = context.pages[0] if context.pages else context.new_page()
                page.goto(self.BROWSER_UPLOAD_URL, wait_until="domcontentloaded", timeout=60000)
                file_input = self._wait_for_upload_page(page, job)
                job.status = UploadStatus.UPLOADING
                self._emit_event("upload_start", job, {"mode": "browser_assisted"})
                file_input.set_input_files(str(Path(job.video_path).resolve()))
                self._fill_browser_caption(page, metadata["title"])
                self._wait_for_manual_post(page, job)
                result = {
                    "platform_id": f"browser-{job.job_id}",
                    "platform_url": "https://www.tiktok.com/tiktokstudio/content",
                    "note": "TikTok Studio accepted the post after manual review.",
                    "mode": "browser_assisted",
                }
                self._emit_event("upload_complete", job, result)
                return result
            finally:
                try:
                    context.close()
                except Exception:
                    pass

    def _chunk_plan(self, file_size: int) -> Tuple[int, int]:
        if file_size < self.MIN_CHUNK_SIZE:
            return file_size, 1
        chunk_size = min(self.DEFAULT_CHUNK_SIZE, self.MAX_CHUNK_SIZE)
        full_chunks = file_size // chunk_size
        remainder = file_size % chunk_size
        if remainder and remainder < self.MIN_CHUNK_SIZE and full_chunks:
            return chunk_size, full_chunks
        return chunk_size, full_chunks + (1 if remainder else 0)

    def _initialize_upload(self, metadata: Dict[str, Any], file_size: int) -> Tuple[str, str]:
        chunk_size, total_chunks = self._chunk_plan(file_size)
        response = self.session.post(
            self.UPLOAD_INIT_URL,
            headers=self._headers,
            json={
                "post_info": metadata,
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": file_size,
                    "chunk_size": chunk_size,
                    "total_chunk_count": total_chunks,
                },
            },
            timeout=30,
        )
        data = self._checked_json(response, "upload initialization")
        if not data.get("publish_id") or not data.get("upload_url"):
            raise PlatformError("TikTok did not return an upload URL", platform="tiktok")
        return data["publish_id"], data["upload_url"]

    def _send_chunks(self, job: UploadJob, upload_url: str, file_size: int) -> None:
        chunk_size, total_chunks = self._chunk_plan(file_size)
        uploaded = 0
        with Path(job.video_path).open("rb") as video_file:
            for index in range(total_chunks):
                remaining = file_size - uploaded
                read_size = remaining if index == total_chunks - 1 else chunk_size
                chunk = video_file.read(read_size)
                if not chunk:
                    raise FileError("Video ended before upload completed", file_path=job.video_path)
                last_byte = uploaded + len(chunk) - 1
                response = self.session.put(
                    upload_url,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Length": str(len(chunk)),
                        "Content-Range": f"bytes {uploaded}-{last_byte}/{file_size}",
                    },
                    data=chunk,
                    timeout=300,
                )
                if response.status_code not in {201, 206}:
                    response.raise_for_status()
                uploaded += len(chunk)
                percentage = uploaded / file_size * 100
                job.update_progress(uploaded, file_size, f"Uploading: {percentage:.1f}%")
                self._emit_event("progress", job, {"percentage": percentage})

    def upload(self, job: UploadJob) -> Dict[str, Any]:
        """Upload through the selected TikTok publishing mode."""
        if not self.validate_file(job.video_path):
            raise FileError(f"Video file not found or invalid: {job.video_path}", file_path=job.video_path)
        file_size = self.get_file_size(job.video_path)
        if file_size > self.MAX_FILE_SIZE:
            raise ValidationError(
                f"Video file too large: {file_size} bytes. Maximum: {self.MAX_FILE_SIZE} bytes",
                field="video_file",
            )
        if not self._authenticated:
            self.authenticate()

        if self.upload_mode == "browser_assisted":
            return self._upload_with_browser(job)

        job.status = UploadStatus.PREPARING
        self._emit_event("preparing", job)
        metadata = self.prepare_payload(job)

        try:
            publish_id, upload_url = self._initialize_upload(metadata, file_size)
            job.status = UploadStatus.UPLOADING
            self._emit_event("upload_start", job, {"file_size": file_size})
            self._send_chunks(job, upload_url, file_size)
            job.status = UploadStatus.PROCESSING
            self._emit_event("processing", job, {"publish_id": publish_id})
            result = {
                "platform_id": publish_id,
                "platform_url": "",
                "note": "TikTok accepted the video and is processing the post.",
            }
            self._emit_event("upload_complete", job, result)
            return result
        except UploadException:
            raise
        except requests.exceptions.Timeout as exc:
            raise NetworkError("TikTok upload timed out", retryable=True) from exc
        except requests.exceptions.RequestException as exc:
            status_code = getattr(exc.response, "status_code", None)
            if status_code == 401:
                raise AuthenticationError("TikTok access token expired", platform="tiktok") from exc
            if status_code == 429:
                raise QuotaExceededError("TikTok rate limit exceeded. Try again later.") from exc
            raise NetworkError(f"Network error during TikTok upload: {exc}", retryable=True) from exc
