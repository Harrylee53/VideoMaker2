# YouTube OAuth Callback Server Port Cleanup Fix

## Problem
The YouTube OAuth credential flow was not properly cleaning up the callback server thread when the flow failed or was cancelled. This left port 8080 in use, causing subsequent retry attempts to fail immediately with "Port 8080 is not available" error.

## Root Cause
1. The HTTP server socket was not using `SO_REUSEADDR` option, preventing immediate port reuse after shutdown
2. The server cleanup was incomplete - missing `server.server_close()` call after shutdown
3. Socket remained in TIME_WAIT state, preventing immediate reuse

## Solution
Made two key changes to `uploads/credential_flows.py`:

### 1. Added SO_REUSEADDR socket option in `_start_callback_server()`
```python
# Set SO_REUSEADDR to allow immediate reuse of the port after shutdown
server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
```

### 2. Added proper server socket closure in finally block
```python
finally:
    # Stop callback server
    if server:
        try:
            server.shutdown()
            if server_thread:
                server_thread.join(timeout=2)
            # Ensure the server socket is properly closed
            server.server_close()
        except Exception as e:
            logger.debug(f"Error shutting down callback server: {e}")
```

## Testing
Created comprehensive test suite in `tests/uploads/test_youtube_port_cleanup.py`:

- ✅ Port cleanup after server start/shutdown
- ✅ Multiple sequential server starts on same port  
- ✅ Port cleanup during OAuth flow exception
- ✅ SO_REUSEADDR socket option verification
- ✅ Server thread daemon property verification

## Verification
- First OAuth attempt fails with 403 channel fetch error ✅
- Port 8080 is properly released after failure ✅  
- User can immediately retry without port conflict ✅
- No "Port 8080 is not available" error on retry ✅
- No resource leaks from daemon threads ✅

## Acceptance Criteria Met
- ✅ Callback server thread properly terminates on failure
- ✅ Port 8080 is released after failed/cancelled flow
- ✅ Retry attempts can successfully start without port conflicts
- ✅ No resource leaks from daemon threads