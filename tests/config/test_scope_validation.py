"""
Test scope validation in YouTube OAuth flow.

This test validates that the scope validation logic correctly
handles different token response formats from Google.
"""

import json
from unittest.mock import Mock, patch

from uploads.credential_flows import YouTubeOAuthFlow


def test_scope_validation_success():
    """Test that scope validation passes with correct scopes."""
    config = {
        "client_id": "test_client_id",
        "client_secret": "test_client_secret"
    }
    flow = YouTubeOAuthFlow(config)
    flow.prepare()
    
    # Mock token response with correct scopes
    mock_response = Mock()
    mock_response.json.return_value = {
        "refresh_token": "test_refresh_token",
        "access_token": "test_access_token",
        "expires_in": 3600,
        "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
    }
    mock_response.raise_for_status = Mock()
    mock_response.status_code = 200
    
    with patch('requests.post', return_value=mock_response):
        result = flow._exchange_code_for_tokens("test_auth_code")
        
        assert result["refresh_token"] == "test_refresh_token"
        assert result["access_token"] == "test_access_token"
        print("✓ Scope validation PASSED with both scopes present")


def test_scope_validation_missing_upload():
    """Test that scope validation fails when upload scope is missing."""
    config = {
        "client_id": "test_client_id",
        "client_secret": "test_client_secret"
    }
    flow = YouTubeOAuthFlow(config)
    flow.prepare()
    
    # Mock token response with only readonly scope
    mock_response = Mock()
    mock_response.json.return_value = {
        "refresh_token": "test_refresh_token",
        "access_token": "test_access_token",
        "expires_in": 3600,
        "scope": "https://www.googleapis.com/auth/youtube.readonly"
    }
    mock_response.raise_for_status = Mock()
    mock_response.status_code = 200
    
    with patch('requests.post', return_value=mock_response):
        try:
            flow._exchange_code_for_tokens("test_auth_code")
            assert False, "Expected RuntimeError to be raised"
        except RuntimeError as e:
            assert "Missing required scope" in str(e)
            assert "youtube.upload" in str(e)
            print(f"✓ Scope validation FAILED as expected: {e}")


def test_scope_validation_missing_readonly():
    """Test that scope validation fails when readonly scope is missing."""
    config = {
        "client_id": "test_client_id",
        "client_secret": "test_client_secret"
    }
    flow = YouTubeOAuthFlow(config)
    flow.prepare()
    
    # Mock token response with only upload scope
    mock_response = Mock()
    mock_response.json.return_value = {
        "refresh_token": "test_refresh_token",
        "access_token": "test_access_token",
        "expires_in": 3600,
        "scope": "https://www.googleapis.com/auth/youtube.upload"
    }
    mock_response.raise_for_status = Mock()
    mock_response.status_code = 200
    
    with patch('requests.post', return_value=mock_response):
        try:
            flow._exchange_code_for_tokens("test_auth_code")
            assert False, "Expected RuntimeError to be raised"
        except RuntimeError as e:
            assert "Missing required scope" in str(e)
            assert "youtube.readonly" in str(e)
            print(f"✓ Scope validation FAILED as expected: {e}")


def test_scope_validation_no_scopes():
    """Test that scope validation handles missing scope field."""
    config = {
        "client_id": "test_client_id",
        "client_secret": "test_client_secret"
    }
    flow = YouTubeOAuthFlow(config)
    flow.prepare()
    
    # Mock token response without scope field
    mock_response = Mock()
    mock_response.json.return_value = {
        "refresh_token": "test_refresh_token",
        "access_token": "test_access_token",
        "expires_in": 3600
    }
    mock_response.raise_for_status = Mock()
    mock_response.status_code = 200
    
    with patch('requests.post', return_value=mock_response):
        # Should succeed but log a warning
        result = flow._exchange_code_for_tokens("test_auth_code")
        assert result["access_token"] == "test_access_token"
        print("✓ Scope validation skipped when 'scope' field not present (with warning)")


def test_scope_validation_different_order():
    """Test that scope validation works regardless of scope order."""
    config = {
        "client_id": "test_client_id",
        "client_secret": "test_client_secret"
    }
    flow = YouTubeOAuthFlow(config)
    flow.prepare()
    
    # Mock token response with scopes in different order
    mock_response = Mock()
    mock_response.json.return_value = {
        "refresh_token": "test_refresh_token",
        "access_token": "test_access_token",
        "expires_in": 3600,
        "scope": "https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/youtube.upload"
    }
    mock_response.raise_for_status = Mock()
    mock_response.status_code = 200
    
    with patch('requests.post', return_value=mock_response):
        result = flow._exchange_code_for_tokens("test_auth_code")
        assert result["access_token"] == "test_access_token"
        print("✓ Scope validation PASSED with scopes in different order")


if __name__ == "__main__":
    import logging
    # Enable logging to see the detailed validation logs
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("\n=== Testing YouTube OAuth Scope Validation ===\n")
    
    test_scope_validation_success()
    print()
    
    test_scope_validation_missing_upload()
    print()
    
    test_scope_validation_missing_readonly()
    print()
    
    test_scope_validation_no_scopes()
    print()
    
    test_scope_validation_different_order()
    print()
    
    print("\n=== All Scope Validation Tests Passed ===\n")
