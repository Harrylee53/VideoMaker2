# TikTok Credential Flow Implementation

## Overview

The TikTok Credential Flow provides automated browser-based login to TikTok with session cookie capture. This eliminates the need for manual cookie export and enables seamless TikTok upload automation.

## Features

- **Automated Login**: Opens TikTok login page in a visible browser
- **MFA Support**: Pauses for user to complete SMS/email verification
- **Cookie Capture**: Extracts sessionid, tt_chain_token, and all cookies
- **Session Persistence**: Saves browser storage state for reuse
- **Username Extraction**: Automatically detects logged-in username
- **Cookie Validation**: Tests cookies against TikTok API
- **Atomic Writes**: All secrets saved with atomic file operations
- **Config Updates**: Automatically updates UploadConfig after login
- **Password Cleanup**: Clears plaintext password from config after successful login

## Usage

### Prerequisites

1. Playwright must be installed:
   ```bash
   pip install playwright
   playwright install chromium
   ```

2. TikTok account credentials (username/password or phone/email)

### Basic Usage

```python
from uploads import TikTokCredentialFlow, get_automation_manager

# Configure the flow
config = {
    "username": "",  # Optional - will be extracted from login
    "session_id_path": "secrets/tiktok_session.txt",
    "profile_dir": "profiles/tiktok"
}

# Create and run the flow
flow = TikTokCredentialFlow(config)
manager = get_automation_manager()

flow_id = manager.run_flow(
    flow,
    headless=False,  # Must be visible for user interaction
    reuse_browser=False,
    timeout=300000  # 5 minutes for login + MFA
)

# Monitor progress
while True:
    result = manager.get_flow_result(flow_id)
    if result and result.status.value in ["completed", "failed", "cancelled"]:
        break
    
    # Check events
    for event in manager.get_events():
        print(f"{event.event_type}: {event.data}")
    
    time.sleep(0.5)

# Check results
if result.success:
    print(f"✅ Login successful!")
    print(f"Username: {result.credentials['username']}")
    print(f"Session ID saved to: {result.credentials['sessionid']}")
else:
    print(f"❌ Login failed: {result.error_message}")
```

### Configuration Options

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `username` | string | "" | TikTok username (optional, auto-detected) |
| `password` | string | "" | TikTok password (optional, for automation) |
| `session_id_path` | string | "secrets/tiktok_session.txt" | Path to save sessionid cookie |
| `profile_dir` | string | "profiles/tiktok" | Directory for browser storage state |

## Flow Execution Steps

### 1. Preparation Phase

The flow validates configuration and creates necessary directories:

```python
def prepare(self) -> bool:
    # Validate config
    # Create secrets/ directory
    # Create profiles/ directory
    # Set up session file path
    # Set up profile directory path
```

**Events Emitted:**
- `flow_prepare` (step: "validating_config")
- `flow_prepare` (step: "config_validated")

### 2. Login Phase

The flow opens TikTok login page and waits for user interaction:

```python
def run(self, page, context) -> dict:
    # Navigate to https://www.tiktok.com/login
    # Wait for user to:
    #   - Enter credentials
    #   - Complete SMS/email verification (if required)
    #   - Complete CAPTCHA (if required)
    # Detect successful login via DOM elements
    # Extract cookies from browser context
    # Extract username from profile link
    # Capture storage state
```

**Login Detection Selectors:**
- `[data-e2e="profile-icon"]` - Profile icon in header
- `[data-e2e="user-avatar"]` - User avatar
- `div[data-e2e="browse-user-avatar"]` - Avatar on browse page
- `div[class*="avatar"]` - Generic avatar class

**Fallback:** If no selector matches, checks if URL changed from login page.

**Events Emitted:**
- `flow_run` (step: "navigating_to_login")
- `flow_run` (step: "waiting_for_user_login")
- `flow_run` (step: "login_detected", selector: "...")
- `flow_run` (step: "login_complete")
- `flow_run` (step: "extracting_cookies")
- `flow_run` (step: "cookies_extracted", cookie_count: N)
- `flow_run` (step: "username_extracted", username: "...")

