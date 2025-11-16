# Credential Automation Guide

## Overview

The Credential Automation System provides **automated browser-driven credential retrieval** for all supported upload platforms. Instead of manually copying and pasting API keys, tokens, and credentials from various platform dashboards, you can use the automated flows to handle authentication directly from the GUI or CLI.

This guide covers:
- **Prerequisites**: What you need before starting
- **How to use the automated flows**: Step-by-step GUI and CLI usage
- **Platform-specific guides**: Detailed instructions for YouTube, TikTok, Instagram, and Facebook
- **Troubleshooting**: Common issues and solutions
- **Developer reference**: For those extending the system

---

## Prerequisites

Before using credential automation, ensure you have:

### 1. Playwright Installation

The automation system uses Playwright for browser automation. Install it with:

```bash
pip install playwright
playwright install chromium
```

If you encounter issues, install system dependencies:

```bash
# Linux
playwright install-deps

# macOS
# No additional dependencies usually needed

# Windows
# Run the installer as Administrator if needed
```

### 2. Platform Requirements

Each platform has specific prerequisites:

- **YouTube**: Google Cloud project with OAuth2 credentials (client ID and client secret)
- **TikTok**: Valid TikTok account credentials
- **Instagram**: Facebook page connected to an Instagram Business Account
- **Facebook**: Facebook developer app with Graph API access

