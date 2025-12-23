# YouTube OAuth Automation Implementation

## Overview

This document describes the implementation of automated YouTube OAuth credential retrieval using the Playwright-driven credential automation framework. The implementation allows users to complete the YouTube OAuth flow without manual copy-paste of authorization codes.

## Implementation Details

### 1. Enhanced YouTubeOAuthFlow Class

**Location**: `uploads/credential_flows.py`

The `YouTubeOAuthFlow` class now includes:

#### Key Components:

- **YouTubeCallbackHandler**: HTTP request handler that captures OAuth callbacks
  - Listens for GET requests to `/oauth/youtube`
  - Extracts authorization codes from URL parameters
  - Returns HTML responses to user's browser
  - Handles both successful authorization and error cases

- **OAuth Callback Server**: Local HTTP server on port 8080
  - Started in a daemon thread
  - Automatically shut down after flow completion
  - Handles callback reception without manual intervention

- **Token Exchange**: Automated code-to-token exchange
  - Calls `https://oauth2.googleapis.com/token` endpoint
  - Validates response includes `youtube.upload` scope
  - Returns access token, refresh token, and expiration

- **Channel Metadata Validation**: Confirms token works
  - Calls YouTube Data API v3 channels endpoint
  - Validates user's channel access
  - Retrieves channel ID and title for storage

#### Methods:

- `prepare()`: Validates configuration and checks port availability
  - Checks for required `client_id` and `client_secret`
  - Creates `secrets/` directory if needed
  - Verifies port 8080 is available

- `run(page, context)`: Executes the OAuth flow
  - Starts local callback server
  - Builds OAuth URL with proper encoding
  - Navigates browser to Google OAuth endpoint
  - Waits for user authorization (5-minute timeout)
  - Exchanges authorization code for tokens
  - Fetches channel metadata
  - Returns complete credentials

- `persist(credentials)`: Persists credentials atomically
  - Writes refresh token to `secrets/youtube_refresh_token.txt`
  - Stores client_id, client_secret, channel_id, channel_title in config
  - Enables YouTube upload functionality
  - Returns config updates for ConfigManager

#### Helper Methods:

- `_is_port_available(port)`: Check if a port can be used
- `_start_callback_server()`: Start HTTP server for callbacks
- `_wait_for_callback(timeout)`: Wait for OAuth redirect
- `_exchange_code_for_tokens(auth_code)`: Exchange code for tokens
- `_fetch_channel_info(access_token)`: Get channel metadata

### 2. Configuration Updates

#### Template: `config/templates/UploadConfig.toml`

Added new fields in the `[youtube]` section:

```toml
[youtube]
# ... existing fields ...

# Channel metadata (populated by credential automation)
channel_id = ""
channel_title = ""

# ... existing fields ...
```

#### Validation: `config/validation.py`

Added validation rules for new fields:

```python
"youtube.channel_id": {
    "optional": True,
    "default": "",
    "example": "UCxxxxxxxxxxxxxxxxxx",
    "explanation": "YouTube channel ID (populated by credential automation)",
},
"youtube.channel_title": {
    "optional": True,
    "default": "",
    "example": "My YouTube Channel",
    "explanation": "YouTube channel title (populated by credential automation)",
},
```

#### Defaults: `utils/settings.py`

Updated `get_upload_settings()` to include channel metadata defaults:

```python
"youtube": {
    # ... existing fields ...
    "channel_id": "",
    "channel_title": "",
    "schedule_datetime": "",
    # ... existing fields ...
}
```

### 3. Error Handling

The implementation provides granular error handling:

- **Validation Errors**: Missing client_id/secret, unavailable port
- **Network Errors**: Token exchange failures, API errors
- **Authorization Errors**: User denies consent, invalid code
- **File System Errors**: Cannot create secrets directory
- **Timeout Errors**: User doesn't complete OAuth within 5 minutes

Each error is categorized and surfaced back to the automation manager for GUI display.

### 4. Security Considerations

