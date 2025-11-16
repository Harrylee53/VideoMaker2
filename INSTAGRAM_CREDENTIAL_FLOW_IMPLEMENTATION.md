# Instagram Credential Flow Implementation

This document describes the implementation of automated Instagram credential retrieval that leverages existing Facebook credentials.

## Overview

The Instagram credential flow is designed to work seamlessly with existing Facebook credentials by:
1. Reading Facebook app credentials and page tokens from files
2. Using Facebook Graph API to fetch connected Instagram business accounts
3. Exchanging page tokens for long-lived Instagram tokens
4. Validating tokens with Instagram API
5. Persisting credentials to secure storage with atomic writes

## Architecture

### Core Components

#### InstagramCredentialFlow Class

Located in `uploads/credential_flows.py`, this class inherits from `CredentialFlow` and implements:

- **prepare()**: Validates configuration and creates required directories
- **run()**: Executes the credential retrieval flow via Graph API
- **persist()**: Saves credentials securely and updates configuration
- **Helper methods**:
  - `_read_secret_file()`: Reads Facebook secrets from files
  - `_fetch_instagram_account()`: Fetches Instagram account via Graph API
  - `_exchange_for_long_lived_instagram_token()`: Exchanges for long-lived token
  - `_validate_instagram_token()`: Validates token with Instagram API

### Prerequisites

Before running Instagram credential automation:

1. **Facebook Automation Must Be Completed**:
   - Facebook `app_id` must be configured
   - Facebook `app_secret` must be stored in `secrets/facebook_app_secret.txt`
   - Facebook `page_id` must be configured
   - Facebook page access token must be stored in `secrets/facebook_access_token.txt`

2. **Instagram Business Account Connection**:
   - An Instagram business account must be connected to the Facebook page
   - Required Graph API permissions: `instagram_basic`, `instagram_content_publish`, `pages_read_engagement`

### Flow Execution

#### Step 1: Preparation
```python
flow = InstagramCredentialFlow(config)
success = flow.prepare()
```

- Creates `secrets/` directory if needed
- Validates `auth_token_path` directory exists
- Sets up file paths for token storage

#### Step 2: Credential Retrieval
```python
credentials = flow.run(page, context)
```

- Loads Facebook configuration from ConfigManager
- Reads Facebook `app_secret` and `page_access_token` from files
- Calls Graph API: `/{page_id}?fields=connected_instagram_account{id,username}`
- Validates Instagram account connection
- Exchanges page token for long-lived Instagram token
- Validates token works with Instagram API
- Returns credentials dictionary

#### Step 3: Persistence
```python
config_updates = flow.persist(credentials)
```

- Saves Instagram auth token to `secrets/instagram_auth_token.txt`
- Updates configuration with:
  - `business_account_id`: Instagram business account ID
  - `username`: Instagram username
  - `auth_token_path`: Path to token file
  - `auth_token_updated_at`: ISO timestamp of token update
  - `enabled`: Set to `true`
  - `password`: Cleared for security

## Configuration

### Template Updates (UploadConfig.toml)

Added new fields to the Instagram section:

```toml
[instagram]
# Instagram upload settings
enabled = false
# Credential storage
business_account_id = ""
username = ""
password = ""
auth_token_path = "secrets/instagram_auth_token.txt"
auth_token_updated_at = ""
# Output and visibility settings
output_profile = "instagram_1080x1350"
visibility = "public"
schedule_offset_minutes = 0
schedule_datetime = ""
retry_limit = 3
# Instagram-specific settings
caption_hashtags = ["reddit", "stories", "redditstories"]
use_stories = false
carousel_enabled = false
enable_comments = true
enable_likes = true
```

### Validation Rules

Added validation rules in `config/validation.py`:

- `instagram.business_account_id`: Optional string field
- `instagram.auth_token_updated_at`: Optional ISO timestamp field

### Settings Defaults

Updated `utils/settings.py` to include new fields in `get_upload_settings()`:

```python
"instagram": {
    "enabled": False,
    "business_account_id": "",
    "username": "",
    "password": "",
    "auth_token_path": "secrets/instagram_auth_token.txt",
    "auth_token_updated_at": "",
    # ... other settings
}
```

## API Integration

### Graph API Endpoints

1. **Fetch Instagram Account**:
   ```
   GET https://graph.facebook.com/v18.0/{page_id}
   ?fields=connected_instagram_account{id,username}
   &access_token={page_token}
   ```

2. **Exchange for Long-Lived Token**:
   ```
   GET https://graph.instagram.com/access_token
   ?grant_type=ig_exchange_token
   &client_secret={app_secret}
   &access_token={page_token}
   ```

3. **Validate Instagram Token**:
   ```
   GET https://graph.facebook.com/v18.0/{business_account_id}
   ?fields=id,username
   &access_token={instagram_token}
   ```

## Error Handling

The flow handles various error scenarios:

1. **Missing Facebook Configuration**:
   - Error: "Facebook configuration not found. Please complete Facebook credential automation first."
   - Category: `validation`