See the [Platform-Specific Guides](#platform-specific-guides) section for details.

### 3. Headed Mode (Visible Browser)

Most credential flows require a **visible browser window** so you can:
- Complete login forms
- Approve OAuth consent screens
- Handle two-factor authentication (2FA/MFA)
- Complete CAPTCHAs if prompted

The automation cannot run in headless mode for these flows.

---

## How to Use: GUI Method

The easiest way to set up credentials is through the GUI.

### Step 1: Open the Uploads Tab

1. Launch the GUI:
   ```bash
   python GUInew_optimized.py
   ```

2. Navigate to the **Uploads** tab

### Step 2: Select Your Platform

The Uploads tab shows all four supported platforms:
- YouTube
- TikTok
- Instagram
- Facebook

Each platform has:
- **Enable checkbox**: Toggle uploads for this platform
- **Status indicator**: Shows current credential status
- **Action buttons**: Manage credentials and connect

### Step 3: Click "Connect / OAuth…"

Click the **"Connect / OAuth…"** button for your desired platform.

A browser window will open automatically. Follow the on-screen instructions:

- **YouTube**: Log in to Google, approve OAuth permissions
- **TikTok**: Log in to TikTok, complete any verification
- **Instagram**: Automatically connects via your Facebook page token
- **Facebook**: Log in to Facebook Developer portal, generate app credentials

### Step 4: Complete Authentication

The automation will guide you through the process:
- Fill in login forms when prompted
- Complete 2FA/MFA verification if required
- Grant permissions on OAuth consent screens
- Wait for the automation to extract and save credentials

### Step 5: Verify Success

After successful authentication:
- The status indicator updates to show "Credentials found"
- The timestamp shows when credentials were last updated
- You can now enable the platform and start uploading

---

## How to Use: CLI Method

For automation scripts or headless servers, use the CLI.

### Basic CLI Usage

```python
from uploads import get_automation_manager, YouTubeOAuthFlow

# Configure the flow
config = {
    "client_id": "your_client_id.apps.googleusercontent.com",
    "client_secret": "your_client_secret"
}

# Create and run the flow
flow = YouTubeOAuthFlow(config)
manager = get_automation_manager()

flow_id = manager.run_flow(
    flow,
    headless=False,  # Must be visible for user interaction
    timeout=300000   # 5 minutes
)

# Monitor progress
import time
while True:
    result = manager.get_flow_result(flow_id)
    if result and result.status.value in ["completed", "failed", "cancelled"]:
        break
    time.sleep(0.5)

# Check result
if result.success:
    print(f"✅ Success! Credentials saved.")
else:
    print(f"❌ Failed: {result.error_message}")
```

---

## Platform-Specific Guides

### YouTube OAuth

**Prerequisites:**
1. Create a Google Cloud project
2. Enable YouTube Data API v3
3. Create OAuth2 credentials (Desktop application type)
4. Note your client ID and client secret

**Configuration:**
Add to `config/UploadConfig.toml`:
```toml
[youtube]
enabled = true
client_id = "your_client_id.apps.googleusercontent.com"
client_secret = "your_client_secret"
refresh_token_path = "secrets/youtube_refresh_token.txt"
```

**Automated Flow:**
1. Click **"Connect / OAuth…"** for YouTube in the GUI
2. Browser opens to Google OAuth consent screen
3. Log in with your Google account
4. Click **"Allow"** to grant YouTube upload permissions
5. Automation captures the OAuth callback automatically
6. Refresh token saved to `secrets/youtube_refresh_token.txt`
7. Config updated with channel ID and channel title

**Files Created:**
- `secrets/youtube_refresh_token.txt` - Long-lived refresh token

**What Gets Populated:**
- `channel_id` - Your YouTube channel ID
- `channel_title` - Your YouTube channel name
- `refresh_token_path` - Path to saved refresh token

**Troubleshooting:**
- **"Invalid client_id"**: Verify your client ID is correct and OAuth credentials are enabled
- **"Redirect URI mismatch"**: Add `http://localhost:8080/oauth/youtube` to authorized redirect URIs in Google Cloud Console
- **"Access denied"**: Make sure you clicked "Allow" on the consent screen
- **Port 8080 in use**: Close other applications using port 8080 or configure a different port

**Manual Fallback:**
If automation fails, you can manually:
1. Visit the OAuth URL shown in the error message
2. Copy the authorization code from the redirect URL
3. Use the code exchange API manually
4. Save the refresh token to the configured path

---

### TikTok Session Authentication

**Prerequisites:**
1. Active TikTok account
2. Username and password

**Configuration:**
Add to `config/UploadConfig.toml`:
```toml
[tiktok]
enabled = true
username = ""  # Will be auto-detected
session_id_path = "secrets/tiktok_session.txt"
profile_dir = "profiles/tiktok"
```

**Automated Flow:**
1. Click **"Connect / OAuth…"** for TikTok in the GUI
2. Browser opens to TikTok login page
3. **You must manually:**
   - Enter your username/email/phone
   - Enter your password
   - Complete SMS/email verification if prompted
   - Solve any CAPTCHAs
4. Automation detects successful login
5. Session cookies extracted and saved
6. Browser storage state saved for reuse
7. Username auto-extracted from profile

**Files Created:**
- `secrets/tiktok_session.txt` - Session ID cookie
- `secrets/tiktok_tt_chain_token.txt` - TikTok chain token
- `secrets/tiktok_cookies.json` - Full cookie dictionary
- `profiles/tiktok/{username}/storage_state.json` - Browser storage state

**What Gets Populated:**
- `username` - Your TikTok username
- `session_id_path` - Path to session ID file
- `profile_dir` - Profile directory for session storage

**Troubleshooting:**
- **Login timeout**: You have 5 minutes to complete login. Retry if needed.
- **2FA/SMS verification**: The automation pauses for you to enter verification codes
- **CAPTCHA required**: Complete the CAPTCHA manually; automation will continue after
- **Session invalid**: TikTok sessions expire periodically. Re-run the flow to refresh.
- **Cookies not saved**: Check that `secrets/` directory has write permissions

**Manual Fallback:**
If automation fails:
1. Log in to TikTok manually in your browser
2. Use browser developer tools to extract `sessionid` cookie
3. Save the cookie value to `secrets/tiktok_session.txt`
4. Update `username` in config manually

---

### Facebook App Credentials & Page Token

**Prerequisites:**
1. Facebook developer account
2. Registered Facebook app
3. App must have permissions: `pages_manage_posts`, `pages_read_engagement`
4. Facebook page for posting

**Configuration:**
Add to `config/UploadConfig.toml`:
```toml
[facebook]
enabled = true
app_id = ""  # Will be extracted automatically
app_secret_path = "secrets/facebook_app_secret.txt"
page_id = ""  # Set if you have multiple pages
access_token_path = "secrets/facebook_access_token.txt"
```

**Automated Flow:**
1. Click **"Connect / OAuth…"** for Facebook in the GUI
2. Browser opens to Facebook Developers dashboard
3. **You must manually:**
   - Log in to your Facebook account
   - Complete 2FA if prompted
   - Navigate to your app (or create one)
4. Automation extracts app ID from the URL
5. Automation attempts to extract app secret from settings page
6. Browser navigates to Graph API Explorer
7. **You must manually:**
   - Generate a user access token in the Explorer
   - Grant required permissions
8. Automation exchanges short-lived token for long-lived (60-day) token
9. Automation fetches your pages and retrieves page access token
10. All credentials saved atomically

**Files Created:**
- `secrets/facebook_app_secret.txt` - App secret
- `secrets/facebook_access_token.txt` - Page access token

**What Gets Populated:**
- `app_id` - Your Facebook app ID
- `page_id` - Your Facebook page ID (auto-selected if you have one page)
- `page_name` - Your Facebook page name
- `access_token_updated_at` - ISO timestamp of last token update

**Troubleshooting:**
- **App secret extraction fails**: If automation can't extract the secret, you'll be prompted to copy it manually from the settings page
- **No pages found**: Make sure your Facebook account has at least one page
- **Multiple pages**: Set `page_id` in config to specify which page to use
- **Missing permissions**: Ensure your app has `pages_manage_posts` and `pages_read_engagement`
- **Token expired**: Page tokens last 60 days. Re-run the flow to refresh.
- **2FA delays**: The automation waits up to 5 minutes for you to complete 2FA

**Manual Fallback:**
If automation fails:
1. Get app_id and app_secret from https://developers.facebook.com/apps/
2. Use Graph API Explorer to generate a long-lived page access token
3. Save app_secret to `secrets/facebook_app_secret.txt`
4. Save page token to `secrets/facebook_access_token.txt`
5. Update config with app_id and page_id

---

### Instagram Business Account

**Prerequisites:**
1. **Facebook automation must be completed first**
2. Instagram Business Account connected to a Facebook page
3. Facebook page must have access to Instagram Graph API

**Configuration:**
Add to `config/UploadConfig.toml`:
```toml
[instagram]
enabled = true
auth_token_path = "secrets/instagram_auth_token.txt"
business_account_id = ""  # Will be populated automatically
```

**Automated Flow:**
1. **Complete Facebook automation first** (Instagram flow requires Facebook credentials)
2. Click **"Connect / OAuth…"** for Instagram in the GUI
3. **No browser interaction needed** - automation uses Facebook credentials
4. Automation calls Graph API to fetch Instagram business account info
5. Automation exchanges Facebook page token for Instagram auth token
6. Token validated against Instagram API
7. Credentials saved

**Files Created:**
- `secrets/instagram_auth_token.txt` - Instagram auth token

**What Gets Populated:**
- `business_account_id` - Instagram business account ID
- `username` - Instagram username
- `auth_token_updated_at` - ISO timestamp of last token update

**Troubleshooting:**
- **"Facebook credentials missing"**: Run Facebook automation first
- **"No Instagram account connected"**: Connect an Instagram Business Account to your Facebook page
- **Token validation failed**: Check that your Instagram account has proper permissions
- **Business account required**: Personal Instagram accounts cannot use the Graph API

**Manual Fallback:**
If automation fails:
1. Follow Facebook manual fallback first
2. Use Graph API to fetch Instagram business account: `GET /{page_id}?fields=connected_instagram_account`
3. Exchange page token for Instagram token
4. Save to `secrets/instagram_auth_token.txt`

---

## Configuration Files & Secrets

### Directory Structure

After running credential automation, your project will have:

```
project/
├── config/
│   └── UploadConfig.toml          # Upload configuration
├── secrets/                        # 🔒 Credential storage
│   ├── youtube_refresh_token.txt
│   ├── tiktok_session.txt
│   ├── tiktok_tt_chain_token.txt
│   ├── tiktok_cookies.json
│   ├── facebook_app_secret.txt
│   ├── facebook_access_token.txt
│   └── instagram_auth_token.txt
└── profiles/                       # Browser session storage
    └── tiktok/
        └── {username}/
            └── storage_state.json
```

**⚠️ Security Note:**
- The `secrets/` and `profiles/` directories contain sensitive credentials
- These directories are excluded from version control (`.gitignore`)
- **Never commit these files to Git**
- Use environment variables or secret management systems for production deployments

### Secret File Defaults

| Platform | File Path | Purpose |
|----------|-----------|---------|
| YouTube | `secrets/youtube_refresh_token.txt` | OAuth refresh token |
| TikTok | `secrets/tiktok_session.txt` | Session ID cookie |
| TikTok | `secrets/tiktok_tt_chain_token.txt` | Chain token |
| TikTok | `secrets/tiktok_cookies.json` | Full cookie set (JSON) |
| TikTok | `profiles/tiktok/{username}/storage_state.json` | Browser storage |
| Facebook | `secrets/facebook_app_secret.txt` | App secret |
| Facebook | `secrets/facebook_access_token.txt` | Page access token |
| Instagram | `secrets/instagram_auth_token.txt` | Auth token |

### Resetting Credentials

To reset credentials for a platform:

1. **Delete the secret files:**
   ```bash
   # YouTube
   rm secrets/youtube_refresh_token.txt
   
   # TikTok
   rm secrets/tiktok_session.txt secrets/tiktok_tt_chain_token.txt secrets/tiktok_cookies.json
   rm -rf profiles/tiktok/
   
   # Facebook
   rm secrets/facebook_app_secret.txt secrets/facebook_access_token.txt
   
   # Instagram
   rm secrets/instagram_auth_token.txt
   ```

2. **Update config** (optional): Clear credential fields in `config/UploadConfig.toml`

3. **Re-run automation**: Use the GUI or CLI to set up credentials again

---

## Logs and Debugging

### Where Logs Are Stored

- **GUI logs**: Shown in real-time in the GUI's log panel and Upload logs window
- **CLI logs**: Printed to stdout/stderr
- **Upload history**: Stored in `data/upload_history.json`
- **Automation events**: Emitted via event callbacks (see Developer Reference)

### Enabling Debug Logging

For detailed automation logs, enable debug mode:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

from uploads import get_automation_manager
manager = get_automation_manager()
# Now all automation steps will be logged
```

### Common Log Messages

- **"flow_started"**: Automation flow has begun
- **"flow_preparing"**: Validating configuration and prerequisites
- **"flow_browser_setup"**: Launching browser
- **"flow_executing"**: Running platform-specific automation logic
- **"flow_persisting"**: Saving credentials to disk
- **"flow_completed"**: Successfully finished
- **"flow_failed"**: Error occurred (check error_message)

---

## MFA / 2FA Handling

Most platforms support two-factor authentication. The automation handles this gracefully:

### How It Works

1. Automation navigates to the login page
2. You enter your username/password
3. Platform prompts for 2FA code (SMS, app, email, etc.)
4. **You manually enter the code** in the browser window
5. Automation detects successful login after 2FA completion
6. Flow continues normally

### Timeouts

- **YouTube OAuth**: 5-minute timeout for completing login + 2FA
- **TikTok Login**: 5-minute timeout for completing login + 2FA
- **Facebook Login**: 5-minute timeout for completing login + 2FA
- **Instagram**: No login required (uses Facebook credentials)

If you need more time, the timeout can be increased in the CLI:

```python
flow_id = manager.run_flow(flow, timeout=600000)  # 10 minutes
```

### Troubleshooting 2FA

- **Timeout errors**: Increase the timeout value
- **2FA not detected**: Make sure you're using the official browser window opened by the automation
- **Verification loop**: Some platforms may challenge you multiple times; complete all steps

---

## Headless Mode

### When Headless Mode Works

- **Instagram**: Can run headless (uses Graph API, no browser needed)

### When Visible Browser Is Required

- **YouTube**: Must be visible for OAuth consent screen
- **TikTok**: Must be visible for login form and verification
- **Facebook**: Must be visible for app navigation and Graph API Explorer

### Disabling Headless Mode

In the GUI, automation always runs in visible mode.

For CLI, explicitly set `headless=False`:

```python
flow_id = manager.run_flow(flow, headless=False)
```

---

## Troubleshooting Common Issues

### Browser Launch Failures

**Issue:** "Playwright failed to launch browser"

**Solutions:**
1. Install Chromium: `playwright install chromium`
2. Install system dependencies: `playwright install-deps`
3. Check if port 8080 is available (YouTube OAuth)
4. Verify you're not in a headless environment (SSH without X11)

### OAuth Callback Issues

**Issue:** "OAuth callback not received"

**Solutions:**
1. Check firewall settings - allow localhost connections
2. Verify redirect URI is registered in platform's developer console
3. Ensure port 8080 is not blocked or in use
4. Try a different browser profile (`reuse_browser=False`)

### Credential Persistence Failures

**Issue:** "Failed to write credentials to secrets/"

**Solutions:**
1. Check directory permissions for `secrets/`
2. Verify available disk space
3. Ensure no other process is locking the files
4. Try running with elevated permissions (not recommended for production)

### Timeout Issues

**Issue:** "Flow timeout: Could not detect successful login"

**Solutions:**
1. Increase timeout value in CLI (default: 5 minutes)
2. Check internet connection speed
3. Complete login steps more quickly
4. Verify platform is not experiencing outages

### Token Validation Failures

**Issue:** "Token validation failed"

**Solutions:**
1. Check that required permissions are granted
2. Verify API access is enabled for your account
3. Re-run automation to regenerate token
4. Check platform's API status page for outages

---

## Developer Reference

For developers extending the automation system or integrating it into other tools.

### Architecture

**Core Components:**

1. **CredentialAutomationManager**: Singleton orchestrator managing flows, browser sessions, and events
2. **CredentialFlow**: Abstract base class for platform-specific implementations
3. **Persistence Helpers**: Atomic file operations and config integration

### Creating Custom Credential Flows

Extend `CredentialFlow` to add support for new platforms:

```python
from uploads.credential_automation import CredentialFlow, CredentialFlowStatus
from playwright.sync_api import BrowserContext, Page

class CustomPlatformFlow(CredentialFlow):
    def __init__(self, config: dict):
        super().__init__("custom_platform", config)
    
    def prepare(self) -> bool:
        """Validate configuration and prerequisites."""
        # Check required config fields
        # Create directories
        # Return True if ready, False otherwise
        return True
    
    def run(self, page: Page, context: BrowserContext) -> dict:
        """Execute browser automation."""
        # Navigate to platform
        # Complete login/OAuth flow
        # Extract credentials
        # Return credentials dictionary
        return {"api_key": "...", "api_secret": "..."}
    
    def persist(self, credentials: dict) -> dict:
        """Save credentials to storage."""
        from uploads.credential_automation import atomic_write_file
        
        # Save credentials to secrets/
        atomic_write_file("secrets/custom_api_key.txt", credentials["api_key"])
        
        # Return config updates for ConfigManager
        return {
            "upload": {
                "custom_platform": {
                    "enabled": True,
                    "api_key_path": "secrets/custom_api_key.txt"
                }
            }
        }
```

### Event System

Subscribe to credential flow events for progress tracking:

```python
def on_credential_event(event):
    print(f"{event.event_type}: {event.platform} - {event.data}")

manager = get_automation_manager()
manager.add_event_callback(on_credential_event)
```

**Event Types:**
- `flow_started` - Flow execution began
- `flow_preparing` - Preparation phase
- `flow_browser_setup` - Browser initialization
- `flow_executing` - Main automation logic
- `flow_persisting` - Saving credentials
- `flow_completed` - Successful completion
- `flow_failed` - Error occurred
- `flow_cancelled` - User cancellation

### Testing

Run the comprehensive test suite:

```bash
# All credential automation tests
pytest tests/uploads/test_credential_automation.py -v

# Specific platform
pytest tests/uploads/test_credential_flows.py::TestYouTubeOAuthFlow -v
pytest tests/uploads/test_credential_flows.py::TestTikTokCredentialFlow -v
pytest tests/uploads/test_credential_flows.py::TestFacebookCredentialFlow -v
pytest tests/uploads/test_credential_flows.py::TestInstagramCredentialFlow -v
```

**Test Features:**
- Mocked browser interactions (no actual browser required)
- Atomic file operation testing
- Error scenario coverage
- Concurrent execution testing
- Integration validation

### API Reference

See existing documentation for detailed API reference:
- [YouTube OAuth Implementation](../YOUTUBE_OAUTH_IMPLEMENTATION.md)
- [TikTok Credential Flow](TIKTOK_CREDENTIAL_FLOW.md)
- [Instagram Credential Flow Implementation](../INSTAGRAM_CREDENTIAL_FLOW_IMPLEMENTATION.md)

---

## Best Practices

### Security

1. **Never commit secrets:** Ensure `.gitignore` excludes `secrets/` and `profiles/`
2. **Rotate credentials regularly:** Re-run automation flows periodically to refresh tokens
3. **Use environment variables:** For production, inject credentials via env vars instead of files
4. **Limit permissions:** Grant only required OAuth scopes/permissions
5. **Audit access:** Review platform API access logs regularly

### Performance

1. **Reuse browser sessions:** Enable `reuse_browser=True` for multiple flows
2. **Set appropriate timeouts:** Balance between user convenience and resource usage
3. **Clean up sessions:** Call `manager.cleanup()` when done to release resources

### Reliability

1. **Handle errors gracefully:** Always check `result.success` before proceeding
2. **Implement retries:** Use retry logic for transient network errors
3. **Monitor token expiration:** Set up alerts for expiring tokens
4. **Test in staging:** Validate automation with test accounts before production use

---

## Related Documentation

- [Upload Workflow Integration](../UPLOAD_WORKFLOW_INTEGRATION.md) - End-to-end upload pipeline
- [Modular Configuration](../MODULAR_CONFIG.md) - Configuration system overview
- [Upload Configuration Template](../config/templates/UploadConfig.toml) - Config file reference
- [YouTube OAuth Implementation](../YOUTUBE_OAUTH_IMPLEMENTATION.md) - Technical details for YouTube
- [TikTok Credential Flow](TIKTOK_CREDENTIAL_FLOW.md) - Technical details for TikTok
- [Instagram Credential Flow Implementation](../INSTAGRAM_CREDENTIAL_FLOW_IMPLEMENTATION.md) - Technical details for Instagram

---

## Getting Help

If you encounter issues not covered in this guide:

1. **Check logs:** Enable debug logging to see detailed automation steps
2. **Review error messages:** Error messages include category and actionable information
3. **Search documentation:** Use your editor's search to find relevant sections
4. **Test with manual methods:** Use manual fallback steps to isolate automation issues
5. **Report bugs:** If automation consistently fails, file a bug report with logs

---

**Last Updated:** November 2024  
**Version:** 2.0 (Multi-platform credential automation with GUI integration)
