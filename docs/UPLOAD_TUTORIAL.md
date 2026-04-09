# Upload System Tutorial: TikTok & Instagram vs YouTube & Facebook

## Table of Contents

1. [Upload Architecture Overview](#upload-architecture-overview)
2. [Platform Comparison](#platform-comparison)
3. [Authentication Deep Dive](#authentication-deep-dive)
4. [Common Issues & Troubleshooting](#common-issues--troubleshooting)
5. [Step-by-Step Setup Guide](#step-by-step-setup-guide)
6. [Debugging & Logs](#debugging--logs)
7. [FAQ](#faq)

---

## Upload Architecture Overview

VideoMaker2 uses a modular upload system designed to handle multiple platforms with different authentication methods and upload protocols. Understanding this architecture will help you troubleshoot issues and configure platforms correctly.

### Core Components

#### 1. UploadManager
The central coordinator that manages all upload operations:
- **Job Queue**: Queues videos for upload across multiple platforms
- **Worker Threads**: Processes uploads concurrently (configurable number of workers)
- **Event System**: Emits real-time events for UI updates (progress, status changes, errors)
- **History Tracking**: Saves upload results to disk for audit trails

#### 2. BaseUploadAdapter
The foundation class that all platform adapters inherit from:
- **Retry Logic**: Automatic retry with exponential backoff (default 3 attempts)
- **Token Management**: Handles token expiration checking and refresh triggers
- **Progress Tracking**: Reports bytes uploaded and completion percentage
- **Event Emission**: Standardized events across all platforms
- **File Validation**: Checks video file existence, size, and readability

#### 3. Platform-Specific Adapters
Each platform has its own adapter that implements:
- `authenticate()` - Establishes connection with the platform
- `refresh_token()` - Refreshes expired authentication tokens
- `prepare_payload()` - Formats video metadata for the platform's API
- `upload()` - Executes the actual upload with platform-specific protocols

**Available Adapters:**
- `YouTubeAdapter` - Uses Google API client libraries with OAuth2
- `FacebookAdapter` - Uses Graph API with chunked resumable uploads
- `TikTokAdapter` - Uses session-based authentication (no OAuth)
- `InstagramAdapter` - Uses Graph API with two-phase container upload

### Upload Lifecycle

Every upload follows this standardized flow:

```
1. Job Creation
   ├─ User provides: video_path, title, description, tags, visibility
   └─ Manager creates UploadJob with unique job_id

2. Job Queuing
   ├─ Job added to internal queue
   ├─ Status: PENDING
   └─ Event: job_queued

3. Worker Assignment
   ├─ Worker thread picks job from queue
   └─ Status: AUTHENTICATING

4. Authentication
   ├─ Adapter checks if already authenticated
   ├─ If not: calls authenticate() method
   ├─ If token expired: calls refresh_token()
   ├─ Event: auth_start → auth_success
   └─ Status: PREPARING

5. Payload Preparation
   ├─ Adapter formats metadata for platform API
   ├─ Validates video file exists and is readable
   ├─ Checks file size against platform limits
   └─ Event: preparing

6. Upload Execution
   ├─ Status: UPLOADING
   ├─ Event: upload_start (includes file_size)
   ├─ Adapter transfers video data to platform
   ├─ Progress events emitted during transfer
   └─ Event: progress (percentage)

7. Platform Processing
   ├─ Status: PROCESSING
   ├─ Platform validates and processes video
   ├─ Event: processing
   └─ Wait for platform confirmation

8. Completion
   ├─ Status: COMPLETED or FAILED
   ├─ Event: upload_complete or job_failed
   ├─ Result includes platform_id and platform_url
   └─ Job saved to history file

9. Retry (if failed)
   ├─ If error is retryable (network, temporary)
   ├─ Exponential backoff delay (1s → 2s → 4s → ...)
   ├─ Event: retry (includes retry_count)
   └─ Return to step 4
```

### How Authentication Works

Authentication is the **#1 cause** of upload failures. Here's how each platform handles it:

| Aspect | OAuth Platforms (YT, IG, FB) | Session-Based (TikTok) |
|--------|------------------------------|------------------------|
| **Initial Setup** | OAuth flow with user consent | Browser cookie extraction |
| **Token Storage** | Refresh token in secrets/ | Session ID in secrets/ |
| **Token Lifetime** | Short-lived access tokens (1 hour) | Long-lived sessions (months) |
| **Auto-Refresh** | Yes, handled by adapter | No, manual re-extraction needed |
| **Expiration Handling** | Automatic via refresh_token() | Fails with auth error |

---

## Platform Comparison

Understanding the differences between platforms is crucial for troubleshooting. Here's a comprehensive comparison:

### Authentication Methods

| Platform | Method | Token Type | Lifetime | Auto-Refresh | Setup Complexity |
|----------|--------|------------|----------|--------------|------------------|
| **YouTube** | OAuth2 | Refresh Token | Persistent | ✅ Yes | Medium (Google Console) |
| **Facebook** | OAuth | Page Access Token | 60 days | ⚠️ Via user token | Medium (App setup) |
| **Instagram** | OAuth | User Access Token | 60 days | ⚠️ Optional | High (Business account required) |
| **TikTok** | Session | Session ID Cookie | Months* | ❌ No | Low (Browser extraction) |

*TikTok sessions can last months but may expire with changed usage patterns or security checks.

### Upload Protocols

| Platform | Protocol | Chunking | Resumable | Max File Size | Processing Time |
|----------|----------|----------|-----------|---------------|-----------------|
| **YouTube** | Resumable Upload API | 1MB chunks | ✅ Yes | Unlimited* | Fast (minutes) |
| **Facebook** | Chunked Upload API | 4MB chunks | ✅ Yes | 10 GB | Medium (5-15 min) |
| **Instagram** | Container + Publish | Single upload | ❌ No | 1 GB | Medium (5-10 min) |
| **TikTok** | Multipart Upload | Single upload | ❌ No | 287 MB | Slow (processing) |

*YouTube has no technical file size limit, but processing may fail for very large files.

### API Libraries

| Platform | Library | Language | Upload Method |
|----------|---------|----------|---------------|
| **YouTube** | google-api-python-client | Python | MediaFileUpload with progress callbacks |
| **Facebook** | requests (Graph API) | Python | Manual chunked upload with session ID |
| **Instagram** | requests (Graph API) | Python | Two-phase: container creation → publish |
| **TikTok** | requests (Business API) | Python | Multipart form data upload |

### Video Requirements

| Platform | Format | Resolution | Duration | Frame Rate | Audio |
|----------|--------|------------|----------|------------|-------|
| **YouTube** | MP4, MOV, AVI, etc. | Up to 8K | Unlimited | Any | Optional |
| **Facebook** | MP4, MOV | Up to 4K | Unlimited | 30-60 fps | Optional |
| **Instagram** | MP4 (H.264) | 1080x1920 max | **3-90 seconds** | 23-60 fps | Required |
| **TikTok** | MP4, MOV, WebM | 1080x1920 max | **3-60 seconds** | 23-60 fps | Required |

⚠️ **Critical**: Instagram and TikTok enforce strict duration limits. Videos outside the range will be rejected.

### Why TikTok and Instagram Are Different

**TikTok uses session-based authentication** for these reasons:
1. **Regional API Restrictions**: TikTok's OAuth API is not available in all regions
2. **Business API Focus**: Official API is designed for ad platforms, not content creators
3. **Session Stability**: Session IDs are long-lived and don't require frequent refreshes
4. **Simplicity**: No complex OAuth flow or app registration needed

**Instagram requires Business accounts** because:
1. **Graph API Limitations**: Personal accounts can't use the Graph API for content publishing
2. **Business Features**: Publishing via API requires business-level permissions
3. **Facebook Integration**: Business accounts are linked to Facebook Pages for management
4. **API Compliance**: Instagram restricts programmatic posting to business use cases

---

## Authentication Deep Dive

This section explains exactly how to set up authentication for each platform, including where tokens come from and how they're used.

### TikTok Authentication

**Authentication Method**: Session ID cookie extraction

#### How It Works
TikTok authentication uses your browser's login session cookie (`sessionid`). When you log into TikTok in a browser, the server sets this cookie to identify you. We extract and save this cookie for API requests.

#### Required Files
- `secrets/tiktok_session.txt` - Contains the session ID cookie value

#### Setup Steps

**Option 1: Automated Flow (Recommended)**
1. Open the GUI and navigate to the **Uploads** tab
2. Click **"Connect / OAuth..."** for TikTok
3. A browser window opens - log in to TikTok
4. Complete any 2FA/SMS verification if prompted
5. The flow automatically extracts and saves your session ID
6. Close the browser when you see "Success" message

**Option 2: Manual Extraction**
1. Open TikTok in your browser and log in: https://www.tiktok.com/
2. Open Developer Tools (F12 or right-click → Inspect)
3. Navigate to **Application** tab (Chrome) or **Storage** tab (Firefox)
4. Click **Cookies** → `https://www.tiktok.com`
5. Find the cookie named `sessionid`
6. Copy the **Value** (long string of letters/numbers)
7. Create file `secrets/tiktok_session.txt` and paste the value
8. Save and close

#### Configuration
In `config.toml` or `UploadConfig.toml`:

```toml
[uploads.tiktok]
enabled = true
session_id_path = "secrets/tiktok_session.txt"
visibility = "public"
retry_limit = 3
max_hashtags = 8
default_hashtags = ["reddit", "redditstories", "fyp"]
duet_enabled = true
stitch_enabled = true
```

#### Session Expiration
- **Typical Lifetime**: Months (3-6 months or longer)
- **Expiration Triggers**:
  - Logging out of TikTok in browser
  - Changing password
  - Security checks (suspicious activity, IP changes)
  - Explicit session termination by TikTok

**Signs Your Session Expired**:
- Upload fails with "401 Unauthorized" error
- Error message: "TikTok authentication expired"
- Logs show: "Authentication Error" during upload

**How to Refresh**:
1. Re-extract session ID using steps above
2. Overwrite `secrets/tiktok_session.txt` with new value
3. Retry upload - no restart needed

---

### Instagram Authentication

**Authentication Method**: OAuth2 Access Token (Business Account Required)

#### How It Works
Instagram uses Facebook's Graph API for programmatic uploads. You must have an Instagram Business Account connected to a Facebook Page, then generate a long-lived user access token with Instagram permissions.

#### Required Files
- `secrets/instagram_auth_token.txt` - Contains the access token

#### Prerequisites
1. **Instagram Business Account** (not personal)
   - Go to Instagram app → Settings → Account → Switch to Professional Account → Business
   - Or convert via Facebook Business Suite

2. **Facebook Page** linked to Instagram account
   - Required for Graph API access
   - Can be created at facebook.com/pages/create

3. **Facebook App** (optional, for manual token generation)
   - Create at developers.facebook.com
   - Add Instagram Graph API permissions

#### Setup Steps

**Option 1: Automated Flow (Recommended)**
1. Open the GUI and navigate to the **Uploads** tab
2. Click **"Connect / OAuth..."** for Instagram
3. Follow the automated flow to generate a token
4. The token is automatically saved to `secrets/instagram_auth_token.txt`

**Option 2: Manual Token Generation**
1. Go to **Facebook Graph API Explorer**: https://developers.facebook.com/tools/explorer/
2. Select your Facebook App (or create one)
3. Click **"Generate Access Token"**
4. Grant these permissions:
   - `instagram_basic`
   - `instagram_content_publish`
   - `pages_read_engagement`
5. Copy the **short-lived token**
6. Exchange for **long-lived token**:
   ```bash
   curl -X GET "https://graph.facebook.com/v18.0/oauth/access_token?\
grant_type=fb_exchange_token&\
client_id=YOUR_APP_ID&\
client_secret=YOUR_APP_SECRET&\
fb_exchange_token=SHORT_LIVED_TOKEN"
   ```
7. Save the long-lived token to `secrets/instagram_auth_token.txt`

#### Configuration
In `config.toml` or `UploadConfig.toml`:

```toml
[uploads.instagram]
enabled = true
auth_token_path = "secrets/instagram_auth_token.txt"
visibility = "public"
retry_limit = 3
caption_hashtags = ["reddit", "redditstories", "viral"]
share_to_feed = true
```

#### Token Expiration
- **Lifetime**: 60 days (long-lived tokens)
- **Refresh**: Can be extended before expiration
- **Auto-Refresh**: The adapter attempts automatic refresh on expiration

**Signs Your Token Expired**:
- Upload fails with "401 Unauthorized" or "190 Access Token Error"
- Error message: "Instagram authentication expired"
- Logs show: "Invalid OAuth access token"

**How to Refresh**:
1. Re-generate token using steps above
2. Overwrite `secrets/instagram_auth_token.txt`
3. Or use the automated flow to refresh

#### Common Instagram Issues
- **"Not a business account"**: Convert to Business account in Instagram app
- **"User ID not found"**: Token doesn't have proper permissions - regenerate with correct scopes
- **"Invalid user"**: Instagram account not linked to Facebook Page
- **Video rejected**: Check duration (3-90 seconds), format (MP4 H.264), and resolution (≤1080x1920)

---

### YouTube Authentication

**Authentication Method**: OAuth2 with Refresh Token

#### How It Works
YouTube uses Google's OAuth2 flow. You authorize your application once, and Google provides a refresh token that can generate new access tokens indefinitely (until revoked).

#### Required Files
- `secrets/youtube_refresh_token.txt` - Contains the refresh token
- Google Cloud project credentials (client_id, client_secret)

#### Setup Steps

**Option 1: Automated Flow (Recommended)**
1. Set up Google Cloud project first (see prerequisites)
2. Open the GUI and navigate to the **Uploads** tab
3. Click **"Connect / OAuth..."** for YouTube
4. A browser opens with Google OAuth consent screen
5. Log in to your Google account
6. Grant permissions (YouTube Upload scope)
7. The refresh token is automatically saved

**Option 2: Manual OAuth Flow**
1. Create OAuth2 credentials in Google Cloud Console
2. Run OAuth flow locally:
   ```python
   from google_auth_oauthlib.flow import InstalledAppFlow
   
   flow = InstalledAppFlow.from_client_secrets_file(
       'client_secrets.json',
       scopes=['https://www.googleapis.com/auth/youtube.upload']
   )
   credentials = flow.run_local_server(port=8080)
   
   # Save refresh token
   with open('secrets/youtube_refresh_token.txt', 'w') as f:
       f.write(credentials.refresh_token)
   ```

#### Prerequisites
1. **Google Cloud Project**
   - Go to: https://console.cloud.google.com/
   - Create a new project (e.g., "VideoMaker2-Uploads")

2. **Enable YouTube Data API v3**
   - In the project, go to **APIs & Services** → **Library**
   - Search for "YouTube Data API v3"
   - Click **Enable**

3. **Create OAuth2 Credentials**
   - Go to **APIs & Services** → **Credentials**
   - Click **Create Credentials** → **OAuth client ID**
   - Application type: **Desktop app** or **Web application**
   - Add redirect URI: `http://localhost:8080/` (for local flow)
   - Download credentials JSON or copy client_id and client_secret

#### Configuration
In `config.toml` or `UploadConfig.toml`:

```toml
[uploads.youtube]
enabled = true
client_id = "YOUR_CLIENT_ID.apps.googleusercontent.com"
client_secret = "YOUR_CLIENT_SECRET"
refresh_token_path = "secrets/youtube_refresh_token.txt"
visibility = "private"  # or "unlisted", "public"
retry_limit = 3
category = "Entertainment"
playlist_id = ""  # Optional: add to playlist
tags = ["reddit", "stories", "aita"]
```

#### Token Expiration
- **Refresh Token**: Never expires (until revoked)
- **Access Token**: Expires after 1 hour
- **Auto-Refresh**: ✅ Yes, adapter automatically refreshes access tokens

**No manual intervention needed** - the adapter handles token refresh transparently.

#### Common YouTube Issues
- **"OAuth requires manual authorization"**: Need to run OAuth flow once to get refresh token
- **"Invalid refresh token"**: Token was revoked or app credentials changed - re-run OAuth flow
- **Quota exceeded**: YouTube API has daily quota limits - wait 24 hours or request quota increase
- **Upload hangs**: Large files may take time - check progress events in logs

---

### Facebook Authentication

**Authentication Method**: Page Access Token (OAuth)

#### How It Works
Facebook uses page access tokens to post on behalf of a Facebook Page. You can generate this token from a user access token or directly from the Facebook Business Suite.

#### Required Files
- `secrets/facebook_access_token.txt` - Page access token
- `secrets/facebook_user_access_token.txt` - (Optional) For cross-account and auto-refresh

#### Setup Steps

**Option 1: Automated Flow (Recommended)**
1. Open the GUI and navigate to the **Uploads** tab
2. Click **"Connect / OAuth..."** for Facebook
3. Log in and grant permissions
4. Select the page to post to
5. Token is automatically saved

**Option 2: Manual Token Generation**
1. Go to **Facebook Business Suite**: https://business.facebook.com/
2. Navigate to **Business Settings** → **Users** → **System Users** (or use your own user)
3. Generate a user access token with permissions:
   - `pages_manage_posts`
   - `pages_read_engagement`
4. Exchange for page token:
   ```bash
   curl -X GET "https://graph.facebook.com/v18.0/PAGE_ID?\
fields=access_token&\
access_token=USER_ACCESS_TOKEN"
   ```
5. Save page token to `secrets/facebook_access_token.txt`

#### Configuration
In `config.toml` or `UploadConfig.toml`:

```toml
[uploads.facebook]
enabled = true
page_id = "YOUR_PAGE_ID"
access_token_path = "secrets/facebook_access_token.txt"
user_access_token_path = "secrets/facebook_user_access_token.txt"  # Optional
visibility = "EVERYONE"  # or "ALL_FRIENDS", "SELF"
retry_limit = 3
tags = ["reddit", "stories"]
```

#### Token Expiration
- **Page Token**: 60 days (if derived from user token)
- **User Token**: Can be long-lived (60 days)
- **Auto-Refresh**: ⚠️ Yes, if user token is provided

**How Auto-Refresh Works**:
1. If `user_access_token_path` is configured, the adapter can automatically derive a new page token when the old one expires
2. If only `access_token_path` is configured, token must be manually refreshed

**Signs Your Token Expired**:
- Upload fails with "190 Invalid OAuth 2.0 Access Token"
- Error message: "Facebook authentication expired"

**How to Refresh**:
1. Re-generate tokens using steps above
2. Or use the automated flow

---

## Common Issues & Troubleshooting

This section addresses the most frequent problems users encounter. Follow these flowcharts to diagnose and fix issues.

### Issue Category 1: TikTok Upload Failures

#### Problem: "Session ID not found"
**Error Message**: `TikTok session ID not found. Please configure session_id_path.`

**Cause**: No session ID file or file is empty.

**Solution**:
1. Check if file exists: `secrets/tiktok_session.txt`
2. If missing, create it using the automated flow or manual extraction (see [TikTok Authentication](#tiktok-authentication))
3. Verify file is not empty: `cat secrets/tiktok_session.txt`
4. Ensure path in config matches: Check `session_id_path` in `UploadConfig.toml`

---

#### Problem: Upload hangs or times out
**Error Message**: `TikTok upload timed out` or no error but job stuck in UPLOADING status.

**Cause**: Session expired or network issues.

**Solution**:
1. Check logs for detailed error messages
2. Re-extract session ID (it may have expired)
3. Verify TikTok API is accessible:
   ```bash
   curl -H "Cookie: sessionid=YOUR_SESSION_ID" https://www.tiktok.com/api/user/detail/
   ```
4. Check if video meets TikTok requirements (duration, format)
5. Try uploading a different video to isolate video-specific issues

---

#### Problem: "403 Forbidden" or "401 Unauthorized"
**Error Message**: `TikTok authentication expired`

**Cause**: Session ID lacks necessary permissions or has expired.

**Solution**:
1. Re-extract session ID from browser (see [TikTok Authentication](#tiktok-authentication))
2. Ensure you're logged into the correct TikTok account
3. Verify account has permission to post videos (not banned or restricted)
4. Check if account requires additional verification (phone, email)

---

#### Problem: "TikTok upload failed: Unknown error"
**Error Message**: `TikTok upload failed: Unknown error` or `status_code != 0`

**Cause**: Platform-specific API error.

**Solution**:
1. Check TikTok logs for `status_msg` field with specific error details
2. Common platform errors:
   - **Video already uploaded**: TikTok detected duplicate content
   - **Content violation**: Video violates community guidelines
   - **Format error**: Video codec or resolution not supported
3. Try uploading manually on TikTok to see if account has restrictions
4. Wait 5-10 minutes and retry (temporary API issues)

---

### Issue Category 2: Instagram Upload Failures

#### Problem: "Not a business account"
**Error Message**: `Not a business account` or `This endpoint requires an Instagram Business Account`

**Cause**: Personal Instagram account used instead of Business account.

**Solution**:
1. Convert to Business account:
   - Open Instagram app
   - Go to **Settings** → **Account**
   - Select **Switch to Professional Account**
   - Choose **Business**
2. Link to Facebook Page:
   - Go to **Settings** → **Account** → **Linked Accounts** → **Facebook**
   - Select a Facebook Page to link to
3. Regenerate access token with Business account
4. Retry upload

---

#### Problem: "Invalid access token"
**Error Message**: `Instagram authentication expired` or `Invalid OAuth access token`

**Cause**: Token expired (60-day lifetime) or was revoked.

**Solution**:
1. Check token expiration:
   ```bash
   curl "https://graph.facebook.com/v18.0/debug_token?\
input_token=YOUR_TOKEN&\
access_token=YOUR_TOKEN"
   ```
2. Regenerate token using the automated flow or manual method
3. Ensure token has these permissions:
   - `instagram_basic`
   - `instagram_content_publish`
   - `pages_read_engagement`
4. Save new token to `secrets/instagram_auth_token.txt`

---

#### Problem: "User ID not found"
**Error Message**: `Failed to get Instagram user ID`

**Cause**: Token doesn't have `id` field permission or wrong account type.

**Solution**:
1. Test token:
   ```bash
   curl "https://graph.facebook.com/v18.0/me?fields=id,username&access_token=YOUR_TOKEN"
   ```
2. If no `id` returned, regenerate token with proper permissions
3. Ensure token is for the Instagram Business account (not Facebook account)
4. Verify Instagram account is linked to Facebook Page

---

#### Problem: Reels upload failing
**Error Message**: `Video file too large` or `Instagram reported an error processing the video`

**Cause**: Video doesn't meet Instagram Reels requirements.

**Solution**:
Check video requirements:
- **Duration**: 3-90 seconds (strict requirement)
- **Format**: MP4 with H.264 codec
- **Resolution**: Maximum 1080x1920 (vertical)
- **File Size**: ≤ 1 GB
- **Frame Rate**: 23-60 fps
- **Audio**: Required (silent videos may be rejected)

If video meets requirements:
1. Check logs for specific error from Instagram
2. Wait 5-10 minutes - Instagram processing can be slow
3. Try converting video with FFmpeg:
   ```bash
   ffmpeg -i input.mp4 -c:v libx264 -preset medium -crf 23 \
          -vf "scale=1080:1920:force_original_aspect_ratio=decrease" \
          -c:a aac -b:a 192k output.mp4
   ```

---

### Issue Category 3: Configuration Issues

#### Problem: Missing credentials directory
**Error Message**: `FileNotFoundError: [Errno 2] No such file or directory: 'secrets/...'`

**Cause**: `secrets/` directory doesn't exist.

**Solution**:
1. Create the directory:
   ```bash
   mkdir -p secrets
   ```
2. Set proper permissions:
   ```bash
   chmod 700 secrets  # Owner-only access
   ```
3. Add to `.gitignore` to avoid committing secrets:
   ```
   secrets/
   profiles/
   ```

---

#### Problem: Wrong file paths in config
**Error Message**: Various authentication errors or file not found.

**Cause**: Incorrect paths in `config.toml` or `UploadConfig.toml`.

**Solution**:
1. Check paths in config:
   ```toml
   [uploads.youtube]
   refresh_token_path = "secrets/youtube_refresh_token.txt"  # Relative to project root
   
   [uploads.tiktok]
   session_id_path = "secrets/tiktok_session.txt"
   
   [uploads.instagram]
   auth_token_path = "secrets/instagram_auth_token.txt"
   
   [uploads.facebook]
   access_token_path = "secrets/facebook_access_token.txt"
   ```
2. Verify files exist at these paths
3. Use absolute paths if working from different directories
4. Check file permissions: `ls -la secrets/`

---

#### Problem: Disabled platform
**Error Message**: Job created but never processed, or "Platform not enabled".

**Cause**: Platform is disabled in configuration.

**Solution**:
1. Open `UploadConfig.toml` or `config.toml`
2. Find the platform section (e.g., `[uploads.tiktok]`)
3. Ensure `enabled = true`:
   ```toml
   [uploads.tiktok]
   enabled = true  # Must be true
   ```
4. Restart the application if running
5. Verify in GUI that platform checkbox is checked

---

### Issue Category 4: Upload Failures

#### Problem: Network timeouts
**Error Message**: `Network error during ... upload` or `Upload timed out`

**Cause**: Slow/unstable internet connection or large video file.

**Solution**:
1. Check internet connection speed
2. Try uploading a smaller test video first
3. Increase timeout in adapter code (for developers)
4. For large files:
   - Use wired connection instead of WiFi
   - Compress video before upload
   - Wait for better network conditions
5. Retry - the upload system will automatically retry with exponential backoff

---

#### Problem: Quota exceeded
**Error Message**: `YouTube API quota exceeded` or `TikTok rate limit exceeded`

**Cause**: Platform API limits reached for the day.

**Solution**:
| Platform | Daily Limit | Reset Time | Solution |
|----------|-------------|------------|----------|
| **YouTube** | 10,000 units (≈50-100 uploads) | Midnight PST | Wait or request quota increase at Google Cloud Console |
| **Facebook** | 200 API calls per user per hour | Rolling 1 hour | Wait 1 hour |
| **Instagram** | 200 API calls per user per hour | Rolling 1 hour | Wait 1 hour |
| **TikTok** | Varies by account | Unknown | Wait 24 hours |

**Prevention**:
- Batch uploads during off-peak hours
- Use multiple accounts if allowed
- Implement upload scheduling

---

#### Problem: Invalid video format
**Error Message**: `Video file not found or invalid` or platform-specific format error.

**Cause**: Video format not supported by platform or file corrupted.

**Solution**:
1. Check video format:
   ```bash
   ffprobe video.mp4
   ```
2. Convert to platform-compatible format:
   ```bash
   # For YouTube (most flexible)
   ffmpeg -i input.mov -c:v libx264 -c:a aac output.mp4
   
   # For Instagram/TikTok (strict requirements)
   ffmpeg -i input.mp4 -c:v libx264 -preset medium -crf 23 \
          -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2" \
          -c:a aac -b:a 192k -ar 44100 output.mp4
   ```
3. Verify file is not corrupted: Try playing in VLC or media player
4. Check file size against platform limits

---

### Issue Category 5: Authentication Loop

#### Problem: Repeated authentication failures
**Error Message**: Constant "authentication expired" or "invalid token" errors.

**Cause**: Token/session keeps getting invalidated.

**Solution**:
1. **For TikTok**:
   - Stop logging out of TikTok in browser while uploads are running
   - Don't change TikTok password
   - Use a dedicated browser profile for TikTok automation

2. **For Instagram/Facebook**:
   - Check if app was deauthorized in Facebook settings
   - Ensure token has proper permissions
   - Generate long-lived token instead of short-lived

3. **For YouTube**:
   - Verify OAuth consent screen is published (not in testing mode)
   - Check if refresh token was revoked in Google Account settings
   - Ensure app credentials (client_id, client_secret) haven't changed

---

## Step-by-Step Setup Guide

Complete walkthrough for setting up each platform from scratch.

### TikTok Setup (Session-Based)

**Prerequisites**: TikTok account with posting permissions

**Time Required**: 5 minutes

#### Step 1: Create Secrets Directory
```bash
mkdir -p secrets
chmod 700 secrets
```

#### Step 2: Extract Session ID

**Method A: Automated (Recommended)**
1. Launch VideoMaker2 GUI:
   ```bash
   python GUInew_optimized.py
   ```
2. Go to **Uploads** tab
3. Find **TikTok** section
4. Click **"Connect / OAuth..."** button
5. Browser window opens → Log in to TikTok
6. Complete 2FA/SMS if prompted
7. Wait for "Success" message
8. Session ID automatically saved to `secrets/tiktok_session.txt`

**Method B: Manual Extraction**
1. Open Chrome/Firefox and go to https://www.tiktok.com/
2. Log in to your TikTok account
3. Open Developer Tools: Press `F12` or right-click → **Inspect**
4. Navigate to **Application** tab (Chrome) or **Storage** tab (Firefox)
5. In left sidebar, expand **Cookies** → Click `https://www.tiktok.com`
6. Find cookie named `sessionid` in the list
7. Click on it and copy the **Value** (e.g., `a1b2c3d4e5f6...`)
8. Create file and save:
   ```bash
   echo "YOUR_SESSION_ID_HERE" > secrets/tiktok_session.txt
   ```

#### Step 3: Configure UploadConfig.toml
Edit `config/templates/UploadConfig.toml` or your main config:

```toml
[uploads.tiktok]
enabled = true
session_id_path = "secrets/tiktok_session.txt"
visibility = "public"  # "public", "friends", or "private"
retry_limit = 3
max_hashtags = 8
default_hashtags = ["reddit", "redditstories", "fyp", "storytime"]
duet_enabled = true
stitch_enabled = true
auto_captions = true
```

#### Step 4: Test Upload
Run a test upload:

```bash
python -c "
from uploads import UploadManager
from utils.settings import get_upload_settings

config = get_upload_settings()
manager = UploadManager(config)

job = manager.create_job(
    platform='tiktok',
    video_path='test_video.mp4',  # Replace with real path
    title='Test Upload',
    description='Testing TikTok upload from VideoMaker2',
    tags=['test'],
    visibility='private'
)

success = manager.upload_sync(job)
print(f'Upload {"succeeded" if success else "failed"}: {job.status.value}')
if job.platform_url:
    print(f'Video URL: {job.platform_url}')
"
```

#### Step 5: Verify
- Check TikTok account for uploaded video
- Check logs for any error messages
- Save session ID in secure location for backup

**Session Maintenance**:
- Session lasts months - no frequent re-extraction needed
- Re-extract if you get auth errors or change password
- Keep browser logged in while uploads are active

---

### Instagram Setup (OAuth Business Account)

**Prerequisites**: 
- Instagram Business Account (not personal)
- Facebook Page linked to Instagram
- Facebook Developer account (optional for manual setup)

**Time Required**: 15-20 minutes (first-time setup)

#### Step 1: Convert to Business Account
1. Open Instagram mobile app
2. Go to **Settings** → **Account**
3. Select **Switch to Professional Account**
4. Choose **Business** (not Creator)
5. Complete category and contact info setup

#### Step 2: Link to Facebook Page
1. In Instagram settings, go to **Account** → **Linked Accounts**
2. Select **Facebook**
3. Choose an existing Facebook Page or create a new one
4. Grant connection permissions

#### Step 3: Generate Access Token

**Method A: Automated (Recommended)**
1. Launch VideoMaker2 GUI
2. Go to **Uploads** tab
3. Find **Instagram** section
4. Click **"Connect / OAuth..."** button
5. Follow automated flow
6. Token automatically saved

**Method B: Manual via Graph API Explorer**
1. Go to https://developers.facebook.com/tools/explorer/
2. Select your Facebook App (or create one: https://developers.facebook.com/apps)
3. Click **"Generate Access Token"**
4. Grant permissions:
   - `instagram_basic`
   - `instagram_content_publish`
   - `pages_read_engagement`
5. Copy the short-lived token (valid for 1 hour)
6. Exchange for long-lived token (valid for 60 days):
   ```bash
   curl -X GET "https://graph.facebook.com/v18.0/oauth/access_token?\
grant_type=fb_exchange_token&\
client_id=YOUR_APP_ID&\
client_secret=YOUR_APP_SECRET&\
fb_exchange_token=SHORT_LIVED_TOKEN"
   ```
7. Extract `access_token` from JSON response
8. Save to file:
   ```bash
   echo "YOUR_LONG_LIVED_TOKEN" > secrets/instagram_auth_token.txt
   ```

#### Step 4: Verify Token
Test the token to ensure it works:

```bash
curl "https://graph.facebook.com/v18.0/me?fields=id,username&access_token=YOUR_TOKEN"
```

Expected response:
```json
{
  "id": "1234567890",
  "username": "your_instagram_username"
}
```

#### Step 5: Configure UploadConfig.toml
```toml
[uploads.instagram]
enabled = true
auth_token_path = "secrets/instagram_auth_token.txt"
visibility = "public"
retry_limit = 3
caption_hashtags = ["reddit", "redditstories", "viral", "fyp"]
share_to_feed = true  # Share Reels to main feed
```

#### Step 6: Test Upload
```bash
python -c "
from uploads import UploadManager
from utils.settings import get_upload_settings

config = get_upload_settings()
manager = UploadManager(config)

job = manager.create_job(
    platform='instagram',
    video_path='test_video.mp4',  # Must be 3-90 seconds
    title='Test Upload',
    description='Testing Instagram upload',
    tags=['test'],
    visibility='public'
)

success = manager.upload_sync(job)
print(f'Upload {"succeeded" if success else "failed"}: {job.status.value}')
"
```

**Important Notes**:
- Video MUST be 3-90 seconds duration (strict requirement)
- Use MP4 format with H.264 codec
- Maximum resolution: 1080x1920 (vertical)
- Token expires after 60 days - set reminder to refresh

---

### YouTube Setup (OAuth2)

**Prerequisites**: 
- Google account with YouTube channel
- Google Cloud project (free tier)

**Time Required**: 10-15 minutes (first-time setup)

#### Step 1: Create Google Cloud Project
1. Go to https://console.cloud.google.com/
2. Click **"Select a project"** → **"New Project"**
3. Enter project name: "VideoMaker2-Uploads"
4. Click **"Create"**

#### Step 2: Enable YouTube Data API v3
1. In the project dashboard, go to **APIs & Services** → **Library**
2. Search for "YouTube Data API v3"
3. Click on it and click **"Enable"**

#### Step 3: Create OAuth2 Credentials
1. Go to **APIs & Services** → **Credentials**
2. Click **"Create Credentials"** → **"OAuth client ID"**
3. If prompted, configure OAuth consent screen first:
   - User type: **External**
   - App name: "VideoMaker2"
   - User support email: Your email
   - Scopes: Add `../auth/youtube.upload`
   - Test users: Add your Google account
   - Save and continue
4. Back to credentials, choose application type: **Desktop app**
5. Name: "VideoMaker2 Desktop Client"
6. Click **"Create"**
7. Copy **Client ID** and **Client Secret**

#### Step 4: Run OAuth Flow

**Method A: Automated (Recommended)**
1. Add credentials to `UploadConfig.toml`:
   ```toml
   [uploads.youtube]
   enabled = true
   client_id = "YOUR_CLIENT_ID.apps.googleusercontent.com"
   client_secret = "YOUR_CLIENT_SECRET"
   refresh_token_path = "secrets/youtube_refresh_token.txt"
   ```
2. Launch VideoMaker2 GUI
3. Go to **Uploads** tab
4. Find **YouTube** section
5. Click **"Connect / OAuth..."** button
6. Browser opens with Google OAuth consent screen
7. Log in to Google account
8. Click **"Allow"** to grant permissions
9. Refresh token automatically saved

**Method B: Manual Python Script**
```python
from google_auth_oauthlib.flow import InstalledAppFlow

# Download client_secrets.json from Google Cloud Console
flow = InstalledAppFlow.from_client_secrets_file(
    'client_secrets.json',
    scopes=['https://www.googleapis.com/auth/youtube.upload']
)

credentials = flow.run_local_server(port=8080)

# Save refresh token
with open('secrets/youtube_refresh_token.txt', 'w') as f:
    f.write(credentials.refresh_token)

print(f"Refresh token saved!")
```

#### Step 5: Configure UploadConfig.toml
```toml
[uploads.youtube]
enabled = true
client_id = "YOUR_CLIENT_ID.apps.googleusercontent.com"
client_secret = "YOUR_CLIENT_SECRET"
refresh_token_path = "secrets/youtube_refresh_token.txt"
visibility = "private"  # "private", "unlisted", or "public"
retry_limit = 3
category = "Entertainment"  # See CATEGORY_IDS in youtube.py
playlist_id = ""  # Optional: add videos to playlist
tags = ["reddit", "redditstories", "aita"]
description_template = ""  # Optional: default description
```

#### Step 6: Test Upload
```bash
python -c "
from uploads import UploadManager
from utils.settings import get_upload_settings

config = get_upload_settings()
manager = UploadManager(config)

job = manager.create_job(
    platform='youtube',
    video_path='test_video.mp4',
    title='Test Upload',
    description='Testing YouTube upload from VideoMaker2',
    tags=['test', 'automation'],
    visibility='private'
)

success = manager.upload_sync(job)
print(f'Upload {"succeeded" if success else "failed"}: {job.status.value}')
if job.platform_url:
    print(f'Video URL: {job.platform_url}')
"
```

**Notes**:
- Refresh token never expires (unless revoked)
- No maintenance needed - adapter auto-refreshes access tokens
- Quota: 10,000 units/day (≈50-100 uploads)
- Request quota increase at Google Cloud Console if needed

---

### Facebook Setup (Page Access Token)

**Prerequisites**:
- Facebook account
- Facebook Page (personal or business)
- Facebook App (optional for manual setup)

**Time Required**: 10 minutes

#### Step 1: Create or Select Facebook Page
1. Go to https://www.facebook.com/pages/create
2. Create a new page or use existing page
3. Note the Page ID (found in page settings or URL)

#### Step 2: Generate Access Token

**Method A: Automated (Recommended)**
1. Launch VideoMaker2 GUI
2. Go to **Uploads** tab
3. Find **Facebook** section
4. Click **"Connect / OAuth..."** button
5. Follow automated flow
6. Select your Facebook Page
7. Tokens automatically saved

**Method B: Manual via Graph API Explorer**
1. Go to https://developers.facebook.com/tools/explorer/
2. Select or create a Facebook App
3. Click **"Generate Access Token"**
4. Grant permissions:
   - `pages_manage_posts`
   - `pages_read_engagement`
5. Copy the user access token
6. Exchange for page access token:
   ```bash
   # Get your page ID first
   curl "https://graph.facebook.com/v18.0/me/accounts?access_token=USER_TOKEN"
   
   # Extract page token from response
   # Or get page token directly:
   curl "https://graph.facebook.com/v18.0/PAGE_ID?fields=access_token&access_token=USER_TOKEN"
   ```
7. Save tokens:
   ```bash
   echo "USER_TOKEN" > secrets/facebook_user_access_token.txt
   echo "PAGE_TOKEN" > secrets/facebook_access_token.txt
   ```

#### Step 3: Get Page ID
```bash
curl "https://graph.facebook.com/v18.0/me/accounts?access_token=USER_TOKEN"
```

Find your page in the response and copy the `id` field.

#### Step 4: Configure UploadConfig.toml
```toml
[uploads.facebook]
enabled = true
page_id = "YOUR_PAGE_ID"
access_token_path = "secrets/facebook_access_token.txt"
user_access_token_path = "secrets/facebook_user_access_token.txt"  # Optional but recommended
visibility = "EVERYONE"  # "EVERYONE", "ALL_FRIENDS", "FRIENDS_OF_FRIENDS", "SELF"
retry_limit = 3
tags = ["reddit", "stories", "viral"]
published = true  # false to save as draft
```

#### Step 5: Test Upload
```bash
python -c "
from uploads import UploadManager
from utils.settings import get_upload_settings

config = get_upload_settings()
manager = UploadManager(config)

job = manager.create_job(
    platform='facebook',
    video_path='test_video.mp4',
    title='Test Upload',
    description='Testing Facebook upload',
    tags=['test'],
    visibility='SELF'  # Private test
)

success = manager.upload_sync(job)
print(f'Upload {"succeeded" if success else "failed"}: {job.status.value}')
"
```

**Notes**:
- Page token expires after 60 days
- If user token is provided, adapter can auto-refresh page token
- Chunked upload supports large files (up to 10 GB)
- Video processing can take 5-15 minutes

---

## Debugging & Logs

Understanding logs is crucial for troubleshooting upload issues. VideoMaker2 provides comprehensive logging throughout the upload process.

### Log Locations

**GUI Mode**:
- **Logs Tab**: Real-time log viewer in the GUI
- Click **Logs** tab to see all system logs
- Filter by platform or log level

**File Logs** (if configured):
- Default location: `logs/videomaker2.log`
- Rotating logs: `logs/videomaker2.log.1`, `.2`, etc.
- Upload-specific: `logs/uploads.log`

**Terminal/Console**:
- Run with verbose logging:
  ```bash
  python GUInew_optimized.py --verbose
  # or
  python main.py --log-level DEBUG
  ```

### Enabling Debug Logging

#### Via Configuration
Edit `config.toml` or `UploadConfig.toml`:

```toml
[logging]
level = "DEBUG"  # Change from "INFO" to "DEBUG"
console_output = true
file_output = true
log_file = "logs/videomaker2.log"
```

#### Via Environment Variable
```bash
export LOG_LEVEL=DEBUG
python GUInew_optimized.py
```

#### Via Python Code
```python
import logging

# Enable debug logging for uploads module
logging.getLogger('uploads').setLevel(logging.DEBUG)

# Enable debug logging for all modules
logging.basicConfig(level=logging.DEBUG)
```

### Understanding Log Messages

#### Upload Lifecycle Logs

**1. Job Creation**
```
INFO [UploadManager] Job created: abc-123-xyz for platform=tiktok
INFO [UploadManager] Job abc-123-xyz queued (queue_size=1)
```
✅ Job successfully created and added to queue.

**2. Authentication**
```
INFO [TikTokAdapter] === ADAPTER UPLOAD_WITH_RETRY START ===
INFO [TikTokAdapter] Job: abc-123-xyz on tiktok
INFO [TikTokAdapter] Authentication needed for job abc-123-xyz
INFO [TikTokAdapter] TikTok session ID loaded from secrets/tiktok_session.txt
INFO [TikTokAdapter] Authentication successful
```
✅ Adapter authenticated with platform.

**3. Upload Start**
```
INFO [TikTokAdapter] Attempting upload for job abc-123-xyz
INFO [TikTokAdapter] File validated: /path/to/video.mp4 (25.3 MB)
INFO [TikTokAdapter] Upload started for job abc-123-xyz
```
✅ Upload began, file is valid.

**4. Upload Progress**
```
DEBUG [TikTokAdapter] Upload progress: 25% (6.3 MB / 25.3 MB)
DEBUG [TikTokAdapter] Upload progress: 50% (12.6 MB / 25.3 MB)
DEBUG [TikTokAdapter] Upload progress: 75% (18.9 MB / 25.3 MB)
DEBUG [TikTokAdapter] Upload progress: 100% (25.3 MB / 25.3 MB)
```
✅ Upload progressing normally.

**5. Platform Processing**
```
INFO [TikTokAdapter] Upload complete, processing...
INFO [TikTokAdapter] Video uploaded successfully, awaiting TikTok processing
```
✅ Upload finished, platform is processing video.

**6. Completion**
```
INFO [TikTokAdapter] Upload successful for job abc-123-xyz: {'platform_id': '...', 'platform_url': '...'}
INFO [UploadManager] Job abc-123-xyz completed successfully
```
✅ Upload completed and saved to history.

#### Error Logs

**Authentication Errors**
```
ERROR [TikTokAdapter] TikTok authentication failed: Session ID not found
ERROR [InstagramAdapter] Instagram authentication failed: Invalid OAuth access token
```
❌ **Fix**: Re-generate credentials (see [Authentication Deep Dive](#authentication-deep-dive))

**Network Errors**
```
WARNING [YouTubeAdapter] Retryable network error for job abc-123-xyz: Connection timeout
INFO [YouTubeAdapter] Retrying job abc-123-xyz after 2s (attempt 2)
```
⚠️ **Fix**: Check internet connection, wait for retry

**Quota Errors**
```
ERROR [YouTubeAdapter] Quota exceeded for job abc-123-xyz: YouTube API quota exceeded. Try again tomorrow.
```
❌ **Fix**: Wait for quota reset or request increase

**Validation Errors**
```
ERROR [InstagramAdapter] ValidationError: Video file too large: 2147483648 bytes. Maximum: 1073741824 bytes
ERROR [TikTokAdapter] ValidationError: Invalid visibility: superпублic. Must be public, friends, or private
```
❌ **Fix**: Correct the input (file size, parameter value)

**Platform Errors**
```
ERROR [FacebookAdapter] PlatformError: Facebook API error: Upload session expired (code: 200, type: OAuthException)
```
❌ **Fix**: Retry upload, check platform status

### Common Log Patterns

#### Success Pattern
```
INFO  Job created
INFO  Job queued
INFO  Authentication needed
INFO  Authentication successful
INFO  Attempting upload
INFO  Upload started
DEBUG Upload progress: 25%
DEBUG Upload progress: 50%
DEBUG Upload progress: 75%
DEBUG Upload progress: 100%
INFO  Upload complete, processing
INFO  Upload successful
INFO  Job completed
```

#### Retry Pattern
```
INFO  Attempting upload
ERROR Retryable network error: Connection timeout
INFO  Retrying after 1s (attempt 1)
INFO  Attempting upload
ERROR Retryable network error: Connection timeout
INFO  Retrying after 2s (attempt 2)
INFO  Attempting upload
INFO  Upload successful
```

#### Failure Pattern
```
INFO  Attempting upload
ERROR TikTok authentication failed: Session ID not found
ERROR Job abc-123-xyz failed with: AuthenticationError
ERROR Job saved to history with status: FAILED
```

### Checking Upload History

Upload history is saved to `upload_history.json`:

```bash
# View recent uploads
tail -n 50 upload_history.json | jq .

# Count uploads by platform
jq -r '.platform' upload_history.json | sort | uniq -c

# Find failed uploads
jq 'select(.status == "FAILED")' upload_history.json

# Find uploads by date
jq 'select(.created_at >= "2024-01-01")' upload_history.json
```

### Debugging Tips

1. **Always check logs first**: 90% of issues are explained in logs
2. **Look for ERROR and WARNING**: Start with these log levels
3. **Follow the job_id**: Track a specific upload through its entire lifecycle
4. **Check timestamps**: Identify if upload hangs or times out
5. **Compare successful vs failed**: Look at log differences between working and broken uploads
6. **Test with small video first**: Isolate network/file issues
7. **Enable DEBUG logging**: Get detailed request/response information

### Advanced Debugging

#### Capture API Requests
```python
import logging
import http.client as http_client

# Enable HTTP debug logging
http_client.HTTPConnection.debuglevel = 1

# Enable requests library debug logging
logging.getLogger("urllib3").setLevel(logging.DEBUG)
logging.getLogger("requests").setLevel(logging.DEBUG)
```

This logs all HTTP requests and responses, useful for debugging API issues.

#### Manual Adapter Testing
```python
from uploads import TikTokAdapter
import logging

# Enable debug logging
logging.basicConfig(level=logging.DEBUG)

# Create adapter
config = {
    "session_id_path": "secrets/tiktok_session.txt",
    "visibility": "public"
}

adapter = TikTokAdapter(config, event_callback=lambda e: print(f"Event: {e.event_type}"))

# Test authentication
try:
    adapter.authenticate()
    print("✅ Authentication successful")
except Exception as e:
    print(f"❌ Authentication failed: {e}")

# Test upload
from uploads.models import UploadJob

job = UploadJob(
    job_id="test-123",
    platform="tiktok",
    video_path="test_video.mp4",
    title="Test",
    description="Test upload",
    visibility="private"
)

try:
    result = adapter.upload(job)
    print(f"✅ Upload successful: {result}")
except Exception as e:
    print(f"❌ Upload failed: {e}")
```

---

## FAQ

### General Questions

#### Q: Why does TikTok need session ID instead of OAuth?
**A**: TikTok's official OAuth API is primarily designed for TikTok for Business (advertising) and is not available in all regions. For content creator uploads, session-based authentication using browser cookies is more reliable and accessible. Session IDs are long-lived (months) and don't require complex app registration or ongoing OAuth maintenance.

#### Q: How often do I need to re-extract my TikTok session?
**A**: Typically every 3-6 months, but this varies based on:
- **Account activity**: Frequent logins/logouts may shorten session life
- **IP changes**: VPN usage or traveling may trigger re-authentication
- **Security checks**: TikTok may periodically invalidate sessions
- **Password changes**: Always requires re-extraction

**Best practice**: Extract a new session when you get authentication errors, not on a fixed schedule.

#### Q: Can I use Instagram personal accounts?
**A**: No. Instagram's Graph API only allows programmatic posting from Business or Creator accounts. Personal accounts don't have access to the required API endpoints. You must convert your account to Business type (free) and link it to a Facebook Page.

**Conversion steps**:
1. Instagram app → Settings → Account
2. Switch to Professional Account → Business
3. Link to Facebook Page (create one if needed)
4. Generate access token with Business account

#### Q: Do credentials auto-renew?
**A**: Depends on the platform:

| Platform | Auto-Renew | Details |
|----------|------------|---------|
| **YouTube** | ✅ Yes | Refresh tokens are persistent, access tokens auto-renew every hour |
| **Facebook** | ⚠️ Partial | If user token is provided, page token can auto-renew. Otherwise manual refresh needed after 60 days |
| **Instagram** | ⚠️ Partial | Adapter attempts refresh on expiration, but may fail. Manual regeneration recommended |
| **TikTok** | ❌ No | Sessions must be manually re-extracted when expired |

**Recommendation**: Set calendar reminders to check tokens every 30-45 days for non-auto-renewing platforms.

#### Q: What if my upload gets stuck?
**A**: Follow this troubleshooting sequence:

1. **Check status**: Look at job status in GUI or logs
   - If AUTHENTICATING: Wait or check credentials
   - If UPLOADING: Check progress percentage - may be slow network
   - If PROCESSING: Platform is processing - can take 5-15 minutes

2. **Check logs**: Look for last log message
   - ERROR messages indicate failure reason
   - WARNING messages indicate retry in progress
   - No recent logs may indicate timeout

3. **Use Cancel button**: In GUI, click "Cancel" to stop the upload
   - Job status changes to CANCELLED
   - Worker releases and picks up next job

4. **Retry manually**: Create a new job for the same video
   - Check if issue persists
   - Try a different platform to isolate problem

5. **Restart workers**: If jobs aren't processing
   ```python
   manager.stop_workers()
   manager.start_workers(num_workers=2)
   ```

#### Q: Why are some platforms slower than others?
**A**: Upload and processing times vary by platform:

| Platform | Upload Speed | Processing Time | Why |
|----------|--------------|-----------------|-----|
| **YouTube** | Fast (5-15 min) | Fast (1-5 min) | Resumable upload, robust infrastructure |
| **Facebook** | Medium (10-20 min) | Medium (5-15 min) | Chunked upload, large infrastructure |
| **Instagram** | Slow (15-30 min) | Medium (5-10 min) | Two-phase upload, single-chunk transfer |
| **TikTok** | Medium (10-25 min) | Slow (varies) | No resumable upload, heavy processing |

**Factors affecting speed**:
- Video file size and codec
- Internet upload speed
- Platform server load
- Video processing complexity (resolution, effects)

---

### Authentication Questions

#### Q: My YouTube token says "OAuth requires manual authorization" - what does this mean?
**A**: This means you haven't completed the OAuth flow to generate a refresh token yet. You need to:
1. Set up Google Cloud project and OAuth credentials (see [YouTube Setup](#youtube-setup-oauth2))
2. Run the OAuth flow once (via GUI or manually)
3. Grant permissions when prompted
4. Refresh token is saved automatically
5. Never need to re-authenticate (unless token is revoked)

This is a **one-time setup** process.

#### Q: How do I know if my token is expired?
**A**: Check for these signs:

**TikTok**:
- Upload fails with "401 Unauthorized"
- Error message: "TikTok authentication expired"
- Manual test fails:
  ```bash
  curl -H "Cookie: sessionid=YOUR_SESSION" https://www.tiktok.com/api/user/detail/
  # Returns 401 or redirect to login
  ```

**Instagram/Facebook**:
- Upload fails with "190 Invalid OAuth access token"
- Error message: "Instagram authentication expired"
- Debug token endpoint shows expired:
  ```bash
  curl "https://graph.facebook.com/v18.0/debug_token?input_token=YOUR_TOKEN&access_token=YOUR_TOKEN"
  # Returns "error" or "is_valid": false
  ```

**YouTube**:
- Rarely expires (refresh token is persistent)
- If it fails: "Invalid refresh token" or "Token has been expired or revoked"
- Usually caused by revoking app access in Google Account settings

#### Q: Can I use the same credentials on multiple machines?
**A**: Yes, but with caution:

✅ **Safe**:
- Copy `secrets/` directory to other machines
- Use the same credentials for the same account
- Ensure files have proper permissions (`chmod 600`)

⚠️ **Risks**:
- **TikTok**: Multiple machines using same session may trigger security checks
- **YouTube**: No issues, refresh token works anywhere
- **Instagram/Facebook**: No issues, but rate limits are per-account
- **Recommendation**: Use different accounts for different machines if possible

❌ **Don't**:
- Commit `secrets/` to version control
- Share credentials publicly
- Use production credentials for testing

---

### Upload Configuration Questions

#### Q: What's the best video format for each platform?
**A**: Recommended formats for maximum compatibility:

**All Platforms (Universal)**:
```bash
ffmpeg -i input.mp4 -c:v libx264 -preset medium -crf 23 \
       -vf "scale=1080:1920:force_original_aspect_ratio=decrease" \
       -c:a aac -b:a 192k -ar 44100 -movflags +faststart output.mp4
```

**YouTube (High Quality)**:
```bash
ffmpeg -i input.mp4 -c:v libx264 -preset slow -crf 18 \
       -c:a aac -b:a 256k -movflags +faststart output.mp4
```

**Instagram/TikTok (Strict Requirements)**:
```bash
ffmpeg -i input.mp4 -c:v libx264 -preset medium -crf 23 \
       -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30" \
       -c:a aac -b:a 192k -ar 44100 -t 89 output.mp4
```
(Note: `-t 89` limits to 89 seconds for Instagram's 90-second limit)

**Key Parameters**:
- **Codec**: H.264 (libx264) for video, AAC for audio
- **Resolution**: 1080x1920 (vertical) or 1920x1080 (horizontal)
- **Frame Rate**: 30 fps (safe for all platforms)
- **Audio**: 192k AAC, 44.1kHz sample rate
- **CRF**: 18-23 (lower = higher quality)

#### Q: Can I schedule uploads for later?
**A**: Currently, VideoMaker2 doesn't have built-in scheduling, but you can:

**Option 1: Cron Job (Linux/Mac)**
```bash
# Edit crontab
crontab -e

# Add upload at 2 AM daily
0 2 * * * cd /path/to/videomaker2 && python upload_script.py
```

**Option 2: Task Scheduler (Windows)**
1. Open Task Scheduler
2. Create Basic Task
3. Set trigger (daily, time)
4. Action: Start a program → `python.exe upload_script.py`

**Option 3: Python Script**
```python
import schedule
import time
from uploads import UploadManager

def upload_job():
    manager = UploadManager(config)
    # Create and upload job
    ...

schedule.every().day.at("02:00").do(upload_job)

while True:
    schedule.run_pending()
    time.sleep(60)
```

**Future Enhancement**: Native scheduling support is planned (see [Upload Package README](../uploads/README.md#future-enhancements)).

#### Q: How do I upload to multiple platforms at once?
**A**: Use the manager to queue jobs for multiple platforms:

```python
from uploads import UploadManager
from utils.settings import get_upload_settings

config = get_upload_settings()
manager = UploadManager(config)

video_path = "my_video.mp4"
title = "My Awesome Video"
description = "Check out this cool video!"
tags = ["reddit", "stories", "viral"]

# Create jobs for all platforms
platforms = ["youtube", "tiktok", "instagram", "facebook"]
jobs = []

for platform in platforms:
    if config[platform].get("enabled", False):
        job = manager.create_job(
            platform=platform,
            video_path=video_path,
            title=title,
            description=description,
            tags=tags,
            visibility="public"
        )
        jobs.append(job)
        manager.queue_job(job)

# Start workers (concurrent uploads)
manager.start_workers(num_workers=4)  # 4 platforms in parallel

# Wait for completion
import time
while any(job.status.value in ["PENDING", "UPLOADING", "PROCESSING"] for job in jobs):
    time.sleep(5)

manager.stop_workers()

# Check results
for job in jobs:
    if job.status.value == "COMPLETED":
        print(f"✅ {job.platform}: {job.platform_url}")
    else:
        print(f"❌ {job.platform}: {job.error_message}")
```

---

### Troubleshooting Questions

#### Q: "File not found" error but the file exists - why?
**A**: Common causes:

1. **Relative vs Absolute Paths**:
   ```python
   # ❌ Wrong - relative path may not work
   video_path = "videos/my_video.mp4"
   
   # ✅ Correct - absolute path
   import os
   video_path = os.path.abspath("videos/my_video.mp4")
   ```

2. **File Permissions**:
   ```bash
   # Check permissions
   ls -l my_video.mp4
   
   # Fix permissions
   chmod 644 my_video.mp4
   ```

3. **File in Use**:
   - Close video in editor/player before uploading
   - Wait for video rendering to complete

4. **Special Characters**:
   - Avoid spaces, quotes, or special chars in filename
   - Rename to simple alphanumeric names

#### Q: Upload works on WiFi but not mobile hotspot - why?
**A**: Possible causes:

1. **Firewall/Carrier Restrictions**:
   - Some carriers block certain ports or APIs
   - Try different APN settings or VPN

2. **Upload Speed**:
   - Mobile hotspots have slower upload speeds
   - Large videos may timeout
   - Solution: Compress video or use smaller test file

3. **Data Limits**:
   - Hotspot may throttle after data limit
   - Check carrier plan limits

4. **NAT/Port Forwarding**:
   - Mobile NAT may interfere with API callbacks
   - Usually not an issue for uploads, but can affect OAuth

**Test command**:
```bash
# Test upload speed
curl -T test_video.mp4 https://httpbin.org/post

# Test API connectivity
curl https://www.youtube.com/api/
curl https://graph.facebook.com/
curl https://open-api.tiktok.com/
```

#### Q: "Quota exceeded" - how long until I can upload again?
**A**: Reset times vary by platform:

| Platform | Quota Limit | Reset Period | How to Check |
|----------|-------------|--------------|--------------|
| **YouTube** | 10,000 units/day | Midnight Pacific Time | Google Cloud Console → APIs → YouTube Data API → Quotas |
| **Facebook** | 200 calls/hour/user | Rolling 1 hour | Error response includes `x-fb-rl-used` header |
| **Instagram** | 200 calls/hour/user | Rolling 1 hour | Same as Facebook (uses Graph API) |
| **TikTok** | Varies by account | 24 hours (estimated) | Not documented; wait and retry |

**Tips to avoid quota issues**:
- Upload during off-peak hours
- Batch uploads instead of constant small batches
- Request quota increase from platform (YouTube allows this)
- Use multiple accounts if allowed by platform ToS
- Implement rate limiting in code

---

### Advanced Questions

#### Q: Can I modify upload metadata after upload?
**A**: Partially, depends on platform:

| Platform | Title | Description | Tags | Visibility | Thumbnail |
|----------|-------|-------------|------|------------|-----------|
| **YouTube** | ✅ Yes | ✅ Yes | ✅ Yes | ✅ Yes | ✅ Yes |
| **Facebook** | ✅ Yes | ✅ Yes | ⚠️ Limited | ✅ Yes | ⚠️ Limited |
| **Instagram** | ❌ No* | ✅ Yes | ✅ Yes (via caption) | ❌ No | ❌ No |
| **TikTok** | ❌ No | ✅ Yes (caption) | ✅ Yes | ❌ No | ❌ No |

*Instagram doesn't have separate title; caption is the description.

**How to edit**:
- **YouTube**: Use YouTube Data API `videos.update()` method
- **Facebook**: Use Graph API `/{video_id}` POST with new metadata
- **Instagram**: Use Graph API `/{media_id}` POST (limited fields)
- **TikTok**: Must edit via TikTok app (no API for editing)

#### Q: How do I implement rate limiting to avoid quota issues?
**A**: Add rate limiting to the upload manager:

```python
import time
from collections import defaultdict

class RateLimitedUploadManager(UploadManager):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.upload_times = defaultdict(list)  # platform -> [timestamps]
        self.rate_limits = {
            "youtube": {"max": 50, "period": 86400},  # 50 per day
            "facebook": {"max": 200, "period": 3600},  # 200 per hour
            "instagram": {"max": 200, "period": 3600},  # 200 per hour
            "tiktok": {"max": 20, "period": 3600},  # Conservative limit
        }
    
    def _can_upload(self, platform: str) -> bool:
        """Check if platform is within rate limits."""
        now = time.time()
        limit = self.rate_limits.get(platform)
        if not limit:
            return True
        
        # Remove old timestamps
        cutoff = now - limit["period"]
        self.upload_times[platform] = [
            t for t in self.upload_times[platform] if t > cutoff
        ]
        
        # Check if under limit
        return len(self.upload_times[platform]) < limit["max"]
    
    def _record_upload(self, platform: str):
        """Record upload timestamp."""
        self.upload_times[platform].append(time.time())
    
    def upload_sync(self, job):
        """Override to add rate limiting."""
        if not self._can_upload(job.platform):
            self.logger.warning(f"Rate limit reached for {job.platform}, waiting...")
            time.sleep(60)  # Wait 1 minute and try again
            return self.upload_sync(job)
        
        result = super().upload_sync(job)
        if result:  # Only count successful uploads
            self._record_upload(job.platform)
        return result
```

#### Q: How can I monitor upload success rates?
**A**: Query the upload history:

```python
import json
from collections import defaultdict
from datetime import datetime, timedelta

def get_upload_statistics(history_path="upload_history.json", days=7):
    """Analyze upload history for statistics."""
    stats = defaultdict(lambda: {"total": 0, "completed": 0, "failed": 0})
    
    cutoff = datetime.now() - timedelta(days=days)
    
    with open(history_path, "r") as f:
        for line in f:
            entry = json.loads(line)
            created_at = datetime.fromisoformat(entry["created_at"])
            
            if created_at < cutoff:
                continue
            
            platform = entry["platform"]
            status = entry["status"]
            
            stats[platform]["total"] += 1
            if status == "COMPLETED":
                stats[platform]["completed"] += 1
            elif status == "FAILED":
                stats[platform]["failed"] += 1
    
    # Calculate success rates
    for platform, data in stats.items():
        if data["total"] > 0:
            data["success_rate"] = (data["completed"] / data["total"]) * 100
    
    return dict(stats)

# Usage
stats = get_upload_statistics(days=7)
for platform, data in stats.items():
    print(f"{platform}:")
    print(f"  Total: {data['total']}")
    print(f"  Completed: {data['completed']}")
    print(f"  Failed: {data['failed']}")
    print(f"  Success Rate: {data['success_rate']:.1f}%")
```

---

## Additional Resources

### Documentation Links
- [Upload Package README](../uploads/README.md) - Architecture and API reference
- [Credential Automation Guide](CREDENTIAL_AUTOMATION.md) - Automated credential setup
- [TikTok Credential Flow](TIKTOK_CREDENTIAL_FLOW.md) - Detailed TikTok setup guide
- [Testing Upload Features](TESTING_UPLOAD_FEATURES.md) - Testing guidelines

### External Resources
- [YouTube Data API Documentation](https://developers.google.com/youtube/v3)
- [Facebook Graph API Documentation](https://developers.facebook.com/docs/graph-api)
- [Instagram Graph API Documentation](https://developers.facebook.com/docs/instagram-api)
- [TikTok for Business API](https://developers.tiktok.com/)

### Support
- GitHub Issues: Report bugs or request features
- Community Discord: Get help from other users
- Stack Overflow: Tag questions with `videomaker2`

---

## Conclusion

You now have a comprehensive understanding of how uploads work in VideoMaker2, including:

✅ Upload system architecture and lifecycle  
✅ Platform-specific differences and requirements  
✅ Authentication setup for all platforms  
✅ Troubleshooting common issues  
✅ Step-by-step setup guides  
✅ Debugging techniques and log analysis  
✅ FAQ covering advanced topics  

**Key Takeaways**:
1. **TikTok** uses session IDs (long-lived, manual extraction)
2. **Instagram** requires Business accounts (OAuth with 60-day tokens)
3. **YouTube** uses OAuth2 refresh tokens (persistent, auto-renewing)
4. **Facebook** uses page access tokens (60-day, auto-renewable with user token)
5. **Authentication is the #1 cause of failures** - always check credentials first
6. **Logs are your best friend** - enable debug logging for troubleshooting
7. **Platform limits vary** - understand quotas and file requirements

**Next Steps**:
- Set up credentials for your desired platforms (see [Step-by-Step Setup Guide](#step-by-step-setup-guide))
- Test with a small video file first
- Monitor logs for any issues
- Review FAQ if you encounter problems

Happy uploading! 🚀