2. **Missing Facebook Credentials**:
   - Error: "Facebook app_id not configured. Complete Facebook automation first."
   - Category: `validation`

3. **No Instagram Account Connected**:
   - Error: "No Instagram business account connected to this Facebook page."
   - Category: `platform`

4. **Token Validation Failure**:
   - Error: "Instagram token validation failed. Check permissions."
   - Category: `authentication`

5. **Graph API Failures**:
   - Error: "Failed to fetch Instagram account from Facebook page: {error}"
   - Category: `network`

## Testing

### Test Coverage

Located in `tests/uploads/test_credential_flows.py::TestInstagramCredentialFlow`:

1. **Initialization Tests**:
   - Flow initialization with correct parameters
   - API version and URL configuration

2. **Preparation Tests**:
   - Successful preparation with directory creation
   - Handling directory creation failures

3. **Instagram Account Fetching**:
   - Successful account fetch from Facebook page
   - Handling when no Instagram account is connected
   - Graph API error handling

4. **Token Validation**:
   - Successful token validation
   - Validation failure handling

5. **Token Exchange**:
   - Successful exchange for long-lived token
   - Fallback to page token on exchange failure

6. **Persistence Tests**:
   - Successful credential persistence
   - Missing business_account_id error
   - Missing auth_token error
   - Write failure handling

7. **Secret File Reading**:
   - Reading existing files
   - Handling non-existent files

8. **Integration Tests**:
   - Complete flow with Facebook credentials
   - Missing Facebook configuration
   - No Instagram account connected

### Running Tests

```bash
# Run all Instagram credential flow tests
pytest tests/uploads/test_credential_flows.py::TestInstagramCredentialFlow -xvs

# Run specific test
pytest tests/uploads/test_credential_flows.py::TestInstagramCredentialFlow::test_run_success_with_facebook_credentials -xvs
```

## Usage Example

```python
from uploads import InstagramCredentialFlow, CredentialAutomationManager

# Get automation manager
manager = CredentialAutomationManager.get_instance()

# Create Instagram flow with config
config = {
    "auth_token_path": "secrets/instagram_auth_token.txt"
}
flow = InstagramCredentialFlow(config)

# Run flow (requires Facebook credentials to be set up)
flow_id = manager.run_flow(flow, headless=False)

# Check result
result = manager.get_flow_result(flow_id)
if result.success:
    print(f"Instagram account: {result.credentials['username']}")
    print(f"Business ID: {result.credentials['business_account_id']}")
    print(f"Token saved to: {result.secret_files}")
else:
    print(f"Error: {result.error_message}")
```

## Security Considerations

1. **Token Storage**:
   - Instagram auth tokens stored in `secrets/` directory
   - Files excluded from version control via `.gitignore`
   - Atomic writes prevent partial file corruption

2. **Password Handling**:
   - Plain text passwords cleared from config after authentication
   - Use token-based authentication instead

3. **Token Lifecycle**:
   - Long-lived tokens valid for 60 days
   - `auth_token_updated_at` tracks token age
   - Automatic token refresh can be implemented based on timestamp

4. **Permissions**:
   - Required scopes: `instagram_basic`, `instagram_content_publish`, `pages_read_engagement`
   - Validates token has necessary permissions before use

## Integration with Upload Workflow

The Instagram credential flow integrates seamlessly with:

1. **InstagramAdapter**: Uses stored credentials for video uploads
2. **UploadManager**: Manages upload jobs with Instagram as a target platform
3. **UploadWorkflow**: Orchestrates video generation and Instagram upload queuing

## Troubleshooting

### Issue: "Facebook configuration not found"
**Solution**: Complete Facebook credential automation first

### Issue: "No Instagram business account connected"
**Solution**: 
1. Log into Facebook Business Suite
2. Connect an Instagram business account to your Facebook page
3. Ensure the account is properly linked

### Issue: "Instagram token validation failed"
**Solution**:
1. Check Facebook page permissions
2. Ensure Instagram business account is still connected
3. Verify app has required scopes enabled

### Issue: Token exchange fails
**Solution**:
- Flow automatically falls back to page token
- Page token can be used for Instagram API calls
- Check app_secret is correct in secrets file

## Future Enhancements

1. **Automatic Token Refresh**:
   - Monitor `auth_token_updated_at` timestamp
   - Implement automatic token refresh before expiration

2. **Multiple Instagram Accounts**:
   - Support selecting from multiple connected accounts
   - Store per-account tokens separately

3. **Direct Instagram OAuth**:
   - Alternative flow for Instagram-only authentication
   - Useful when Facebook page is not required

4. **Token Health Monitoring**:
   - Periodic token validation
   - Proactive error reporting for expired tokens

## Related Documentation

- [Facebook Credential Flow](docs/facebook-credential-flow.md)
- [Upload Workflow Integration](UPLOAD_WORKFLOW_INTEGRATION.md)
- [Configuration System](MODULAR_CONFIG.md)
- [Testing Guide](tests/README.md)