**Timeout:** 5 minutes (300,000 ms) for user to complete login

### 3. Persistence Phase

The flow saves all captured credentials:

```python
def persist(self, credentials) -> dict:
    # Save sessionid to secrets/tiktok_session.txt
    # Save tt_chain_token to secrets/tiktok_tt_chain_token.txt
    # Save all cookies to secrets/tiktok_cookies.json
    # Save storage state to profiles/tiktok/{username}/storage_state.json
    # Validate cookies via test request
    # Update UploadConfig with username and paths
    # Clear password from config
```

**Files Created:**
- `secrets/tiktok_session.txt` - Session ID cookie
- `secrets/tiktok_tt_chain_token.txt` - TikTok chain token (if present)
- `secrets/tiktok_cookies.json` - Full cookie dictionary (JSON)
- `profiles/tiktok/{username}/storage_state.json` - Browser storage state

**Events Emitted:**
- `flow_persist` (step: "saving_credentials")
- `flow_persist` (step: "sessionid_saved", path: "...")
- `flow_persist` (step: "tt_chain_token_saved", path: "...")
- `flow_persist` (step: "cookies_json_saved", path: "...")
- `flow_persist` (step: "storage_state_saved", path: "...")
- `flow_persist` (step: "validating_cookies")
- `flow_persist` (step: "config_prepared")

## Cookie Validation

The flow validates captured cookies by making a test request:

```python
def _validate_cookies(self, session_id, tt_chain_token) -> bool:
    # Make GET request to TikTok user detail API
    # Include sessionid and tt_chain_token cookies
    # Check for 200 or 302 response
    # Returns True if valid, False otherwise
```

**Validation Endpoint:** `https://www.tiktok.com/api/user/detail/`

**Note:** Validation failure does not prevent credential saving. Cookies are saved regardless and a warning is logged.

## Error Handling

### Common Errors

1. **Login Timeout**
   - **Error:** "Login timeout: Could not detect successful login"
   - **Cause:** User did not complete login within 5 minutes
   - **Solution:** Retry flow with more time

2. **Missing sessionid**
   - **Error:** "Failed to extract sessionid cookie"
   - **Cause:** Login appeared successful but sessionid cookie not found
   - **Solution:** Check TikTok login status, try different browser profile

3. **Directory Creation Failed**
   - **Error:** "Failed to create secrets directory"
   - **Cause:** Insufficient file system permissions
   - **Solution:** Check directory permissions, run with proper access

4. **Cookie Persistence Failed**
   - **Error:** "Failed to write sessionid to ..."
   - **Cause:** File system error during atomic write
   - **Solution:** Check disk space and permissions

### Error Categories

All errors include an `error_category` field:
- `validation` - Configuration or input validation failed
- `file_system` - File or directory operation failed
- `network` - Network request failed
- `execution` - Runtime error during flow execution

## Integration with Upload Workflow

After successful credential flow, the TikTok adapter can use the captured cookies:

```python
from uploads import TikTokAdapter

config = {
    "session_id_path": "secrets/tiktok_session.txt",
    "username": "your_username",
    "profile_dir": "profiles/tiktok/your_username"
}

adapter = TikTokAdapter(config)
adapter.authenticate()  # Reads sessionid from file

# Now ready to upload videos
job = UploadJob(
    job_id="test-123",
    platform="tiktok",
    video_path="/path/to/video.mp4",
    title="Test Video",
    description="Test description",
    visibility="public"
)

result = adapter.upload(job)
```

## Testing

Comprehensive test suite covers all scenarios:

```bash
# Run TikTok credential flow tests
pytest tests/uploads/test_credential_flows.py::TestTikTokCredentialFlow -xvs
```

