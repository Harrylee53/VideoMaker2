# YouTube OAuth Scope Validation Debugging

## Overview

The YouTube OAuth flow now includes comprehensive logging to help debug scope validation issues. This document explains how to interpret the logs and troubleshoot scope-related problems.

## Enhanced Logging

When the OAuth flow exchanges the authorization code for tokens, it now logs:

1. **Full token response** (with sensitive fields redacted for security)
2. **Required scopes** that the application expects
3. **Received scope field** from Google's token response
4. **Parsed scopes** as a list
5. **Individual scope checks** for each required scope
6. **Validation result** (PASSED or FAILED)

## Log Output Example

### Successful Validation

```
INFO - Token exchange: Full token response (sensitive fields redacted): {
  "refresh_token": "***REDACTED***",
  "access_token": "***REDACTED***",
  "expires_in": 3600,
  "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
}
INFO - Scope validation: Required scopes: https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly
INFO - Scope validation: Received scope field from Google: 'https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly'
INFO - Scope validation: Parsed scopes from response: ['https://www.googleapis.com/auth/youtube.upload', 'https://www.googleapis.com/auth/youtube.readonly']
INFO - Scope validation: Required scopes list: ['https://www.googleapis.com/auth/youtube.upload', 'https://www.googleapis.com/auth/youtube.readonly']
DEBUG - Scope validation: Required scope 'https://www.googleapis.com/auth/youtube.upload' found in response
DEBUG - Scope validation: Required scope 'https://www.googleapis.com/auth/youtube.readonly' found in response
INFO - Scope validation: PASSED - All required scopes present
```

### Failed Validation (Missing Scope)

```
INFO - Token exchange: Full token response (sensitive fields redacted): {
  "refresh_token": "***REDACTED***",
  "access_token": "***REDACTED***",
  "expires_in": 3600,
  "scope": "https://www.googleapis.com/auth/youtube.readonly"
}
INFO - Scope validation: Required scopes: https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly
INFO - Scope validation: Received scope field from Google: 'https://www.googleapis.com/auth/youtube.readonly'
INFO - Scope validation: Parsed scopes from response: ['https://www.googleapis.com/auth/youtube.readonly']
INFO - Scope validation: Required scopes list: ['https://www.googleapis.com/auth/youtube.upload', 'https://www.googleapis.com/auth/youtube.readonly']
WARNING - Scope validation: Required scope 'https://www.googleapis.com/auth/youtube.upload' NOT found in response
ERROR - Scope validation: FAILED - Missing required scope: https://www.googleapis.com/auth/youtube.upload
ERROR - Scope validation: Expected scopes: ['https://www.googleapis.com/auth/youtube.upload', 'https://www.googleapis.com/auth/youtube.readonly']
ERROR - Scope validation: Received scopes: ['https://www.googleapis.com/auth/youtube.readonly']
```

### Missing Scope Field

```
INFO - Token exchange: Full token response (sensitive fields redacted): {
  "refresh_token": "***REDACTED***",
  "access_token": "***REDACTED***",
  "expires_in": 3600
}
INFO - Scope validation: Required scopes: https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly
WARNING - Scope validation: 'scope' field not present in token response
WARNING - Scope validation: This is unexpected - Google should return the granted scopes
INFO - Scope validation: Available fields in response: ['refresh_token', 'access_token', 'expires_in']
```

## Troubleshooting

### Problem: "Missing required scope" error

**Possible Causes:**

1. **Scopes not configured in Google Cloud Console**
   - Go to Google Cloud Console → APIs & Services → OAuth consent screen
   - Add both required scopes:
     - `https://www.googleapis.com/auth/youtube.upload`
     - `https://www.googleapis.com/auth/youtube.readonly`

2. **User denied scope during authorization**
   - During OAuth, Google shows which permissions you're granting
   - If you uncheck any scopes, the token won't include them
   - Check the logs to see which scopes Google actually granted

3. **Cached authorization with old scopes**
   - Google may use cached authorization if you've already authorized the app
   - The OAuth URL includes `prompt=consent` to force re-authorization
   - Try revoking access in Google account settings and re-authorizing

4. **Wrong OAuth client configuration**
   - Ensure the OAuth client in Google Cloud Console has the correct scopes
   - Some client types (like TV & Limited Input) may have scope restrictions

### Problem: Scope field not present in token response

This is unusual and suggests a problem with the OAuth configuration or the token endpoint response.

**Possible Causes:**

1. **Incorrect token endpoint URL**
   - Check that `token_url` is `https://oauth2.googleapis.com/token`

2. **Using wrong grant type**
   - Should be `authorization_code` for initial token exchange

3. **Google API behavior change**
   - This could indicate a change in Google's OAuth2 implementation
   - Check Google's OAuth2 documentation for updates

## Testing Scope Validation

You can test the scope validation logic without a full OAuth flow using the test script:

```bash
python test_scope_validation.py
```

This runs unit tests that verify:
- ✅ Validation passes with both scopes present
- ✅ Validation fails when upload scope is missing
- ✅ Validation fails when readonly scope is missing
- ✅ Validation handles missing scope field gracefully
- ✅ Validation works regardless of scope order

## Implementation Details

### Scope Format

Google returns scopes as a **space-separated string** in the `scope` field of the token response:

```json
{
  "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
}
```

The validation logic:
1. Splits the received scope string on spaces: `.split()`
2. Splits the required scope string on spaces: `.split()`
3. Checks that each required scope is in the received scopes list
4. Order doesn't matter - validation checks membership, not order

### Code Location

Scope validation is in `uploads/credential_flows.py`:
- Method: `YouTubeOAuthFlow._exchange_code_for_tokens()`
- Lines: ~456-489

### Error Handling

If validation fails:
- Logs detailed error messages showing expected vs received scopes
- Raises `RuntimeError` with clear message listing missing scopes
- Error message format: `"Missing required scope: <scope1> <scope2>"`

## Required Scopes

The YouTube OAuth flow requires **both** of these scopes:

1. **`https://www.googleapis.com/auth/youtube.upload`**
   - Permission to upload videos to YouTube
   - Required for video uploads

2. **`https://www.googleapis.com/auth/youtube.readonly`**
   - Permission to read channel information
   - Required to fetch channel ID and title for metadata

## Enabling Debug Logging

To see detailed scope validation logs, set the logging level to DEBUG:

```python
import logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

Or from command line:

```bash
export LOG_LEVEL=DEBUG
python your_script.py
```

## Security Note

The logging implementation **redacts sensitive fields** from the token response:
- `access_token` → `***REDACTED***`
- `refresh_token` → `***REDACTED***`

This ensures tokens are not exposed in logs while still providing debugging information.
