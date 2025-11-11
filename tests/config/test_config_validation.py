"""
Tests for configuration validation utilities.

Tests cover:
- Validation rule structure
- Default values presence
- Required fields
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config.validation import app_checks, background_checks, tts_checks, video_generator_checks, reddit_checks, upload_checks, module_checks_map


class TestValidationRules:
    """Tests for validation rule integrity."""
    
    def test_app_checks_have_required_fields(self):
        """Test that app checks contain necessary metadata."""
        required_keys = {"optional", "default"}
        for field, rules in app_checks.items():
            assert required_keys.issubset(rules.keys()), f"Field {field} missing required metadata"
    
    def test_background_checks_default_types(self):
        """Test background checks have valid default types."""
        for field, rules in background_checks.items():
            if "default" in rules:
                default = rules["default"]
                if "type" in rules:
                    expected_type = rules["type"]
                    if expected_type == "bool":
                        assert isinstance(default, bool)
                    elif expected_type == "int":
                        assert isinstance(default, int)
                    elif expected_type == "float":
                        assert isinstance(default, float)
                    elif expected_type == "str":
                        assert isinstance(default, str)
    
    def test_tts_checks_numeric_ranges(self):
        """Test numeric validation ranges in TTS checks."""
        for field, rules in tts_checks.items():
            if rules.get("type") == "int":
                assert "nmin" in rules or "nmax" in rules
            elif rules.get("type") == "float":
                assert "nmin" in rules or "nmax" in rules
    
    def test_video_generator_options(self):
        """Test video generator checks specify valid options."""
        for field, rules in video_generator_checks.items():
            if rules.get("type") == "bool":
                assert rules.get("options") == [True, False]
    
    def test_reddit_checks_required_fields(self):
        """Test that required Reddit fields are marked optional=False."""
        required_fields = [
            "reddit.creds.client_id",
            "reddit.creds.client_secret",
            "reddit.creds.username",
            "reddit.creds.password",
            "reddit.thread.subreddit",
            "reddit.thread.max_comment_length",
            "reddit.thread.min_comments",
        ]
        for field in required_fields:
            assert field in reddit_checks
            assert reddit_checks[field]["optional"] is False
    
    def test_module_checks_map_coverage(self):
        """Test that module checks map covers expected modules."""
        expected_modules = {
            "app",
            "background",
            "tts",
            "video_generator",
            "reddit",
            "compilations",
            "upload",
        }
        assert expected_modules.issubset(set(module_checks_map.keys()))
