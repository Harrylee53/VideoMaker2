# Credential Automation System

## Overview

The Credential Automation System provides a centralized orchestration framework for browser-driven credential retrieval across multiple platforms. It offers consistent persistence, error handling, and progress reporting while maintaining thread safety and performance.

## Architecture

### Core Components

#### CredentialAutomationManager
The main orchestrator that manages credential flows, browser sessions, and event handling.

**Key Features:**
- Singleton pattern for global access
- Thread-safe flow execution
- Browser session management and reuse
- Event-driven progress reporting
- Graceful cleanup and cancellation

#### CredentialFlow (Abstract Base Class)
Base class for platform-specific credential implementations.

**Lifecycle Hooks:**
- `prepare()` - Validate configuration and prerequisites
- `run(page, context)` - Execute browser automation
- `persist(credentials)` - Save credentials to storage

#### Persistence Helpers
- `atomic_write_file()` - Atomic file operations with temp files
- `persist_config_updates()` - Integration with ConfigManager

### Flow Status Tracking

```python
class CredentialFlowStatus(Enum):
    PENDING = "pending"
    PREPARING = "preparing"
    RUNNING = "running"
    PERSISTING = "persisting"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
```

## Usage Examples

### Basic Usage

```python
from uploads import (
    CredentialAutomationManager,
    YouTubeOAuthFlow,
    get_automation_manager
)

# Create a YouTube OAuth flow
config = {
    "client_id": "your_client_id",
    "client_secret": "your_client_secret"
}
flow = YouTubeOAuthFlow(config)

# Get the automation manager and run the flow
manager = get_automation_manager()
flow_id = manager.run_flow(
    flow,
    headless=False,  # Show browser for user interaction
    reuse_browser=False,
    timeout=300000  # 5 minutes
)

# Monitor progress
while True:
    result = manager.get_flow_result(flow_id)
    if result and result.status.value in ["completed", "failed", "cancelled"]:
        break
    
    for event in manager.get_events():
        print(f"Event: {event.event_type} - {event.data}")
    
    time.sleep(0.5)

# Check results
if result.success:
    print("Credentials retrieved:", result.credentials)
else:
    print("Flow failed:", result.error_message)
```

### Integration with ConfigManager

```python
from config.manager import ConfigManager
from utils.playwright_session_manager import get_session_manager

# Initialize managers
config_manager = ConfigManager()
config_manager.load()

session_manager = get_session_manager()
automation_manager = get_automation_manager()

# Set up integration
automation_manager.set_config_manager(config_manager)
automation_manager.set_session_manager(session_manager)

# Run flow with automatic config persistence
flow = YouTubeOAuthFlow(config)
flow_id = automation_manager.run_flow(flow, reuse_browser=True)
```

### Creating Custom Credential Flows

```python
from uploads.credential_automation import CredentialFlow, CredentialFlowStatus
from playwright.sync_api import BrowserContext, Page

class CustomPlatformFlow(CredentialFlow):
    def __init__(self, config: dict):
        super().__init__("custom_platform", config)
    
    def prepare(self) -> bool:
        """Validate configuration and prerequisites."""
        required_fields = ["api_key", "secret"]
        for field in required_fields:
            if not self.config.get(field):
                self.result.error_message = f"Missing field: {field}"
                return False
        return True
    
    def run(self, page: Page, context: BrowserContext) -> dict:
        """Execute browser automation."""
        # Navigate to login page
        page.goto("https://platform.com/login")
        
        # Fill login form
        page.fill("#username", self.config["username"])
        page.fill("#password", self.config["password"])
        page.click("#login-button")
        
        # Wait for successful login
        page.wait_for_selector("#dashboard", timeout=60000)
        
        # Navigate to API credentials page
        page.goto("https://platform.com/api/credentials")
        
        # Extract credentials
        api_key = page.input_value("#api-key")
        api_secret = page.input_value("#api-secret")
        
        return {
            "api_key": api_key,
            "api_secret": api_secret
        }
    
    def persist(self, credentials: dict) -> dict:
        """Save credentials to storage."""
        from uploads.credential_automation import atomic_write_file
        
        # Save API key to secrets file
        atomic_write_file("secrets/custom_api_key.txt", credentials["api_key"])
        
        # Return config updates
        return {
            "upload": {
                "custom_platform": {
                    "enabled": True,
                    "api_key_path": "secrets/custom_api_key.txt"
                }
            }
        }
```

