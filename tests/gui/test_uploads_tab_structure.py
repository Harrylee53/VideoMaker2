"""Unit tests for uploads tab structure without requiring display."""

import pytest
from unittest.mock import MagicMock, patch
from GUInew_optimized import (
    UPLOAD_PLATFORM_ORDER,
    UPLOAD_PLATFORM_DISPLAY,
)


def test_upload_platform_order_completeness():
    """Verify all platforms are defined in UPLOAD_PLATFORM_ORDER and UPLOAD_PLATFORM_DISPLAY."""
    assert len(UPLOAD_PLATFORM_ORDER) == 4
    assert set(UPLOAD_PLATFORM_ORDER) == {"youtube", "tiktok", "instagram", "facebook"}
    
    # Verify all platforms have display names
    for platform in UPLOAD_PLATFORM_ORDER:
        assert platform in UPLOAD_PLATFORM_DISPLAY
        assert len(UPLOAD_PLATFORM_DISPLAY[platform]) > 0


def test_upload_platform_display_mapping():
    """Verify platform display names are correct."""
    expected_mapping = {
        "youtube": "YouTube",
        "tiktok": "TikTok",
        "instagram": "Instagram",
        "facebook": "Facebook",
    }
    assert UPLOAD_PLATFORM_DISPLAY == expected_mapping
