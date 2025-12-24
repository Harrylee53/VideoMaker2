"""Regression tests for Playwright reuse with heavy mocking."""
import importlib.util
import os
import sys
import types
from pathlib import Path
from shutil import rmtree
from unittest import TestCase, mock

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

# Stub toml for settings module if missing
if "toml" not in sys.modules:
    fake_toml = types.ModuleType("toml")

    class _DummyTomlError(Exception):
        pass

    def _dummy_load(_):
        return {}

    def _dummy_dump(_data, _file):
        return None

    fake_toml.load = _dummy_load
    fake_toml.dump = _dummy_dump
    fake_toml.TomlDecodeError = _DummyTomlError
    sys.modules["toml"] = fake_toml

# Stub utils.console to avoid rich dependency
if "utils.console" not in sys.modules:
    fake_console = types.ModuleType("utils.console")

    def _noop(*_args, **_kwargs):
        return None

    def _handle_input(*_args, default="", **_kwargs):
        if default is not None and default != NotImplemented:
            return default
        return ""

    fake_console.print_step = _noop
    fake_console.print_substep = _noop
    fake_console.print_markdown = _noop
    fake_console.handle_input = _handle_input
    sys.modules["utils.console"] = fake_console

# Stub rich modules if missing
if "rich" not in sys.modules:
    fake_rich = types.ModuleType("rich")
    fake_rich.__path__ = []
    sys.modules["rich"] = fake_rich
else:
    fake_rich = sys.modules["rich"]

if "rich.console" not in sys.modules:
    fake_rich_console = types.ModuleType("rich.console")

    class Console:
        def print(self, *_args, **_kwargs):
            return None

    fake_rich_console.Console = Console
    sys.modules["rich.console"] = fake_rich_console
    setattr(fake_rich, "console", fake_rich_console)

if "rich.markdown" not in sys.modules:
    fake_rich_markdown = types.ModuleType("rich.markdown")

    class Markdown:
        def __init__(self, *_args, **_kwargs):
            pass

    fake_rich_markdown.Markdown = Markdown
    sys.modules["rich.markdown"] = fake_rich_markdown
    setattr(fake_rich, "markdown", fake_rich_markdown)

if "rich.padding" not in sys.modules:
    fake_rich_padding = types.ModuleType("rich.padding")

    class Padding:
        def __init__(self, obj, *_args, **_kwargs):
            self.obj = obj

    fake_rich_padding.Padding = Padding
    sys.modules["rich.padding"] = fake_rich_padding
    setattr(fake_rich, "padding", fake_rich_padding)

if "rich.panel" not in sys.modules:
    fake_rich_panel = types.ModuleType("rich.panel")

    class Panel:
        def __init__(self, obj, *_args, **_kwargs):
            self.obj = obj

    fake_rich_panel.Panel = Panel
    sys.modules["rich.panel"] = fake_rich_panel
    setattr(fake_rich, "panel", fake_rich_panel)

if "rich.columns" not in sys.modules:
    fake_rich_columns = types.ModuleType("rich.columns")

    class Columns:
        def __init__(self, *_args, **_kwargs):
            pass

    fake_rich_columns.Columns = Columns
    sys.modules["rich.columns"] = fake_rich_columns
    setattr(fake_rich, "columns", fake_rich_columns)

if "rich.text" not in sys.modules:
    fake_rich_text = types.ModuleType("rich.text")

    class Text:
        def __init__(self, *_args, **_kwargs):
            pass

    fake_rich_text.Text = Text
    sys.modules["rich.text"] = fake_rich_text
    setattr(fake_rich, "text", fake_rich_text)

if "rich.progress" not in sys.modules:
    fake_rich_progress = types.ModuleType("rich.progress")

    def track(iterable, *_args, **_kwargs):
        return iterable

    fake_rich_progress.track = track
    sys.modules["rich.progress"] = fake_rich_progress
    setattr(fake_rich, "progress", fake_rich_progress)

# Stub translators module if missing
if "translators" not in sys.modules:
    fake_translators = types.ModuleType("translators")

    def _translate(text, **_kwargs):
        return text

    fake_translators.translate_text = _translate
    sys.modules["translators"] = fake_translators

# Stub utils.videos if missing
if "utils.videos" not in sys.modules:
    fake_videos = types.ModuleType("utils.videos")

    def save_data(*_args, **_kwargs):
        return None

    fake_videos.save_data = save_data
    sys.modules["utils.videos"] = fake_videos

# Stub utils.imagenarator to avoid Pillow dependency
if "utils.imagenarator" not in sys.modules:
    fake_imagenarator = types.ModuleType("utils.imagenarator")

    def imagemaker(*_args, **_kwargs):
        return 0

    fake_imagenarator.imagemaker = imagemaker
    sys.modules["utils.imagenarator"] = fake_imagenarator