- **Refresh Token Storage**: Atomic writes to `secrets/youtube_refresh_token.txt`
  - File uses temp file + atomic rename pattern
  - Parent directories created as needed
  - Credentials never logged or printed

- **Scopes Validation**: Ensures `youtube.upload` scope is included in token response

- **Channel Validation**: Confirms token actually works by fetching channel info

- **Local Callback Server**: Eliminates need for manual code copy-paste
  - Only listens on localhost
  - Automatically shuts down after use
  - Handles errors gracefully

### 5. Integration with Upload Manager

The YouTubeAdapter can now use credentials persisted by YouTubeOAuthFlow:

1. OAuth flow saves refresh token to `secrets/youtube_refresh_token.txt`
2. Config updated with `client_id`, `client_secret`, `channel_id`, `channel_title`
3. YouTubeAdapter reads refresh token from configured path
4. Credentials used for video uploads

Example flow:
```python
# 1. User runs credential automation
flow = YouTubeOAuthFlow(youtube_config)
manager.run_flow(flow)

# 2. Later, adapter uses persisted credentials
adapter = YouTubeAdapter(upload_config)
adapter.authenticate()  # Reads refresh token
adapter.upload(job)
```

## Testing

### Test Coverage

The implementation includes comprehensive tests in `tests/uploads/test_credential_flows.py`:

- **Initialization Tests**: Verify OAuth URLs, scopes, port configuration
- **Preparation Tests**: Config validation, directory creation, port availability
- **Execution Tests**: Channel info fetch, token exchange, error handling
- **Persistence Tests**: Token storage, config updates, atomic writes
- **Error Tests**: Missing credentials, token exchange failures

### Running Tests

```bash
# Run all YouTube credential flow tests
pytest tests/uploads/test_credential_flows.py::TestYouTubeOAuthFlow -xvs

# Run specific test
pytest tests/uploads/test_credential_flows.py::TestYouTubeOAuthFlow::test_run_success_with_channel_info -xvs

# Run with coverage
pytest tests/uploads/test_credential_flows.py::TestYouTubeOAuthFlow --cov=uploads.credential_flows
```

### Test Results

All tests pass with mocked Google endpoints:
- Authorization code exchange ✓
- Refresh token persistence ✓
- Config updates ✓
- Channel metadata retrieval ✓
- Error handling ✓

## Usage from GUI

The credential automation can be triggered from the GUI (when implemented):

1. User clicks "Authenticate YouTube" button in Uploads tab
2. GUI instantiates `YouTubeOAuthFlow` with client_id/secret from config
3. `CredentialAutomationManager` runs flow in background thread
4. Browser opens with Google OAuth consent screen
5. User logs in and grants permissions
6. Callback captured automatically (no copy-paste needed)
7. GUI shows success message with channel info
8. Config automatically updated with credentials

## Example Configuration

After successful authentication, the config will contain:

```toml
[youtube]
enabled = true
client_id = "YOUR_CLIENT_ID"
client_secret = "YOUR_CLIENT_SECRET"
refresh_token_path = "secrets/youtube_refresh_token.txt"
channel_id = "UCxxxxxxxxxxxxxxxxxx"
channel_title = "My YouTube Channel"
```

## Backward Compatibility

The implementation is fully backward compatible:

- Existing refresh tokens continue to work
- Client credentials can still be entered manually
- Channel metadata is optional
- All validation checks are optional
- Existing upload flows unaffected

## Future Enhancements

Potential improvements:

1. **Custom Callback Port**: Allow configurable port for callback server
2. **Timeout Configuration**: User-configurable wait timeout
3. **2FA Support**: Better handling of two-factor authentication delays
4. **Token Refresh**: Automatic refresh token validation before upload
5. **Credential Rotation**: Support for updating existing credentials
6. **Multi-Channel**: Support for multiple YouTube channels

## Related Documentation

- `UPLOAD_WORKFLOW_INTEGRATION.md` - Upload workflow documentation
- `uploads/README.md` - Upload system overview
- `config/README.md` - Configuration management