**Test Coverage:**
- Flow initialization
- Preparation with directory creation
- Successful login with cookie extraction
- Login timeout handling
- Missing sessionid cookie
- Successful credential persistence
- Missing sessionid during persistence
- Cookie validation failure recovery
- Profile directory path resolution
- Username extraction and fallbacks

## Security Considerations

### Cookie Storage

1. **Atomic Writes**: All secrets use temp file + rename pattern
2. **Secrets Directory**: Isolated from version control
3. **File Permissions**: Appropriate access controls
4. **Password Cleanup**: Plaintext password removed after login

### Browser Security

1. **Visible Browser**: User can see login process
2. **No Credential Storage**: Flow doesn't store password
3. **Session Isolation**: Each flow gets fresh browser context
4. **Cleanup**: Browser closed after flow completes

### Best Practices

1. Add `secrets/` and `profiles/` to `.gitignore`
2. Rotate session cookies periodically
3. Never commit cookie files to version control
4. Use environment variables for automation
5. Monitor for failed login attempts

## Troubleshooting

### Browser Won't Launch

**Issue:** Playwright fails to launch browser

**Solutions:**
- Install Chromium: `playwright install chromium`
- Check system dependencies: `playwright install-deps`
- Verify headless=False setting

### Login Detection Fails

**Issue:** Flow times out even though user logged in

**Solutions:**
- Check if TikTok changed DOM structure
- Update login detection selectors in code
- Use URL-based detection as fallback

### Cookie Validation Fails

**Issue:** Validation returns False even with valid cookies

**Solutions:**
- Check if TikTok API endpoint changed
- Verify network connectivity
- Cookies may still work for uploads (validation is optional)

### Username Not Extracted

**Issue:** Username defaults to "tiktok_user"

**Solutions:**
- Flow uses fallback username
- Manually set username in config
- Doesn't affect cookie functionality

## Example Scripts

### CLI Script

```python
#!/usr/bin/env python3
"""
TikTok credential automation CLI.
"""
import sys
import time
from uploads import TikTokCredentialFlow, get_automation_manager

def main():
    print("TikTok Credential Automation")
    print("=" * 50)
    print()
    print("A browser window will open. Please:")
    print("  1. Log in to your TikTok account")
    print("  2. Complete any verification if prompted")
    print("  3. Wait for the script to complete")
    print()
    
    config = {
        "session_id_path": "secrets/tiktok_session.txt",
        "profile_dir": "profiles/tiktok"
    }
    
    flow = TikTokCredentialFlow(config)
    manager = get_automation_manager()
    
    flow_id = manager.run_flow(flow, headless=False, timeout=300000)
    
    # Monitor progress
    while True:
        result = manager.get_flow_result(flow_id)
        if result and result.status.value in ["completed", "failed", "cancelled"]:
            break
        
        for event in manager.get_events():
            step = event.data.get("step", event.event_type)
            print(f"[{event.platform}] {step}")
        
        time.sleep(0.5)
    
    # Results
    if result.success:
        print()
        print("✅ Login successful!")
        print(f"Username: {result.credentials.get('username', 'Unknown')}")
        print(f"Session saved: {result.secret_files.get('secrets/tiktok_session.txt', 'N/A')}")
        return 0
    else:
        print()
        print(f"❌ Login failed: {result.error_message}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
```

## Future Enhancements

Potential improvements for future versions:

1. **Automatic Password Fill**: Fill credentials from config
2. **CAPTCHA Solver Integration**: Automatic CAPTCHA solving
3. **Session Refresh**: Automatic cookie refresh on expiration
4. **Multi-Account Support**: Manage multiple TikTok accounts
5. **Headless Login**: Research headless-compatible login methods
6. **Cookie Health Check**: Periodic validation of stored cookies

## Related Documentation

- [Credential Automation System](CREDENTIAL_AUTOMATION.md)
- [Upload Configuration](../config/templates/UploadConfig.toml)
- [TikTok Upload Adapter](../uploads/tiktok.py)
- [Test Suite](../tests/uploads/test_credential_flows.py)