# Stub playwright module if missing
if "playwright" not in sys.modules:
    fake_playwright = types.ModuleType("playwright")
    fake_playwright.__path__ = []
    fake_sync_api = types.ModuleType("playwright.sync_api")

    class _DummyError(Exception):
        pass

    class _DummyTimeoutError(Exception):
        pass

    class _DummyPage:
        pass

    class _DummyBrowser:
        pass

    class _DummyBrowserContext:
        pass

    class _DummyViewportSize:
        def __init__(self, width: int, height: int):
            self.width = width
            self.height = height

    def _sync_playwright():
        raise AssertionError("sync_playwright should be patched in tests")

    fake_sync_api.Error = _DummyError
    fake_sync_api.TimeoutError = _DummyTimeoutError
    fake_sync_api.Page = _DummyPage
    fake_sync_api.Browser = _DummyBrowser
    fake_sync_api.BrowserContext = _DummyBrowserContext
    fake_sync_api.ViewportSize = _DummyViewportSize
    fake_sync_api.sync_playwright = _sync_playwright

    sys.modules["playwright"] = fake_playwright
    sys.modules["playwright.sync_api"] = fake_sync_api


def _load_screenshot_downloader():
    module_path = Path(PROJECT_ROOT) / "video_creation" / "screenshot_downloader.py"
    spec = importlib.util.spec_from_file_location("video_creation.screenshot_downloader", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.modules.setdefault("video_creation.screenshot_downloader", module)
    return module


sd = _load_screenshot_downloader()
from utils import settings  # noqa: E402


class PlaywrightReuseTests(TestCase):
    def setUp(self):
        self.reddit_object = {
            "thread_id": "abc123",
            "thread_url": "https://www.reddit.com/r/test/comments/abc123/test_post/",
            "thread_title": "Test Post",
            "comments": [
                {
                    "comment_id": "c1",
                    "comment_url": "comments/abc123/comment/c1",
                    "comment_body": "Comment body",
                }
            ],
            "thread_post": [],
        }

        self.base_config = {
            "settings": {
                "resolution_w": 1080,
                "resolution_h": 1920,
                "storymode": False,
                "storymodemethod": 0,
                "theme": "dark",
                "zoom": 1,
                "playwright": {
                    "reuse_browser": True,
                    "launch_timeout": 30000,
                },
                "tts": {},
            },
            "reddit": {
                "thread": {
                    "post_lang": "",
                    "subreddit": "test",
                },
                "creds": {
                    "username": "user",
                    "password": "pass",
                },
            },
        }

        self.addCleanup(self._cleanup_temp_dirs)

    def _cleanup_temp_dirs(self):
        temp_dir = Path("assets/temp/abc123")
        if temp_dir.exists():
            rmtree(temp_dir, ignore_errors=True)

    def test_reuse_path_skips_cold_start(self):
        fake_page = mock.MagicMock()
        fake_context = mock.MagicMock()
        fake_manager = mock.MagicMock()
        fake_manager.get_page.return_value = fake_page
        fake_manager.get_context.return_value = fake_context

        with mock.patch.object(settings, "config", self.base_config), \
            mock.patch.object(sd, "_load_cookies", return_value=[]), \
            mock.patch.object(sd, "get_session_manager", return_value=fake_manager), \
            mock.patch.object(sd, "_capture_post_content", side_effect=lambda *args, **kwargs: args[3]), \
            mock.patch.object(sd, "sync_playwright") as sync_mock:

            first = sd.get_screenshots_of_reddit_posts(self.reddit_object, 2)
            second = sd.get_screenshots_of_reddit_posts(self.reddit_object, 2)

        self.assertEqual(first, 2)
        self.assertEqual(second, 2)
        self.assertEqual(fake_manager.get_page.call_count, 2)
        self.assertEqual(fake_manager.get_context.call_count, 2)
        sync_mock.assert_not_called()

    def test_fallback_invokes_cold_start(self):
        failing_manager = mock.MagicMock()
        failing_manager.get_page.return_value = mock.MagicMock()
        failing_manager.get_context.return_value = mock.MagicMock()

        failure = sd.TimeoutError("crash")

        with mock.patch.object(settings, "config", self.base_config), \
            mock.patch.object(sd, "_load_cookies", return_value=[]), \
            mock.patch.object(sd, "get_session_manager", return_value=failing_manager), \
            mock.patch.object(sd, "_capture_post_content", side_effect=[failure, failure]), \
            mock.patch.object(sd, "_capture_with_cold_start", return_value=5) as cold_start_mock:

            result = sd.get_screenshots_of_reddit_posts(self.reddit_object, 2)

        self.assertEqual(result, 5)
        self.assertEqual(failing_manager.reset.call_count, 2)
        cold_start_mock.assert_called_once()


if __name__ == "__main__":
    import unittest

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(PlaywrightReuseTests)
    runner = unittest.TextTestRunner()
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
