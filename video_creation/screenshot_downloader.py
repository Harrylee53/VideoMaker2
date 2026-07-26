import json
import re
from pathlib import Path
from typing import Final, Optional, Tuple

from playwright.sync_api import Error, Page, TimeoutError, ViewportSize, sync_playwright

from utils import settings
from utils.console import thread_safe_track as track, print_step, print_substep
from utils.imagenarator import imagemaker
from utils.playwright import clear_cookie_by_name
from utils.browser_runtime import launch_compatible_chromium
from utils.playwright_session_manager import USER_AGENT, get_session_manager
from utils.videos import save_data

__all__ = ["get_screenshots_of_reddit_posts"]

LOGIN_URL = "https://www.reddit.com/login"
COMMENT_BASE_URL = "https://new.reddit.com/"
LOGIN_VIEWPORT = ViewportSize(width=1920, height=1080)


def _get_playwright_settings() -> Tuple[bool, int]:
    playwright_settings = settings.config.get("settings", {}).get("playwright", {})
    reuse = bool(playwright_settings.get("reuse_browser", False))
    timeout = int(playwright_settings.get("launch_timeout", 30000))
    return reuse, timeout


def _resolve_theme(storymode: bool) -> Tuple[Path, Tuple[int, int, int, int], Tuple[int, int, int], bool]:
    theme = settings.config["settings"]["theme"]
    data_dir = Path("video_creation/data")

    if theme == "dark":
        cookie_path = data_dir / "cookie-dark-mode.json"
        bgcolor = (33, 33, 36, 255)
        txtcolor = (240, 240, 240)
        transparent = False
    elif theme == "transparent":
        cookie_path = data_dir / "cookie-dark-mode.json"
        if storymode:
            bgcolor = (0, 0, 0, 0)
            txtcolor = (255, 255, 255)
            transparent = True
        else:
            bgcolor = (33, 33, 36, 255)
            txtcolor = (240, 240, 240)
            transparent = False
    else:
        cookie_path = data_dir / "cookie-light-mode.json"
        bgcolor = (255, 255, 255, 255)
        txtcolor = (0, 0, 0)
        transparent = False

    return cookie_path, bgcolor, txtcolor, transparent


def _load_cookies(cookie_path: Path) -> list:
    with cookie_path.open(encoding="utf-8") as cookie_file:
        return json.load(cookie_file)


def _perform_login(page: Page) -> None:
    print_substep("Logging in to Reddit...")
    page.goto(LOGIN_URL, timeout=0)
    page.set_viewport_size(LOGIN_VIEWPORT)
    page.wait_for_load_state()

    credentials = settings.config["reddit"]["creds"]
    page.locator('input[name="username"]').fill(credentials["username"])
    page.locator('input[name="password"]').fill(credentials["password"])
    page.get_by_role("button", name="Log In").click()
    page.wait_for_timeout(5000)

    login_error_div = page.locator(".AnimatedForm__errorMessage").first
    if login_error_div.is_visible():
        login_error_message = login_error_div.inner_text()
        if login_error_message.strip() != "":
            print_substep(
                "Your reddit credentials are incorrect! Please modify them accordingly in the config.toml file.",
                style="red",
            )
            exit()

    page.wait_for_load_state()


