"""
Playwright Session Manager

Provides a reusable Playwright browser session that can be shared across
multiple screenshot capture operations to improve performance and reduce
resource usage.
"""
from __future__ import annotations

import atexit
import os
from typing import Optional, Tuple

from playwright.sync_api import Browser, BrowserContext, Page, ViewportSize, sync_playwright

from utils import settings
from utils.browser_runtime import launch_compatible_chromium
from utils.console import print_substep

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)


class PlaywrightSessionManager:
    """Manages a persistent Playwright browser session."""

    _instance: Optional["PlaywrightSessionManager"] = None

    def __init__(self) -> None:
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._context_signature: Optional[Tuple[int, int, float, str]] = None
        self._cookies_applied: bool = False
        self._is_logged_in: bool = False

    @classmethod
    def get_instance(cls) -> "PlaywrightSessionManager":
        if cls._instance is None:
            cls._instance = cls()
            atexit.register(cls._instance.cleanup)
        return cls._instance

    # ---------------------------------------------------------------------
    # Configuration helpers
    # ---------------------------------------------------------------------
    def _should_reuse_browser(self) -> bool:
        try:
            return settings.config.get("settings", {}).get("playwright", {}).get("reuse_browser", False)
        except AttributeError:
            return False

    def _get_launch_timeout(self) -> int:
        try:
            return settings.config.get("settings", {}).get("playwright", {}).get("launch_timeout", 30000)
        except AttributeError:
            return 30000

    # ---------------------------------------------------------------------
    # Lifecycle management
    # ---------------------------------------------------------------------
    def _ensure_playwright_started(self) -> None:
        if self._playwright is None:
            print_substep("Starting Playwright engine for persistent browser session...")
            self._playwright = sync_playwright().start()

        if self._browser is None or not self._browser.is_connected():
            print_substep("Launching persistent Chromium browser instance...")
            timeout = self._get_launch_timeout()
            launch_options = {"headless": True}
            if timeout > 0:
                launch_options["timeout"] = timeout
            self._browser = launch_compatible_chromium(
                self._playwright.chromium,
                **launch_options,
            )

    def _ensure_context(self, width: int, height: int, device_scale_factor: float, lang: str) -> None:
        signature = (width, height, device_scale_factor, lang)
        if self._context is not None and self._context_signature == signature:
            return

        if self._context is not None:
            try:
                self._context.close()
            except Exception:
                pass

        self._context = self._browser.new_context(
            locale=lang or "en-us",
            color_scheme="dark",
            viewport=ViewportSize(width=width, height=height),
            device_scale_factor=device_scale_factor,
            user_agent=USER_AGENT,
        )
        self._context_signature = signature
        self._page = None
        self._cookies_applied = False
        self._is_logged_in = False
        print_substep(
            "Created Playwright browser context (viewport: %sx%s, DSF: %.2f)."
            % (width, height, device_scale_factor)
        )

    def _ensure_page(self) -> None:
        if self._page is None or self._page.is_closed():
            self._page = self._context.new_page()

    def _apply_cookies_once(self, cookies: list) -> None:
        if not self._cookies_applied and cookies:
            self._context.add_cookies(cookies)
            self._cookies_applied = True

    def _perform_login_if_needed(self, cookies: list) -> None:
        if self._is_logged_in:
            return

        self._apply_cookies_once(cookies)
        self._ensure_page()

        print_substep("Logging in to Reddit (persistent session)...")
        page = self._page
        page.goto("https://www.reddit.com/login", timeout=0)
        page.set_viewport_size(ViewportSize(width=1920, height=1080))
        page.wait_for_load_state()

        creds = dict(settings.config.get("reddit", {}).get("creds", {}))
        for key in ("username", "password"):
            override = os.getenv(f"VIDEOMAKER2_REDDIT_{key.upper()}")
            if override:
                creds[key] = override
        page.locator('input[name="username"]').fill(creds.get("username", ""))
        page.locator('input[name="password"]').fill(creds.get("password", ""))
        page.get_by_role("button", name="Log In").click()
        page.wait_for_timeout(5000)

        login_error_div = page.locator(".AnimatedForm__errorMessage").first
        if login_error_div.is_visible():
            login_error_message = login_error_div.inner_text().strip()
            if login_error_message:
                print_substep(
                    "Your reddit credentials are incorrect! Please modify them accordingly in the config.toml file.",
                    style="red",
                )
                try:
                    page.close()
                except Exception:
                    pass
                self._page = None
                self._is_logged_in = False
                raise RuntimeError("Invalid Reddit credentials")

        page.wait_for_load_state()
        self._is_logged_in = True
        print_substep("Reddit login successful (persistent session).", style="green")

    # ---------------------------------------------------------------------
    # Public API
    # ---------------------------------------------------------------------
    def get_page(
        self,
        width: int,
        height: int,
        device_scale_factor: float,
        cookies: list,
        lang: str = "en-us",
    ) -> Optional[Page]:
        if not self._should_reuse_browser():
            return None

        cold_start = self._browser is None or (self._browser and not self._browser.is_connected())
        self._ensure_playwright_started()
        self._ensure_context(width, height, device_scale_factor, lang or "en-us")
        self._ensure_page()
        self._perform_login_if_needed(cookies)

        if cold_start:
            print_substep("Cold start complete: persistent Playwright browser ready.", style="cyan")
        else:
            print_substep("Reusing persistent Playwright browser session.", style="cyan")

        return self._page

    def get_context(self) -> Optional[BrowserContext]:
        return self._context

    def reset(self) -> None:
        print_substep("Resetting Playwright browser session...")
        if self._page is not None:
            try:
                if not self._page.is_closed():
                    self._page.close()
            except Exception:
                pass
            self._page = None

        if self._context is not None:
            try:
                self._context.close()
            except Exception:
                pass
            self._context = None

        if self._browser is not None:
            try:
                if self._browser.is_connected():
                    self._browser.close()
            except Exception:
                pass
            self._browser = None

        if self._playwright is not None:
            try:
                self._playwright.stop()
            except Exception:
                pass
            self._playwright = None

        self._context_signature = None
        self._cookies_applied = False
        self._is_logged_in = False
        print_substep("Browser session reset complete.", style="green")

    def cleanup(self) -> None:
        if self._browser is not None and self._browser.is_connected():
            print_substep("Cleaning up persistent Playwright session at exit...")
            self.reset()


def get_session_manager() -> PlaywrightSessionManager:
    return PlaywrightSessionManager.get_instance()