## Platform-Specific Implementations

### YouTube OAuth Flow

Handles OAuth2 authentication for YouTube Data API v3.

**Configuration:**
```python
config = {
    "client_id": "your_client_id.apps.googleusercontent.com",
    "client_secret": "your_client_secret"
}
```

**Process:**
1. Builds OAuth URL with required scopes
2. Opens browser for user authentication
3. Captures authorization code from callback
4. Exchanges code for refresh token
5. Saves credentials to secrets file and config

### TikTok Credential Flow

Handles TikTok consumer login with cookie and session capture for uploads. Full details available in [TikTok Credential Flow Implementation](TIKTOK_CREDENTIAL_FLOW.md).

**Configuration:**
```python
config = {
    "username": "",  # Optional - will be extracted from login
    "session_id_path": "secrets/tiktok_session.txt",
    "profile_dir": "profiles/tiktok"
}
```

**Process:**
1. Opens TikTok login page (https://www.tiktok.com/login)
2. Waits for user to complete login (including MFA/SMS verification)
3. Detects successful login via DOM elements
4. Extracts session cookies (sessionid, tt_chain_token, etc.)
5. Captures browser storage state for session reuse
6. Validates cookies against TikTok API
7. Saves sessionid and full cookie set to secrets/
8. Saves storage state to profile directory
9. Updates config with username and paths

**Key Features:**
- Supports SMS/email verification (pauses for user input)
- Automatic username extraction from profile
- Cookie validation via test requests
- Profile directory storage for persistent sessions
- Atomic writes for all secret files
- Clears plaintext password from config after login

### Facebook OAuth Flow

Handles OAuth2 for Facebook Graph API.

**Configuration:**
```python
config = {
    "app_id": "your_facebook_app_id",
    "app_secret": "your_facebook_app_secret"
}
```

**Process:**
1. Builds Facebook OAuth URL
2. Handles user authentication and consent
3. Captures authorization code
4. Exchanges for access token
5. Persists token and configuration

## Event System

The automation system emits structured events throughout the flow lifecycle:

```python
class CredentialFlowEvent:
    event_type: str      # e.g., "flow_started", "flow_completed"
    platform: str        # Platform identifier
    flow_id: str         # Unique flow identifier
    timestamp: datetime  # Event timestamp
    data: dict          # Event-specific data
```

**Common Event Types:**
- `flow_started` - Flow execution began
- `flow_preparing` - Preparation phase
- `flow_browser_setup` - Browser initialization
- `flow_executing` - Main automation logic
- `flow_persisting` - Saving credentials
- `flow_completed` - Successful completion
- `flow_failed` - Error occurred
- `flow_cancelled` - User cancellation

## Error Handling

### Error Categories

```python
class CredentialFlowError:
    VALIDATION = "validation"      # Configuration errors
    AUTHENTICATION = "authentication"  # Login failures
    NETWORK = "network"           # Connection issues
    PLATFORM = "platform"        # Platform-specific errors
    EXECUTION = "execution"       # Runtime errors
```

### Error Recovery

The system provides several error recovery mechanisms:

1. **Automatic Retries** - For transient network errors
2. **Graceful Degradation** - Continue with partial success
3. **User Guidance** - Clear error messages and next steps
4. **Cleanup** - Automatic resource cleanup on failure

## Security Considerations

### Credential Storage

1. **Atomic Writes** - Uses temp files to prevent corruption
2. **Secrets Directory** - Isolates sensitive files
3. **File Permissions** - Appropriate access controls
4. **No In-Memory Storage** - Credentials not retained unnecessarily

### Browser Security

1. **Isolated Contexts** - Each flow gets separate browser context
2. **Session Cleanup** - Automatic cleanup of cookies and storage
3. **Headless Options** - Configurable visibility for security
4. **Timeout Protection** - Prevents hanging browser sessions

## Performance Optimizations

### Lazy Loading

Playwright and browser resources are loaded only when needed:

```python
def _ensure_playwright_imported(self) -> None:
    """Lazy import of Playwright modules."""
    if not self._playwright_imported:
        from playwright.sync_api import sync_playwright
        self._playwright_sync = sync_playwright
        self._playwright_imported = True
```

### Browser Reuse

Multiple flows can share browser instances when configured:

```python
# Reuse existing browser session
flow_id = manager.run_flow(flow, reuse_browser=True)
```

### Thread Safety

All operations are thread-safe with proper synchronization:

```python
class CredentialAutomationManager:
    _instance: Optional["CredentialAutomationManager"] = None
    _lock = threading.Lock()
    
    @classmethod
    def get_instance(cls) -> CredentialAutomationManager:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance
```

## Testing

### Unit Tests

Comprehensive test coverage with mocked Playwright objects:

```bash
# Run credential automation tests
pytest tests/uploads/test_credential_automation.py

# Run credential flow tests
pytest tests/uploads/test_credential_flows.py
```

### Test Features

- **Mocked Browser Interactions** - No actual browser required
- **Atomic File Operations** - Test persistence logic
- **Error Scenarios** - Verify error handling
- **Concurrent Execution** - Test thread safety
- **Integration Tests** - End-to-end validation

## Configuration

### Browser Settings

Configure browser behavior through settings:

```toml
[settings.playwright]
reuse_browser = true          # Reuse browser instances
launch_timeout = 30000       # Launch timeout (ms)
headless = false            # Default headless mode
```

### Platform Configuration

Each platform has specific configuration in UploadConfig.toml:

```toml
[upload.youtube]
enabled = true
client_id = "your_client_id"
client_secret = "your_client_secret"
refresh_token_path = "secrets/youtube_refresh_token.txt"

[upload.tiktok]
enabled = true
username = "your_username"
session_id_path = "secrets/tiktok_session.txt"
profile_dir = "profiles/tiktok"
password = ""  # Will be cleared automatically after login

```

## Troubleshooting

### Common Issues

1. **Browser Launch Failures**
   - Check Playwright installation: `playwright install chromium`
   - Verify system dependencies
   - Check headless/headed mode settings

2. **OAuth Callback Issues**
   - Ensure callback URLs match configuration
   - Check firewall/proxy settings
   - Verify redirect URI registration

3. **Credential Persistence Failures**
   - Check directory permissions for secrets/
   - Verify ConfigManager integration
   - Check available disk space

4. **Timeout Issues**
   - Increase timeout values for slow networks
   - Check system resource utilization
   - Verify platform availability

### Debug Mode

Enable detailed logging for troubleshooting:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# Enable verbose flow events
def debug_event_callback(event):
    print(f"DEBUG: {event.event_type} - {event.data}")

flow.set_event_callback(debug_event_callback)
```

## Best Practices

1. **Configuration Management**
   - Store sensitive values in secrets/ directory
   - Use environment variables for deployment
   - Regularly rotate credentials

2. **Error Handling**
   - Always check flow results
   - Implement user-friendly error messages
   - Provide clear recovery instructions

3. **Performance**
   - Reuse browser instances when possible
   - Set appropriate timeouts
   - Clean up resources properly

4. **Security**
   - Never log credentials
   - Use atomic file operations
   - Implement proper access controls

## Migration Guide

### From Manual Credential Setup

1. **Identify Current Process**
   - Document existing credential retrieval
   - Note manual steps and requirements

2. **Create Custom Flow**
   - Implement CredentialFlow subclass
   - Map manual steps to automation

3. **Test Thoroughly**
   - Use staging environments
   - Test error scenarios
   - Verify persistence

4. **Gradual Rollout**
   - Start with non-production accounts
   - Monitor for issues
   - Full deployment after validation

### Integration with Existing Code

```python
# Existing credential checking
def check_youtube_credentials():
    config = load_config()
    if not config.get("youtube", {}).get("refresh_token"):
        # Launch automation flow
        manager = get_automation_manager()
        flow = YouTubeOAuthFlow(config["youtube"])
        flow_id = manager.run_flow(flow)
        # Wait for completion and update config
```

This comprehensive system provides a robust foundation for browser-driven credential management across multiple platforms while maintaining security, performance, and usability.