def _capture_post_content(
    page: Page,
    context,
    reddit_object: dict,
    screenshot_num: int,
    reddit_id: str,
    width: int,
    height: int,
    lang: str,
    storymode: bool,
    bgcolor: Tuple[int, int, int, int],
    txtcolor: Tuple[int, int, int],
    transparent: bool,
) -> int:
    page.wait_for_load_state()

    if page.locator("#redesign-beta-optin-btn").is_visible():
        clear_cookie_by_name(context, "redesign_optout")
        page.reload()

    page.goto(reddit_object["thread_url"], timeout=0)
    page.set_viewport_size(ViewportSize(width=width, height=height))
    page.wait_for_load_state()
    page.wait_for_timeout(5000)

    if page.locator(
        "#t3_12hmbug > div > div._3xX726aBn29LDbsDtzr_6E._1Ap4F5maDtT1E1YuCiaO0r.D3IL3FD0RFy_mkKLPwL4 > div > div > button"
    ).is_visible():
        print_substep("Post is NSFW. You are spicy...")
        page.locator(
            "#t3_12hmbug > div > div._3xX726aBn29LDbsDtzr_6E._1Ap4F5maDtT1E1YuCiaO0r.D3IL3FD0RFy_mkKLPwL4 > div > div > button"
        ).click()
        page.wait_for_load_state()

    if page.locator(
        "#SHORTCUT_FOCUSABLE_DIV > div:nth-child(7) > div > div > div > header > div > div._1m0iFpls1wkPZJVo38-LSh > button > i"
    ).is_visible():
        page.locator(
            "#SHORTCUT_FOCUSABLE_DIV > div:nth-child(7) > div > div > div > header > div > div._1m0iFpls1wkPZJVo38-LSh > button > i"
        ).click()

    if lang:
        print_substep("Translating post...")
        import translators
        texts_in_tl = translators.translate_text(
            reddit_object["thread_title"],
            to_language=lang,
            translator="google",
        )

        page.evaluate(
            'tl_content => document.querySelector(\'[data-adclicklocation="title"] > div > div > h1\').textContent = tl_content',
            texts_in_tl,
        )
    else:
        print_substep("Skipping translation...")


    postcontentpath = Path(f"assets/temp/{reddit_id}/png/title.png")
    try:
        if settings.config["settings"]["zoom"] != 1:
            zoom = settings.config["settings"]["zoom"]
            page.evaluate("document.body.style.zoom=" + str(zoom))
            location = page.locator("shreddit-post").bounding_box()
            for key in location:
                location[key] = float("{:.2f}".format(location[key] * zoom))
            page.screenshot(clip=location, path=str(postcontentpath))
        else:
            page.locator("shreddit-post").screenshot(path=str(postcontentpath))
    except Exception as e:
        print_substep("Something went wrong!", style="red")
        resp = input(
            "Something went wrong with making the screenshots! Do you want to skip the post? (y/n) "
        )

        if resp.casefold().startswith("y"):
            save_data("", "", "skipped", reddit_id, "")
            print_substep(
                "The post is successfully skipped! You can now restart the program and this post will skipped.",
                "green",
            )

        resp = input("Do you want the error traceback for debugging purposes? (y/n)")
        if not resp.casefold().startswith("y"):
            exit()

        raise e

    if storymode:
        page.locator('[data-click-id="text"]').first.screenshot(
            path=f"assets/temp/{reddit_id}/png/story_content.png"
        )
    else:
        for idx, comment in enumerate(
            track(
                reddit_object["comments"][:screenshot_num],
                "Downloading screenshots...",
            )
        ):
            if idx >= screenshot_num:
                break

            if page.locator('[data-testid="content-gate"]').is_visible():
                page.locator('[data-testid="content-gate"] button').click()

            page.goto(f"{COMMENT_BASE_URL}{comment['comment_url']}")

            if settings.config["reddit"]["thread"]["post_lang"]:
                import translators
                comment_tl = translators.translate_text(
                    comment["comment_body"],
                    translator="google",
                    to_language=settings.config["reddit"]["thread"]["post_lang"],
                )
                page.evaluate(
                    '([tl_content, tl_id]) => document.querySelector(`shreddit-comment[thingid="t1_${tl_id}"] > div:nth-child(2) > div > div[data-testid="comment"] > div`).textContent = tl_content',
                    [comment_tl, comment["comment_id"]],
                )
            try:
                target = f'shreddit-comment[thingid="t1_{comment["comment_id"]}"] div#t1_{comment["comment_id"]}-comment-rtjson-content'
                visible = page.locator(target).is_visible()

                if not visible:
                    class ElementVisible(Exception):
                        pass

                    try:
                        for _ in range(30):
                            page.evaluate(
                                """
                                    (target) => {
                                        const element = document.querySelector(target);
                                        if (element) {
                                            element.style.display = 'block';
                                            element.style.visibility = 'visible';
                                        }
                                    }
                                """,
                                target,
                            )
                            page.wait_for_timeout(1000)
                            visible = page.locator(target).is_visible()
                            if visible:
                                raise ElementVisible
                        target = f'shreddit-comment[thingid="t1_{comment["comment_id"]}"] div#t1_{comment["comment_id"]}-comment-rtjson-content div#-post-rtjson-content'
                        visible = page.locator(target).is_visible()
                        if not visible:
                            for _ in range(30):
                                page.evaluate(
                                    """
                                        (target) => {
                                            const element = document.querySelector(target);
                                            if (element) {
                                                element.style.display = 'block';
                                                element.style.visibility = 'visible';
                                            }
                                        }
                                    """,
                                    target,
                                )
                                page.wait_for_timeout(1000)
                                visible = page.locator(target).is_visible()
                                if visible:
                                    raise ElementVisible
                                target = f'shreddit-comment[thingid="t1_{comment["comment_id"]}"]'
                    except ElementVisible:
                        pass

                if settings.config["settings"]["zoom"] != 1:
                    zoom = settings.config["settings"]["zoom"]
                    page.evaluate("document.body.style.zoom=" + str(zoom))
                    page.locator(target).scroll_into_view_if_needed()
                    location = page.locator(target).bounding_box()
                    for key in location:
                        location[key] = float("{:.2f}".format(location[key] * zoom))

                    page.screenshot(
                        clip=location,
                        path=f"assets/temp/{reddit_id}/png/comment_{idx}.png",
                    )
                else:
                    page.locator(target).screenshot(
                        path=f"assets/temp/{reddit_id}/png/comment_{idx}.png"
                    )
            except TimeoutError:
                del reddit_object["comments"]
                screenshot_num += 1
                print("TimeoutError: Skipping screenshot...")
                continue

    return screenshot_num


