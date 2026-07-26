"""Windows-safe console text regression tests."""

# Production initializes settings before importing console; preserve that order
# to avoid the legacy modules' circular import during isolated unit collection.
from utils import settings as _settings  # noqa: F401
from utils.console import _clean_text


def test_clean_text_removes_emoji_variation_selectors() -> None:
    """A removed emoji must not leave an unencodable variation selector."""
    cleaned = _clean_text("Preparing background \u2702\ufe0f and video \U0001f3a5")

    assert "\ufe0f" not in cleaned
    assert "\u2702" not in cleaned
    assert "\U0001f3a5" not in cleaned