def _attempt_reuse_session(
    reddit_object: dict,
    screenshot_num: int,
    reddit_id: str,
    cookies: list,
    width: int,
    height: int,
    device_scale_factor: float,
    locale: str,
    lang: str,
    storymode: bool,
    bgcolor: Tuple[int, int, int, int],
    txtcolor: Tuple[int, int, int],
    transparent: bool,
) -> Optional[int]:
    manager = get_session_manager()

    for attempt in range(2):
        try:
            page = manager.get_page(
                width=width,
                height=height,
                device_scale_factor=device_scale_factor,
                cookies=cookies,
                lang=locale,
            )
            if page is None:
                return None

            context = manager.get_context()
            if context is None:
                print_substep("Persistent Playwright session has no active context. Falling back to cold start.", style="yellow")
                return None

            return _capture_post_content(
                page,
                context,
                reddit_object,
                screenshot_num,
                reddit_id,
                width,
                height,
                lang,
                storymode,
                bgcolor,
                txtcolor,
                transparent,
            )
        except RuntimeError:
            raise
        except (Error, TimeoutError) as exc:
            print_substep(
                f"Persistent Playwright session encountered an error ({exc}). Resetting...",
                style="yellow",
            )
            manager.reset()
            if attempt == 0:
                print_substep("Retrying persistent session once more...", style="yellow")
                continue
            print_substep("Falling back to cold browser launch.", style="yellow")
            return None

    return None


def _capture_with_cold_start(
    reddit_object: dict,
    screenshot_num: int,
    reddit_id: str,
    cookies: list,
    width: int,
    height: int,
    device_scale_factor: float,
    locale: str,
    launch_timeout: int,
    lang: str,
    storymode: bool,
    bgcolor: Tuple[int, int, int, int],
    txtcolor: Tuple[int, int, int],
    transparent: bool,
) -> int:
    with sync_playwright() as playwright:
        print_substep("Launching Headless Browser...")
        launch_options = {"headless": True}
        if launch_timeout > 0:
            launch_options["timeout"] = launch_timeout
        browser = launch_compatible_chromium(playwright.chromium, **launch_options)
        context = browser.new_context(
            locale=locale,
            color_scheme="dark",
            viewport=ViewportSize(width=width, height=height),
            device_scale_factor=device_scale_factor,
            user_agent=USER_AGENT,
        )
        if cookies:
            context.add_cookies(cookies)

        page = context.new_page()
        _perform_login(page)

        try:
            return _capture_post_content(
                page,
                context,
                reddit_object,
                screenshot_num,
                reddit_id,
                width,
                height,
                lang,
                storymode,
                bgcolor,
                txtcolor,
                transparent,
            )
        finally:
            browser.close()


def get_screenshots_of_reddit_posts(reddit_object: dict, screenshot_num: int):
    """Downloads screenshots of reddit posts as seen on the web. Downloads to assets/temp/png"""
    W: Final[int] = int(settings.config["settings"]["resolution_w"])
    H: Final[int] = int(settings.config["settings"]["resolution_h"])
    lang: Final[str] = settings.config["reddit"]["thread"]["post_lang"]
    storymode: Final[bool] = settings.config["settings"]["storymode"]

    print_step("Downloading screenshots of reddit posts...")
    reddit_id = re.sub(r"[^\w\s-]", "", reddit_object["thread_id"])
    Path(f"assets/temp/{reddit_id}/png").mkdir(parents=True, exist_ok=True)

    cookie_path, bgcolor, txtcolor, transparent = _resolve_theme(storymode)

    if storymode and settings.config["settings"]["storymodemethod"] == 1:
        print_substep("Generating images...")
        image_count = imagemaker(
            theme=bgcolor,
            reddit_obj=reddit_object,
            txtclr=txtcolor,
            transparent=transparent,
        )
        print_substep(f"Imagemaker returned: {image_count}")
        if image_count is None:
            print_substep("ERROR: imagemaker returned None! Falling back to thread_post length + 1", style="red")
            image_count = len(reddit_object.get("thread_post", [])) + 1
        return image_count

    cookies = _load_cookies(cookie_path)

    reuse_browser, launch_timeout = _get_playwright_settings()
    device_scale_factor = (W // 600) + 1
    locale = lang or "en-us"

    result: Optional[int] = None
    if reuse_browser:
        print_substep("Playwright browser reuse enabled. Attempting to reuse persistent session...")
        result = _attempt_reuse_session(
            reddit_object,
            screenshot_num,
            reddit_id,
            cookies,
            W,
            H,
            device_scale_factor,
            locale,
            lang,
            storymode,
            bgcolor,
            txtcolor,
            transparent,
        )

    if result is None:
        result = _capture_with_cold_start(
            reddit_object,
            screenshot_num,
            reddit_id,
            cookies,
            W,
            H,
            device_scale_factor,
            locale,
            launch_timeout,
            lang,
            storymode,
            bgcolor,
            txtcolor,
            transparent,
        )

    print_substep("Screenshots downloaded Successfully.", style="bold green")
    return result
