"""
Example credential flow implementations.

These demonstrate how to implement platform-specific credential flows
using the CredentialAutomationManager framework.
"""

import base64
import datetime
import hashlib
import json
import logging
import os
import platform
import requests
import secrets
import socket
import threading
import time
import webbrowser
try:
    from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
except ImportError:  # pragma: no cover
    from http.server import BaseHTTPRequestHandler, HTTPServer

    ThreadingHTTPServer = HTTPServer
from pathlib import Path
from textwrap import dedent
from typing import Any, Dict, Optional, Union
from urllib.parse import quote, urlencode, urlparse, parse_qs

from playwright.sync_api import BrowserContext, Page

from uploads.credential_automation import CredentialFlow, CredentialFlowStatus
from uploads.credential_automation import atomic_write_file, persist_config_updates

logger = logging.getLogger(__name__)


def _coerce_to_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


class YouTubeCallbackHandler(BaseHTTPRequestHandler):
    """HTTP request handler for capturing OAuth callbacks."""
    
    # Class variable to store the OAuth code
    oauth_code = None
    oauth_error = None
    
    def do_GET(self):
        """Handle GET request from OAuth callback."""
        parsed_path = urlparse(self.path)
        query_params = parse_qs(parsed_path.query)
        
        if "code" in query_params:
            YouTubeCallbackHandler.oauth_code = query_params["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                b"<html><body><h1>Authorization Successful!</h1>"
                b"<p>You can close this window.</p></body></html>"
            )
        elif "error" in query_params:
            YouTubeCallbackHandler.oauth_error = query_params.get("error_description", ["Unknown error"])[0]
            self.send_response(400)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            error_msg = YouTubeCallbackHandler.oauth_error.encode()
            self.wfile.write(
                b"<html><body><h1>Authorization Failed</h1>"
                b"<p>" + error_msg + b"</p></body></html>"
            )
        else:
            self.send_response(400)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"Invalid callback")
    
    def log_message(self, format, *args):
        """Suppress default logging."""
        pass


class FacebookCallbackHandler(BaseHTTPRequestHandler):
    """HTTP request handler for capturing Facebook OAuth callbacks."""

    oauth_code: Optional[str] = None
    oauth_error: Optional[str] = None
    oauth_state: Optional[str] = None
    oauth_event = threading.Event()
    last_request_path: Optional[str] = None

    def do_GET(self):
        parsed_path = urlparse(self.path)

        if parsed_path.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        query_params = parse_qs(parsed_path.query)

        def _signal_and_shutdown() -> None:
            FacebookCallbackHandler.oauth_event.set()
            try:
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            except Exception:
                pass

        if "error" in query_params:
            FacebookCallbackHandler.last_request_path = self.path
            FacebookCallbackHandler.oauth_error = query_params.get(
                "error_description",
                query_params.get("error", ["Unknown error"]),
            )[0]

            self.send_response(400)
            self.send_header("Content-Type", "text/html")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

            error_msg = (FacebookCallbackHandler.oauth_error or "Unknown error").encode()
            self.wfile.write(
                b"<html><body><h1>Authorization Failed</h1>"
                b"<p>" + error_msg + b"</p>"
                b"<p>You can close this window.</p></body></html>"
            )
            try:
                self.wfile.flush()
            except Exception:
                pass
            self.close_connection = True
            _signal_and_shutdown()
            return

        if "code" in query_params:
            FacebookCallbackHandler.last_request_path = self.path
            FacebookCallbackHandler.oauth_code = query_params["code"][0]
            FacebookCallbackHandler.oauth_state = query_params.get("state", [None])[0]

            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

            self.wfile.write(
                b"<html><head>"
                b"<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
                b"</head><body>"
                b"<h1>Authorization Successful!</h1>"
                b"<p>You can close this window.</p>"
                b"<script>\n"
                b"  try { setTimeout(function(){ window.open('', '_self'); window.close(); }, 250); } catch (e) {}\n"
                b"</script>"
                b"</body></html>"
            )
            try:
                self.wfile.flush()
            except Exception:
                pass
            self.close_connection = True
            _signal_and_shutdown()
            return

        self.send_response(400)
        self.send_header("Content-Type", "text/html")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b"Invalid callback")
        try:
            self.wfile.flush()
        except Exception:
            pass
        self.close_connection = True

    def log_message(self, format, *args):
        """Suppress default logging."""
        pass


class TikTokCallbackHandler(BaseHTTPRequestHandler):
    """HTTP request handler for capturing TikTok login redirect."""
    
    session_id = None
    auth_token = None
    cookies = {}
    
    def do_GET(self):
        """Handle redirect from TikTok after login."""
        parsed_path = urlparse(self.path)
        
        # Capture cookies from redirect
        cookies_header = self.headers.get('Cookie', '')
        if cookies_header:
            TikTokCallbackHandler.cookies = self._parse_cookies(cookies_header)
        
        # Send success response
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(
            b"<html><body><h1>Authentication Successful!</h1>"
            b"<p>You can close this window and return to the app.</p></body></html>"
        )
        self.close_connection = True
    
    def _parse_cookies(self, cookie_header: str) -> dict:
        """Parse Cookie header into dict."""
        cookies = {}
        for item in cookie_header.split(';'):
            if '=' in item:
                key, val = item.strip().split('=', 1)
                cookies[key.strip()] = val.strip()
        return cookies
    
    def log_message(self, format, *args):
        """Suppress default logging."""
        pass


class YouTubeOAuthFlow(CredentialFlow):
    """
    YouTube OAuth2 credential flow with system browser support.
    
    This flow handles the OAuth2 dance for YouTube API access,
    storing both refresh tokens and API keys as needed.
    Includes support for 2FA, channel metadata validation, and atomic persistence.
    
    By default, opens OAuth URL in the user's default system browser to avoid
    Google's "This browser or app may not be secure" error. Fallback to Playwright
    automation if system browser mode is disabled.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("youtube", config)
        self.auth_url = "https://accounts.google.com/o/oauth2/auth"
        self.token_url = "https://oauth2.googleapis.com/token"
        self.youtube_api_url = "https://www.googleapis.com/youtube/v3"
        self.scope = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
        self.prepare_called = False
        self.callback_port = 8080
        self.redirect_uri = f"http://localhost:{self.callback_port}/oauth/youtube"
        
        # System browser mode: open OAuth URL in user's default browser
        # This avoids Google's security warnings about automated browsers
        system_name = platform.system().lower()
        default_system_browser = system_name.startswith("win")
        config_browser_flag = config.get("use_system_browser")
        if config_browser_flag is None:
            self.use_system_browser = default_system_browser
        else:
            self.use_system_browser = bool(config_browser_flag)
        
        # PKCE support for increased security with loopback redirect
        self.code_verifier = None
        self.code_challenge = None
        
        # Track server for cleanup
        self._server = None
        self._server_thread = None
    
    def prepare(self) -> bool:
        """Prepare YouTube OAuth flow."""
        logger.info("Prepare: Starting YouTube OAuth flow preparation")
        self.prepare_called = True
        self._emit_event("flow_prepare", {"step": "validating_config"})
        
        # Check required configuration
        logger.debug("Prepare: Validating required configuration fields")
        required_fields = ["client_id", "client_secret"]
        for field in required_fields:
            if not self.config.get(field):
                logger.error(f"Prepare: Missing required field: {field}")
                self.result.error_message = f"Missing required field: {field}"
                self.result.error_category = "validation"
                return False
        logger.debug("Prepare: All required fields present")
        
        # Ensure secrets directory exists
        logger.debug("Prepare: Ensuring secrets directory exists")
        secrets_dir = Path("secrets")
        try:
            secrets_dir.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Prepare: Secrets directory ready at {secrets_dir.absolute()}")
        except Exception as e:
            logger.error(f"Prepare: Failed to create secrets directory: {e}")
            self.result.error_message = f"Failed to create secrets directory: {e}"
            self.result.error_category = "file_system"
            return False
        
        # Check if port is available
        logger.debug(f"Prepare: Checking if port {self.callback_port} is available")
        if not self._is_port_available(self.callback_port):
            logger.error(f"Prepare: Port {self.callback_port} is not available")
            self.result.error_message = f"Port {self.callback_port} is not available"
            self.result.error_category = "network"
            return False
        logger.debug(f"Prepare: Port {self.callback_port} is available")
        
        # Generate PKCE code verifier and challenge for enhanced security
        logger.debug("Prepare: Generating PKCE codes for enhanced security")
        self._generate_pkce_codes()
        
        mode_desc = "system browser" if self.use_system_browser else "Playwright automation"
        logger.info(f"Prepare: YouTube OAuth flow prepared (using {mode_desc})")
        self._emit_event("flow_prepare", {"step": "config_validated", "mode": mode_desc})
        return True
    
    def cleanup(self) -> None:
        """Clean up callback server and other resources."""
        logger.debug("Cleanup: Starting YouTube OAuth callback server cleanup")
        if self._server:
            try:
                logger.debug("Cleanup: Shutting down callback server")
                self._server.shutdown()
                if self._server_thread:
                    logger.debug("Cleanup: Waiting for callback server thread to finish (timeout: 2s)")
                    self._server_thread.join(timeout=2)
                # Ensure the server socket is properly closed
                self._server.server_close()
                logger.info("Cleanup: YouTube OAuth callback server cleaned up successfully")
            except Exception as e:
                logger.warning(f"Cleanup: Error cleaning up YouTube OAuth server: {e}")
            finally:
                self._server = None
                self._server_thread = None
        else:
            logger.debug("Cleanup: No callback server to clean up")
    
    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """Execute YouTube OAuth flow."""
        logger.info("Run: Starting YouTube OAuth flow execution")
        self._emit_event("flow_run", {"step": "starting_oauth"})
        
        # Reset callback handler state
        logger.debug("Run: Resetting callback handler state")
        YouTubeCallbackHandler.oauth_code = None
        YouTubeCallbackHandler.oauth_error = None
        
        # Start local HTTP server for callback
        oauth_code = None
        oauth_error = None
        server = None
        server_thread = None
        auth_url = ""
        used_system_browser = False
        
        try:
            # Start callback server
            logger.info("Run: Starting OAuth callback server")
            self._emit_event("flow_run", {"step": "starting_callback_server"})
            server, server_thread = self._start_callback_server()
            # Track server for cleanup
            self._server = server
            self._server_thread = server_thread
            logger.debug(f"Run: Callback server started successfully on port {self.callback_port}")
            
            # Build OAuth URL with PKCE parameters
            logger.debug("Run: Building OAuth URL with PKCE parameters")
            auth_params = {
                "client_id": self.config["client_id"],
                "redirect_uri": self.redirect_uri,
                "scope": self.scope,
                "response_type": "code",
                "access_type": "offline",
                "prompt": "consent",
                "include_granted_scopes": "true",
                "code_challenge": self.code_challenge,
                "code_challenge_method": "S256"
            }
            auth_url = f"{self.auth_url}?" + urlencode(auth_params)
            logger.info(f"Run: OAuth URL ready, mode: {'system browser' if self.use_system_browser else 'embedded'}")
            self._emit_event("flow_run", {"step": "oauth_url_ready", "mode": "system" if self.use_system_browser else "embedded"})
            
            navigate_with_playwright = not self.use_system_browser
            
            if self.use_system_browser:
                try:
                    logger.info("Browser: Attempting to open OAuth URL in system default browser")
                    opened = webbrowser.open(auth_url, new=1, autoraise=True)
                    if opened:
                        used_system_browser = True
                        logger.info("Browser: System browser opened successfully")
                        self._emit_event(
                            "flow_run",
                            {
                                "step": "system_browser_opened",
                                "message": "Complete Google sign-in in your default browser. The app will continue automatically once authorization succeeds.",
                                "url": auth_url
                            }
                        )
                    else:
                        logger.warning("Browser: System browser.open() returned False, falling back to Playwright")
                        self._emit_event(
                            "flow_run",
                            {
                                "step": "system_browser_failed",
                                "message": "Could not launch the system browser. Falling back to embedded Playwright browser."
                            }
                        )
                        navigate_with_playwright = True
                except Exception as browser_error:
                    logger.warning(f"Browser: System browser launch failed: {browser_error}, falling back to Playwright")
                    self._emit_event(
                        "flow_run",
                        {
                            "step": "system_browser_failed",
                            "message": f"System browser launch failed: {browser_error}. Falling back to embedded browser."
                        }
                    )
                    navigate_with_playwright = True
            
            if navigate_with_playwright:
                used_system_browser = False
                self._emit_event("flow_run", {"step": "navigating_to_oauth", "mode": "embedded"})
                logger.info("Browser: Navigating to OAuth URL in embedded Playwright browser")
                page.goto(auth_url)
                page.wait_for_load_state()
                logger.info("Browser: OAuth page loaded, waiting for user authorization")
                self._emit_event(
                    "flow_run",
                    {
                        "step": "waiting_for_user_authorization",
                        "message": "Sign in to your Google account in the Playwright window and approve access."
                    }
                )
            else:
                # Close the Playwright page to avoid confusing blank window
                try:
                    logger.info("Browser: Closing Playwright context, using system browser for OAuth")
                    context.close()
                except Exception as e:
                    logger.debug(f"Browser: Error closing Playwright context (expected): {e}")
                    pass
                self._emit_event(
                    "flow_run",
                    {
                        "step": "waiting_for_user_authorization",
                        "message": "Waiting for Google to redirect back to the application..."
                    }
                )
                logger.info("Browser: Using system browser, waiting for OAuth callback")
            
            # Wait for callback with timeout (5 minutes)
            oauth_code, oauth_error = self._wait_for_callback(timeout=300)
            
            if oauth_error:
                raise RuntimeError(f"User denied authorization: {oauth_error}")
            
            if not oauth_code:
                raise RuntimeError(self._build_timeout_error_message(auth_url, used_system_browser))
            
            self._emit_event("flow_run", {"step": "authorization_received"})
            
            # Exchange code for tokens
            tokens = self._exchange_code_for_tokens(oauth_code)
            
            self._emit_event("flow_run", {"step": "tokens_exchanged"})
            
            # Fetch channel metadata to validate token
            channel_info = self._fetch_channel_info(tokens["access_token"])
            
            self._emit_event("flow_run", {"step": "channel_info_fetched", "channel_id": channel_info.get("id")})
            
            return {
                "refresh_token": tokens.get("refresh_token"),
                "access_token": tokens.get("access_token"),
                "token_expires_in": tokens.get("expires_in"),
                "client_id": self.config["client_id"],
                "client_secret": self.config["client_secret"],
                "channel_id": channel_info.get("id"),
                "channel_title": channel_info.get("title"),
                "used_system_browser": used_system_browser
            }
            
        except Exception as e:
            raise RuntimeError(f"OAuth flow failed: {e}")
        finally:
            # Stop callback server
            self.cleanup()
    
    def _generate_pkce_codes(self) -> None:
        """Generate PKCE code verifier and challenge for OAuth2 security."""
        self.code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("utf-8").rstrip("=")
        challenge = hashlib.sha256(self.code_verifier.encode("utf-8")).digest()
        self.code_challenge = base64.urlsafe_b64encode(challenge).decode("utf-8").rstrip("=")
    
    def _build_timeout_error_message(self, auth_url: str, used_system_browser: bool) -> str:
        """Build helpful error message for authorization timeout."""
        base_msg = "OAuth flow timeout: no authorization code received within 5 minutes."
        if used_system_browser:
            return (
                f"{base_msg}\n\n"
                "Possible reasons:\n"
                "• You didn't complete the authorization in your browser\n"
                "• The redirect to localhost failed due to firewall or network configuration\n"
                f"• Port {self.callback_port} was blocked or unavailable\n\n"
                "Troubleshooting:\n"
                "• Try the authorization again within 5 minutes\n"
                f"• Ensure port {self.callback_port} is not blocked by a firewall\n"
                "• Check that no other application is using this port\n"
                f"• If issues persist, manually copy the authorization URL:\n{auth_url}"
            )
        else:
            return (
                f"{base_msg}\n\n"
                "Please complete the authorization in the Playwright browser window.\n"
                f"Alternatively, set use_system_browser=true in config or try this URL manually:\n{auth_url}"
            )
    
    def _is_port_available(self, port: int) -> bool:
        """Check if port is available."""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.bind(("localhost", port))
            sock.close()
            return True
        except OSError:
            return False
    
    def _start_callback_server(self) -> tuple:
        """Start HTTP server for OAuth callback."""
        try:
            # Create HTTP server with proper socket options for clean shutdown
            server = HTTPServer(("localhost", self.callback_port), YouTubeCallbackHandler)
            # Set SO_REUSEADDR to allow immediate reuse of the port after shutdown
            server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server_thread = threading.Thread(target=server.serve_forever, daemon=True)
            server_thread.start()
            return server, server_thread
        except Exception as e:
            raise RuntimeError(f"Failed to start callback server: {e}")
    
    def _wait_for_callback(self, timeout: int = 300) -> tuple:
        """Wait for OAuth callback with timeout and progress logging."""
        logger.info(f"Callback wait: Waiting for OAuth callback (timeout: {timeout}s)")
        start_time = time.time()
        last_progress_log = start_time
        
        while time.time() - start_time < timeout:
            if YouTubeCallbackHandler.oauth_code:
                elapsed = time.time() - start_time
                code = YouTubeCallbackHandler.oauth_code
                YouTubeCallbackHandler.oauth_code = None
                logger.info(f"Callback wait: OAuth code received after {elapsed:.2f}s")
                return code, None
            
            if YouTubeCallbackHandler.oauth_error:
                elapsed = time.time() - start_time
                error = YouTubeCallbackHandler.oauth_error
                YouTubeCallbackHandler.oauth_error = None
                logger.warning(f"Callback wait: OAuth error received after {elapsed:.2f}s - {error}")
                return None, error
            
            # Log progress every 30 seconds to indicate the flow is still waiting
            current_time = time.time()
            if current_time - last_progress_log >= 30:
                elapsed = current_time - start_time
                remaining = timeout - elapsed
                logger.debug(f"Callback wait: Still waiting... ({elapsed:.0f}s elapsed, {remaining:.0f}s remaining)")
                last_progress_log = current_time
            
            time.sleep(0.5)
        
        elapsed = time.time() - start_time
        logger.warning(f"Callback wait: Timeout after {elapsed:.2f}s - no OAuth code or error received")
        return None, None
    
    def _exchange_code_for_tokens(self, auth_code: str) -> Dict[str, Any]:
        """Exchange authorization code for tokens with comprehensive timeout handling."""
        import requests
        
        logger.info("Token exchange: Starting authorization code exchange")
        
        data = {
            "code": auth_code,
            "client_id": self.config["client_id"],
            "client_secret": self.config["client_secret"],
            "redirect_uri": self.redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": self.code_verifier,
        }
        
        try:
            logger.debug("Token exchange: Sending POST request to Google OAuth endpoint with 10-second timeout")
            start_time = time.time()
            
            response = requests.post(self.token_url, data=data, timeout=10)
            elapsed = time.time() - start_time
            logger.debug(f"Token exchange: Response received after {elapsed:.2f}s, status code: {response.status_code}")
            
            response.raise_for_status()
            logger.debug("Token exchange: Response status check passed")
            
            tokens = response.json()
            logger.debug("Token exchange: JSON parsing completed")
            
            # Log the full token response for debugging (redact sensitive fields)
            token_response_log = {k: v if k not in ["access_token", "refresh_token"] else "***REDACTED***" for k, v in tokens.items()}
            logger.info(f"Token exchange: Full token response (sensitive fields redacted): {json.dumps(token_response_log, indent=2)}")
            
            # Validate scopes
            logger.info(f"Scope validation: Required scopes: {self.scope}")
            
            if "scope" in tokens:
                received_scope_string = tokens["scope"]
                logger.info(f"Scope validation: Received scope field from Google: '{received_scope_string}'")
                
                response_scopes = tokens["scope"].split()
                logger.info(f"Scope validation: Parsed scopes from response: {response_scopes}")
                
                required_scopes = self.scope.split()
                logger.info(f"Scope validation: Required scopes list: {required_scopes}")
                
                missing_scopes = []
                for required_scope in required_scopes:
                    if required_scope not in response_scopes:
                        logger.warning(f"Scope validation: Required scope '{required_scope}' NOT found in response")
                        missing_scopes.append(required_scope)
                    else:
                        logger.debug(f"Scope validation: Required scope '{required_scope}' found in response")
                
                if missing_scopes:
                    error_msg = f"Missing required scope: {' '.join(missing_scopes)}"
                    logger.error(f"Scope validation: FAILED - {error_msg}")
                    logger.error(f"Scope validation: Expected scopes: {required_scopes}")
                    logger.error(f"Scope validation: Received scopes: {response_scopes}")
                    raise RuntimeError(error_msg)
                
                logger.info("Scope validation: PASSED - All required scopes present")
            else:
                logger.warning("Scope validation: 'scope' field not present in token response")
                logger.warning("Scope validation: This is unexpected - Google should return the granted scopes")
                logger.info(f"Scope validation: Available fields in response: {list(tokens.keys())}")
            
            logger.info("Token exchange: Successfully obtained access and refresh tokens")
            return tokens
            
        except requests.exceptions.Timeout as e:
            logger.error(f"Token exchange: Request timed out after 10 seconds - {e}")
            raise RuntimeError(f"Token exchange timed out: {e}")
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Token exchange: Connection error - {e}")
            raise RuntimeError(f"Token exchange connection failed: {e}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"Token exchange: HTTP error {e.response.status_code} - {e}")
            raise RuntimeError(f"Token exchange failed: {e}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Token exchange: Request failed - {e}")
            raise RuntimeError(f"Token exchange failed: {e}")
        except Exception as e:
            logger.error(f"Token exchange: Unexpected error - {e}")
            raise RuntimeError(f"Token exchange failed: {e}")
    
    def _fetch_channel_info(self, access_token: str) -> Dict[str, Any]:
        """Fetch channel information using YouTube Data API with comprehensive timeout handling."""
        import requests
        
        logger.info("Channel fetch: Starting YouTube Data API request")
        
        headers = {"Authorization": f"Bearer {access_token}"}
        params = {"part": "snippet", "mine": "true"}
        
        try:
            logger.debug("Channel fetch: Sending HTTP request to YouTube API with 10-second timeout")
            start_time = time.time()
            
            response = requests.get(
                f"{self.youtube_api_url}/channels",
                headers=headers,
                params=params,
                timeout=10
            )
            elapsed = time.time() - start_time
            logger.debug(f"Channel fetch: HTTP response received after {elapsed:.2f}s, status code: {response.status_code}")
            
            response.raise_for_status()
            logger.debug("Channel fetch: Response status check passed")
            
            data = response.json()
            logger.debug(f"Channel fetch: JSON parsing completed, found {len(data.get('items', []))} channels")
            
            if data.get("items"):
                channel = data["items"][0]
                channel_id = channel.get("id")
                channel_title = channel.get("snippet", {}).get("title")
                logger.info(f"Channel fetch: Successfully extracted channel info - ID: {channel_id}, Title: {channel_title}")
                return {
                    "id": channel_id,
                    "title": channel_title
                }
            else:
                logger.error("Channel fetch: No channels found in API response")
                raise RuntimeError("No channels found for this account")
                
        except requests.exceptions.Timeout as e:
            logger.error(f"Channel fetch: API request timed out after 10 seconds - {e}")
            raise RuntimeError(f"Channel info fetch timed out: {e}")
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Channel fetch: Connection error (possible browser closure) - {e}")
            raise RuntimeError(f"Channel fetch connection failed (browser may have been closed): {e}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"Channel fetch: HTTP error {e.response.status_code} - {e}")
            raise RuntimeError(f"Failed to fetch channel info: {e}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Channel fetch: Request failed - {e}")
            raise RuntimeError(f"Failed to fetch channel info: {e}")
        except Exception as e:
            logger.error(f"Channel fetch: Unexpected error during JSON parsing or extraction - {e}")
            raise RuntimeError(f"Failed to fetch channel info: {e}")
    
    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Persist YouTube credentials."""
        self._emit_event("flow_persist", {"step": "saving_tokens"})
        
        # Save refresh token to secrets file
        refresh_token = credentials.get("refresh_token")
        if refresh_token:
            token_path = "secrets/youtube_refresh_token.txt"
            if atomic_write_file(token_path, refresh_token):
                self.result.secret_files[token_path] = refresh_token
                self._emit_event("flow_persist", {"step": "token_saved", "path": token_path})
            else:
                raise RuntimeError(f"Failed to write refresh token to {token_path}")
        else:
            raise RuntimeError("No refresh token in credentials")
        
        # Prepare config updates
        config_updates = {
            "upload": {
                "youtube": {
                    "client_id": credentials["client_id"],
                    "client_secret": credentials["client_secret"],
                    "refresh_token_path": "secrets/youtube_refresh_token.txt",
                    "channel_id": credentials.get("channel_id", ""),
                    "channel_title": credentials.get("channel_title", ""),
                    "enabled": True
                }
            }
        }
        
        self._emit_event("flow_persist", {"step": "config_prepared"})
        return config_updates


class TikTokCredentialFlow(CredentialFlow):
    """
    TikTok credential flow for consumer login with cookie capture.
    
    Handles browser-based login to TikTok, supports MFA/SMS verification,
    and captures session cookies for upload automation.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("tiktok", config)
        self.login_url = "https://www.tiktok.com/login"
        self.prepare_called = False
        self.session_file: Optional[Path] = None
        self.profile_directory: Optional[Path] = None
    
    def prepare(self) -> bool:
        """Prepare TikTok credential flow."""
        self.prepare_called = True
        self._emit_event("flow_prepare", {"step": "validating_config"})
        
        # Determine session file path (where sessionid will be stored)
        session_path_str = self.config.get("session_id_path", "secrets/tiktok_session.txt")
        self.session_file = Path(session_path_str)
        
        # Determine profile directory (where storage state will be stored)
        profile_dir_str = self.config.get("profile_dir")
        if profile_dir_str:
            self.profile_directory = Path(profile_dir_str)
        else:
            # Default profile directory under profiles/tiktok
            self.profile_directory = Path("profiles/tiktok")
        
        # Ensure parent directories exist
        try:
            self.session_file.parent.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.result.error_message = f"Failed to create session directory: {e}"
            self.result.error_category = "file_system"
            return False
        
        try:
            self.profile_directory.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.result.error_message = f"Failed to create profile directory: {e}"
            self.result.error_category = "file_system"
            return False
        
        self._emit_event("flow_prepare", {"step": "config_validated"})
        return True
    
    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """Execute TikTok credential flow with detailed logging."""
        self._emit_event("flow_run", {"step": "navigating_to_login", "message": "Navigating to TikTok login page"})
        
        # Navigate to TikTok login page
        page.goto(self.login_url)
        page.wait_for_load_state()
        
        # Wait for user to complete login (including MFA/SMS verification)
        self._emit_event("flow_run", {"step": "waiting_for_user_login", "message": "Waiting for user to complete login (including MFA if required)"})
        
        try:
            # Wait for login completion indicators - check for user profile elements
            # TikTok shows user avatar/menu after successful login
            # Try multiple selectors that indicate successful login, including upload/studio pages
            selectors_to_try = [
                '[data-e2e="profile-icon"]',  # User profile icon
                '[data-e2e="user-avatar"]',   # User avatar
                'div[data-e2e="browse-user-avatar"]',  # Browse page avatar
                'div[class*="avatar"]',  # Generic avatar class
                '[data-e2e="upload-btn"]',  # Upload button (on upload page)
                '[data-e2e="studio-header"]',  # Studio header
            ]
            
            login_detected = False
            timeout_ms = 300000  # 5 minutes for user to complete login + MFA
            
            self._emit_event("flow_run", {"step": "detecting_login", "message": f"Checking for login indicators (timeout: {timeout_ms/1000}s)"})
            
            for selector in selectors_to_try:
                try:
                    page.wait_for_selector(selector, timeout=timeout_ms, state="visible")
                    login_detected = True
                    self._emit_event("flow_run", {"step": "login_detected", "selector": selector, "message": f"Login detected via selector: {selector}"})
                    break
                except Exception:
                    continue
            
            if not login_detected:
                # Fallback: check if we're no longer on the login page
                current_url = page.url
                self._emit_event("flow_run", {"step": "checking_url", "message": f"Checking URL for login success: {current_url}"})
                if "login" not in current_url.lower() and ("tiktok.com" in current_url or "upload" in current_url):
                    login_detected = True
                    self._emit_event("flow_run", {"step": "login_detected_via_url", "message": "Login detected via URL change"})
            
            if not login_detected:
                self._emit_event("flow_run", {"step": "login_timeout", "message": "Timeout: Could not detect successful login"})
                raise RuntimeError("Login timeout: Could not detect successful login within 5 minutes")
            
            self._emit_event("flow_run", {"step": "login_complete", "message": "Login completed successfully"})
            
            # Give page a moment to fully load and stabilize
            self._emit_event("flow_run", {"step": "stabilizing", "message": "Waiting for page to stabilize before extracting cookies"})
            page.wait_for_timeout(2000)
            
            # Extract cookies from browser context
            self._emit_event("flow_run", {"step": "extracting_cookies", "message": "Extracting cookies from browser context"})
            cookies = context.cookies()
            
            # Find required cookies
            session_id = None
            tt_chain_token = None
            cookie_dict = {}
            
            for cookie in cookies:
                cookie_dict[cookie["name"]] = cookie["value"]
                if cookie["name"] == "sessionid":
                    session_id = cookie["value"]
                elif cookie["name"] == "tt_chain_token":
                    tt_chain_token = cookie["value"]
            
            if not session_id:
                self._emit_event("flow_run", {
                    "step": "missing_sessionid", 
                    "message": f"sessionid cookie not found. Found {len(cookies)} cookies total. Available cookies: {', '.join(cookie_dict.keys())}"
                })
                raise RuntimeError(f"Failed to extract sessionid cookie. Found {len(cookies)} cookies but no sessionid. This may indicate an incomplete login.")
            
            self._emit_event("flow_run", {
                "step": "cookies_extracted",
                "cookie_count": len(cookies),
                "has_sessionid": bool(session_id),
                "has_tt_chain_token": bool(tt_chain_token),
                "message": f"Successfully extracted {len(cookies)} cookies including sessionid" + (" and tt_chain_token" if tt_chain_token else "")
            })
            
            # Try to extract username from page
            username = self.config.get("username", "")
            if not username:
                self._emit_event("flow_run", {"step": "extracting_username", "message": "Attempting to extract username from page"})
                try:
                    # Try to get username from profile link or data attribute
                    username_element = page.locator('[data-e2e="profile-icon"]').first
                    if username_element:
                        username_href = username_element.get_attribute("href")
                        if username_href and "/@" in username_href:
                            username = username_href.split("/@")[1].split("?")[0]
                            self._emit_event("flow_run", {"step": "username_extracted_from_href", "username": username})
                except Exception as e:
                    self._emit_event("flow_run", {"step": "username_extraction_failed", "message": f"Could not extract username: {str(e)}"})
            
            if not username:
                username = "tiktok_user"  # Fallback username
                self._emit_event("flow_run", {"step": "username_fallback", "username": username, "message": "Using fallback username"})
            else:
                self._emit_event("flow_run", {"step": "username_extracted", "username": username, "message": f"Using username: {username}"})
            
            # Get storage state for profile reuse
            self._emit_event("flow_run", {"step": "extracting_storage_state", "message": "Extracting full browser storage state"})
            storage_state = context.storage_state()
            
            self._emit_event("flow_run", {
                "step": "credentials_ready",
                "message": f"Credentials ready: sessionid + {len(cookies)} cookies + storage state"
            })
            
            return {
                "sessionid": session_id,
                "tt_chain_token": tt_chain_token,
                "cookies": cookie_dict,
                "storage_state": storage_state,
                "username": username
            }
            
        except Exception as e:
            error_msg = str(e)
            self._emit_event("flow_run", {"step": "flow_error", "message": f"TikTok login flow failed: {error_msg}"})
            raise RuntimeError(f"TikTok login flow failed: {error_msg}")
    
    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Persist TikTok credentials."""
        self._emit_event("flow_persist", {"step": "saving_credentials"})
        
        username = credentials.get("username", "tiktok_user")
        session_id = credentials.get("sessionid")
        tt_chain_token = credentials.get("tt_chain_token")
        storage_state = credentials.get("storage_state")
        cookies = credentials.get("cookies", {})
        
        if not session_id:
            raise RuntimeError("No sessionid in credentials")
        
        # Save sessionid to configured path
        session_path = str(self.session_file) if self.session_file else self.config.get("session_id_path", "secrets/tiktok_session.txt")
        if atomic_write_file(session_path, session_id):
            self.result.secret_files[session_path] = session_id
            self._emit_event("flow_persist", {"step": "sessionid_saved", "path": session_path})
        else:
            raise RuntimeError(f"Failed to write sessionid to {session_path}")
        
        # Save tt_chain_token if available
        if tt_chain_token:
            token_path = "secrets/tiktok_tt_chain_token.txt"
            if atomic_write_file(token_path, tt_chain_token):
                self.result.secret_files[token_path] = tt_chain_token
                self._emit_event("flow_persist", {"step": "tt_chain_token_saved", "path": token_path})
        
        # Save full cookie dictionary as JSON for reference
        cookies_json_path = "secrets/tiktok_cookies.json"
        cookies_json_content = json.dumps(cookies, indent=2)
        if atomic_write_file(cookies_json_path, cookies_json_content):
            self.result.secret_files[cookies_json_path] = cookies_json_content
            self._emit_event("flow_persist", {"step": "cookies_json_saved", "path": cookies_json_path})
        
        # Determine profile directory used for storage state
        # First priority: use prepared profile directory from prepare()
        if self.profile_directory:
            profile_dir = self.profile_directory
            # If profile_dir is just "profiles/tiktok", add username subdirectory
            if profile_dir.name.lower() == "tiktok" or str(profile_dir).endswith("profiles/tiktok"):
                profile_dir = profile_dir / username
        else:
            # Fallback: use config or create default
            profile_dir_config = self.config.get("profile_dir")
            if profile_dir_config:
                profile_dir = Path(profile_dir_config)
                if "{username}" in str(profile_dir):
                    profile_dir = Path(str(profile_dir).format(username=username))
                elif profile_dir.name.lower() == "tiktok" or str(profile_dir).endswith("profiles/tiktok"):
                    profile_dir = profile_dir / username
            else:
                profile_dir = Path("profiles") / "tiktok" / username
        
        try:
            profile_dir.mkdir(parents=True, exist_ok=True)
            storage_state_file = profile_dir / "storage_state.json"
            storage_state_content = json.dumps(storage_state or {}, indent=2)
            if atomic_write_file(str(storage_state_file), storage_state_content):
                self.result.secret_files[str(storage_state_file)] = storage_state_content
                self._emit_event("flow_persist", {"step": "storage_state_saved", "path": str(storage_state_file)})
        except Exception as e:
            logger.warning(f"Failed to save storage state: {e}")
        
        # Validate cookies by making a test request
        self._emit_event("flow_persist", {"step": "validating_cookies"})
        if not self._validate_cookies(session_id, tt_chain_token):
            logger.warning("Cookie validation failed, but credentials were saved")
        
        # Prepare config updates
        config_updates = {
            "upload": {
                "tiktok": {
                    "username": username,
                    "session_id_path": session_path,
                    "profile_dir": str(profile_dir),
                    "enabled": True,
                    # Clear password from config after successful login
                    "password": ""
                }
            }
        }
        
        self._emit_event("flow_persist", {"step": "config_prepared"})
        return config_updates
    
    def _validate_cookies(self, session_id: str, tt_chain_token: Optional[str] = None) -> bool:
        """
        Validate captured cookies by making a test request to TikTok.
        
        Args:
            session_id: Session ID to validate
            tt_chain_token: Optional TikTok chain token
            
        Returns:
            True if cookies are valid, False otherwise
        """
        import requests
        
        try:
            # Make a simple request to TikTok's API to check if session is valid
            # Using the user info endpoint
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            }
            cookies = {
                "sessionid": session_id
            }
            if tt_chain_token:
                cookies["tt_chain_token"] = tt_chain_token
            
            # Try to access a page that requires authentication
            response = requests.get(
                "https://www.tiktok.com/api/user/detail/",
                headers=headers,
                cookies=cookies,
                timeout=10
            )
            
            # If we get a response without error, cookies are likely valid
            return response.status_code in [200, 302]
            
        except Exception as e:
            logger.debug(f"Cookie validation request failed: {e}")
            return False


class FacebookCredentialFlow(CredentialFlow):
    """
    Facebook credential flow for Graph API access with app credentials and page token automation.
    
    Handles browser-based navigation to developers.facebook.com to extract app credentials,
    then uses Graph API to obtain a long-lived page access token for video uploads.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("facebook", config)
        self.developers_url = "https://developers.facebook.com"
        self.graph_api_version = "v18.0"
        self.graph_api_url = f"https://graph.facebook.com/{self.graph_api_version}"

        # OAuth-based user authentication (recommended).
        # This supports selecting pages across accounts, as long as the logged-in user
        # has a role on the target page.
        self.oauth_dialog_url = f"https://www.facebook.com/{self.graph_api_version}/dialog/oauth"
        self.oauth_scope = ",".join(
            [
                "pages_show_list",
                "pages_read_engagement",
                "pages_manage_posts",
            ]
        )
        self.callback_port = int(self.config.get("oauth_callback_port", 8081))
        self.redirect_uri = self.config.get(
            "oauth_redirect_uri",
            f"http://localhost:{self.callback_port}/oauth/facebook",
        )

        default_system_browser = False
        config_browser_flag = config.get("use_system_browser")
        if config_browser_flag is None:
            self.use_system_browser = default_system_browser
        else:
            self.use_system_browser = bool(config_browser_flag)

        self.oauth_state = None
        self._server = None
        self._server_thread = None

        self.prepare_called = False

        self.app_secret_path = self.config.get("app_secret_path", "secrets/facebook_app_secret.txt")
        self.access_token_path = self.config.get("access_token_path", "secrets/facebook_access_token.txt")
        self.user_access_token_path = self.config.get(
            "user_access_token_path",
            "secrets/facebook_user_access_token.txt",
        )

        self.app_secret_file: Optional[Path] = None
        self.access_token_file: Optional[Path] = None
        self.user_access_token_file: Optional[Path] = None

    def _resolve_project_path(self, path_value: Union[str, Path]) -> Path:
        path = Path(path_value).expanduser()
        if path.is_absolute():
            return path
        project_root = Path(__file__).resolve().parent.parent
        return (project_root / path).resolve()

    def prepare(self) -> bool:
        """Prepare Facebook credential flow."""
        self.prepare_called = True
        self._emit_event("flow_prepare", {"step": "validating_config"})

        self.app_secret_path = self.config.get("app_secret_path", self.app_secret_path)
        self.access_token_path = self.config.get("access_token_path", self.access_token_path)
        self.user_access_token_path = self.config.get("user_access_token_path", self.user_access_token_path)

        try:
            self.app_secret_file = self._resolve_project_path(self.app_secret_path)
            self.app_secret_file.parent.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.result.error_message = f"Failed to create app secret directory: {e}"
            self.result.error_category = "file_system"
            return False

        try:
            self.access_token_file = self._resolve_project_path(self.access_token_path)
            self.access_token_file.parent.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.result.error_message = f"Failed to create access token directory: {e}"
            self.result.error_category = "file_system"
            return False

        try:
            self.user_access_token_file = self._resolve_project_path(self.user_access_token_path)
            self.user_access_token_file.parent.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.result.error_message = f"Failed to create user token directory: {e}"
            self.result.error_category = "file_system"
            return False

        self._emit_event(
            "flow_prepare",
            {
                "step": "config_validated",
                "app_secret_path": self.app_secret_path,
                "access_token_path": self.access_token_path,
                "user_access_token_path": self.user_access_token_path,
            },
        )
        return True

    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """Execute Facebook credential flow.

        By default this flow uses the standard Facebook Login OAuth dialog to obtain
        a user access token, then mints a page access token for the configured page.

        This supports cross-account uploads as long as the logged-in user has a role
        on the target page.
        """
        import datetime

        use_graph_api_explorer = bool(self.config.get("use_graph_api_explorer", False))

        try:
            app_id = _coerce_to_str(self.config.get("app_id"))
            app_secret = _coerce_to_str(self.config.get("app_secret"))

            if not app_secret and self.app_secret_file and self.app_secret_file.exists():
                try:
                    stored_secret = self.app_secret_file.read_text(encoding="utf-8").strip()
                    if stored_secret:
                        app_secret = stored_secret
                        self._emit_event("flow_run", {"step": "app_secret_loaded_from_file"})
                except Exception:
                    pass

            needs_developer_portal = use_graph_api_explorer or not app_id or not app_secret
            if needs_developer_portal:
                self._emit_event("flow_run", {"step": "navigating_to_developers"})
                page.goto(f"{self.developers_url}/apps", wait_until="networkidle", timeout=30000)
                page.wait_for_load_state("domcontentloaded")

                if self._detect_facebook_error_page(page):
                    raise RuntimeError(
                        "Facebook showed an error page. Please try again later or check your network connection."
                    )

                self._wait_for_login(page)

                if app_id:
                    self._emit_event("flow_run", {"step": "using_configured_app", "app_id": app_id})
                    page.goto(f"{self.developers_url}/apps/{app_id}/dashboard/")
                    page.wait_for_load_state()
                else:
                    self._emit_event(
                        "flow_run",
                        {
                            "step": "awaiting_app_selection",
                            "message": "Select an app (or create one) and open its dashboard to continue.",
                        },
                    )
                    page.wait_for_url("**/apps/*/dashboard/**", timeout=300000)
                    app_id = self._extract_app_id_from_url(page.url)
                    if not app_id:
                        raise RuntimeError("Could not determine the Facebook app ID from the dashboard URL")
                    self._emit_event("flow_run", {"step": "app_id_extracted", "app_id": app_id})

                if not app_secret:
                    app_secret = self._retrieve_app_secret_via_ui(page, app_id)

                if not app_secret:
                    raise RuntimeError("Unable to obtain Facebook app secret")

            if not app_id or not app_secret:
                raise RuntimeError("Facebook app_id/app_secret are required to continue")

            if use_graph_api_explorer:
                user_token = self._collect_user_access_token(page, app_id)
                if not user_token:
                    raise RuntimeError("Timed out waiting for a user access token from Graph API Explorer")
            else:
                user_token = self._collect_user_access_token_via_oauth(page, context, app_id, app_secret)

            if not user_token:
                raise RuntimeError("Failed to obtain a Facebook user access token")

            self._emit_event("flow_run", {"step": "exchanging_user_token"})
            long_lived_user_token = self._exchange_for_long_lived_user_token(app_id, app_secret, user_token)
            self._emit_event("flow_run", {"step": "long_lived_user_token_obtained"})

            pages = self._fetch_user_pages(long_lived_user_token)
            if not pages:
                raise RuntimeError(
                    "No Facebook pages found for this account. Verify page access and that the token includes pages_show_list."
                )

            sanitized_pages = [
                {
                    "id": str(p.get("id", "")),
                    "name": p.get("name", ""),
                    "tasks": [task for task in (p.get("tasks") or [])],
                }
                for p in pages
            ]
            self._emit_event("flow_run", {"step": "pages_fetched", "pages": sanitized_pages})

            configured_page_id = _coerce_to_str(self.config.get("page_id"))
            configured_page_name = _coerce_to_str(self.config.get("page_name"))

            selected_page = None
            if configured_page_id:
                selected_page = next((p for p in pages if str(p.get("id")) == configured_page_id), None)
            elif configured_page_name:
                selected_page = next(
                    (
                        p
                        for p in pages
                        if (p.get("name") or "").strip().lower() == configured_page_name.lower()
                    ),
                    None,
                )

            if not selected_page:
                if len(pages) == 1:
                    selected_page = pages[0]
                else:
                    self._emit_event(
                        "flow_run",
                        {
                            "step": "page_selection_required",
                            "message": "Multiple pages detected. Specify the desired page_id in the Upload configuration.",
                            "pages": sanitized_pages,
                        },
                    )
                    raise RuntimeError("Multiple pages found. Set the Facebook page_id in your configuration and retry.")

            page_id = str(selected_page.get("id"))
            page_name = selected_page.get("name", "")
            self._emit_event("flow_run", {"step": "page_selected", "page_id": page_id, "page_name": page_name})

            # Note: Permission validation is not performed here as the 'perms' field is deprecated.
            # The OAuth flow ensures the user grants the required scopes (pages_show_list, pages_manage_posts, pages_read_engagement).
            # If permissions are insufficient, the upload will fail with a clear error message.

            page_access_token = selected_page.get("access_token")
            if not page_access_token:
                page_access_token = self._fetch_page_access_token(page_id, long_lived_user_token)

            if not page_access_token:
                raise RuntimeError("Failed to retrieve a page access token from the Graph API")

            access_token_updated_at = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"

            return {
                "app_id": app_id,
                "app_secret": app_secret,
                "user_access_token": long_lived_user_token,
                "page_access_token": page_access_token,
                "page_id": page_id,
                "page_name": page_name,
                "access_token_updated_at": access_token_updated_at,
            }

        except Exception as e:
            raise RuntimeError(f"Facebook credential flow failed: {e}")
        finally:
            self.cleanup()

    def cleanup(self) -> None:
        """Clean up OAuth callback server resources."""
        if not self._server:
            return

        server = self._server
        server_thread = self._server_thread

        def _shutdown_server() -> None:
            try:
                server.shutdown()
            except Exception as exc:
                logger.debug("Facebook OAuth server shutdown error: %s", exc)

        try:
            shutdown_thread = threading.Thread(target=_shutdown_server, daemon=True)
            shutdown_thread.start()
            shutdown_thread.join(timeout=2)

            if server_thread:
                server_thread.join(timeout=2)

            try:
                server.server_close()
            except Exception as exc:
                logger.debug("Facebook OAuth server close error: %s", exc)
        finally:
            self._server = None
            self._server_thread = None

    def _is_port_available(self, port: int) -> bool:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.bind(("localhost", port))
            sock.close()
            return True
        except OSError:
            return False

    def _start_callback_server(self) -> tuple:
        """Start HTTP server for OAuth callback."""
        if self._server:
            self.cleanup()

        try:
            server = ThreadingHTTPServer(("localhost", self.callback_port), FacebookCallbackHandler)
            server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if hasattr(server, "daemon_threads"):
                server.daemon_threads = True

            server_thread = threading.Thread(
                target=server.serve_forever,
                kwargs={"poll_interval": 0.25},
                daemon=True,
            )
            server_thread.start()

            self._server = server
            self._server_thread = server_thread
            self._emit_event("flow_run", {"step": "callback_server_started", "port": self.callback_port})
            return server, server_thread
        except Exception as e:
            raise RuntimeError(f"Failed to start OAuth callback server: {e}")

    def _wait_for_callback(self, timeout: int = 300) -> tuple:
        logger.info("Facebook OAuth callback wait: timeout=%ss", timeout)
        self._emit_event(
            "flow_run",
            {
                "step": "waiting_for_oauth_callback",
                "timeout_seconds": timeout,
                "redirect_uri": self.redirect_uri,
            },
        )

        start_time = time.time()
        last_progress_log = start_time

        while time.time() - start_time < timeout:
            if self._cancelled:
                return None, "cancelled", None

            if FacebookCallbackHandler.oauth_error:
                error = FacebookCallbackHandler.oauth_error
                FacebookCallbackHandler.oauth_error = None
                FacebookCallbackHandler.oauth_event.clear()
                return None, error, None

            if FacebookCallbackHandler.oauth_code:
                code = FacebookCallbackHandler.oauth_code
                state = FacebookCallbackHandler.oauth_state
                FacebookCallbackHandler.oauth_code = None
                FacebookCallbackHandler.oauth_state = None
                FacebookCallbackHandler.oauth_event.clear()
                return code, None, state

            try:
                FacebookCallbackHandler.oauth_event.wait(timeout=0.5)
            except Exception:
                time.sleep(0.5)

            current_time = time.time()
            if current_time - last_progress_log >= 30:
                elapsed = int(current_time - start_time)
                remaining = max(0, int(timeout - elapsed))
                logger.debug(
                    "Facebook OAuth callback wait: still waiting (%ss elapsed, %ss remaining)",
                    elapsed,
                    remaining,
                )
                self._emit_event(
                    "flow_run",
                    {
                        "step": "waiting_for_oauth_callback",
                        "elapsed_seconds": elapsed,
                        "remaining_seconds": remaining,
                        "last_request_path": FacebookCallbackHandler.last_request_path,
                    },
                )
                last_progress_log = current_time

        logger.warning(
            "Facebook OAuth callback wait: timed out after %ss (last_request_path=%s)",
            int(time.time() - start_time),
            FacebookCallbackHandler.last_request_path,
        )
        return None, None, None

    def _exchange_oauth_code_for_user_token(self, app_id: str, app_secret: str, code: str) -> str:
        import requests

        response = requests.get(
            f"{self.graph_api_url}/oauth/access_token",
            params={
                "client_id": app_id,
                "redirect_uri": self.redirect_uri,
                "client_secret": app_secret,
                "code": code,
            },
            timeout=10,
        )
        response.raise_for_status()
        data = response.json() or {}
        return data.get("access_token", "")

    def _collect_user_access_token_via_oauth(self, page: Page, context: BrowserContext, app_id: str, app_secret: str) -> str:
        """Use Facebook Login OAuth dialog to get a user access token."""
        if not self._is_port_available(self.callback_port):
            raise RuntimeError(
                f"Port {self.callback_port} is not available for OAuth callback. Set oauth_callback_port in config."
            )

        self._emit_event(
            "flow_run",
            {
                "step": "oauth_start",
                "redirect_uri": self.redirect_uri,
                "scope": self.oauth_scope,
                "message": (
                    "If you see a redirect_uri error, add this URL to your app's Valid OAuth Redirect URIs in Facebook Developer settings."
                ),
            },
        )

        FacebookCallbackHandler.oauth_code = None
        FacebookCallbackHandler.oauth_error = None
        FacebookCallbackHandler.oauth_state = None
        FacebookCallbackHandler.last_request_path = None
        FacebookCallbackHandler.oauth_event.clear()

        self.oauth_state = secrets.token_urlsafe(16)
        self._start_callback_server()

        auth_params = {
            "client_id": app_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "state": self.oauth_state,
            "scope": self.oauth_scope,
            "auth_type": "rerequest",
            "return_scopes": "true",
        }
        auth_url = f"{self.oauth_dialog_url}?" + urlencode(auth_params)

        used_system_browser = False

        oauth_context = None
        oauth_page = None
        try:
            browser = getattr(context, "browser", None)
            if browser:
                oauth_context = browser.new_context()
                oauth_page = oauth_context.new_page()
            else:
                oauth_page = context.new_page()
        except Exception:
            oauth_page = page

        try:
            if self.use_system_browser:
                try:
                    opened = webbrowser.open(auth_url, new=1, autoraise=True)
                    if opened:
                        used_system_browser = True
                        self._emit_event(
                            "flow_run",
                            {
                                "step": "system_browser_opened",
                                "message": (
                                    "Complete Facebook sign-in in your default browser. "
                                    "A Playwright browser tab will also open as a fallback."
                                ),
                                "url": auth_url,
                            },
                        )
                except Exception:
                    used_system_browser = False

            try:
                oauth_page.goto(auth_url)
                oauth_page.wait_for_load_state()
                try:
                    oauth_page.bring_to_front()
                except Exception:
                    pass

                self._emit_event(
                    "flow_run",
                    {
                        "step": "waiting_for_user_authorization",
                        "mode": "playwright",
                        "message": "Sign in to Facebook in the Playwright window and approve access.",
                    },
                )
            except Exception as exc:
                if not used_system_browser:
                    raise
                self._emit_event(
                    "flow_run",
                    {
                        "step": "oauth_playwright_failed",
                        "message": f"Could not open Playwright OAuth window: {exc}",
                    },
                )

            code, error, state = self._wait_for_callback(timeout=300)
            if error == "cancelled":
                raise RuntimeError("Facebook OAuth flow was cancelled")
            if error:
                raise RuntimeError(f"User denied authorization: {error}")

            if not code:
                raise RuntimeError(
                    "OAuth flow timeout: no authorization code received within 5 minutes.\n\n"
                    f"Expected redirect URI: {self.redirect_uri}\n"
                    f"Last callback request: {FacebookCallbackHandler.last_request_path or 'none'}\n\n"
                    "Troubleshooting:\n"
                    f"• Ensure port {self.callback_port} is not blocked by a firewall\n"
                    "• Verify the redirect URI is listed under 'Valid OAuth Redirect URIs' in your Facebook app\n"
                    "• Retry the flow and complete approval promptly"
                )

            if state and self.oauth_state and state != self.oauth_state:
                raise RuntimeError("OAuth state mismatch. Please retry the authorization flow.")

            self._emit_event(
                "flow_run",
                {
                    "step": "oauth_callback_received",
                    "last_request_path": FacebookCallbackHandler.last_request_path,
                    "used_system_browser": used_system_browser,
                },
            )

            user_token = self._exchange_oauth_code_for_user_token(app_id, app_secret, code)
            if not user_token:
                raise RuntimeError("OAuth token exchange did not return an access token")

            self._emit_event(
                "flow_run",
                {
                    "step": "oauth_complete",
                    "used_system_browser": used_system_browser,
                },
            )

            return user_token

        finally:
            if oauth_context:
                try:
                    oauth_context.close()
                except Exception:
                    pass
            elif oauth_page is not None and oauth_page is not page:
                try:
                    oauth_page.close()
                except Exception:
                    pass

    def _detect_facebook_error_page(self, page: Page) -> bool:
        """
        Detect if Facebook is showing a generic error page.
        
        Returns:
            True if error page detected, False otherwise
        """
        try:
            # Common error indicators on Facebook pages
            error_indicators = [
                'text="Sorry, something went wrong"',
                'text="Sorry, this content isn\'t available right now"',
                'text="Something went wrong"',
                'h1:has-text("Sorry")',
                'div:has-text("We\'re working on getting this fixed")',
            ]
            
            for selector in error_indicators:
                try:
                    locator = page.locator(selector)
                    if locator.count() > 0:
                        return True
                except Exception:
                    continue
            
            # Check page title
            try:
                title = page.title()
                if title and ("error" in title.lower() or "sorry" in title.lower()):
                    return True
            except Exception:
                pass
            
            return False
        except Exception:
            return False
    
    def _wait_for_login(self, page: Page, timeout_seconds: int = 300) -> None:
        """Wait for Facebook Developers login, emitting MFA instructions as needed."""
        login_selectors = ['a[href*="/apps"]', 'div[aria-label="Account"]', '[data-testid="nav_menu_header"]']
        challenge_selectors = [
            'input[name="approvals_code"]',
            'input#approvals_code',
            'input[name="code"]',
            '[data-testid="captcha_enter_code"]',
            'input[aria-label*="code"]'
        ]
        start_time = time.time()
        challenge_notified = False
        last_mfa_message_time = 0
        
        while time.time() - start_time < timeout_seconds:
            if self._cancelled:
                raise RuntimeError("Facebook credential flow was cancelled")
            for selector in login_selectors:
                try:
                    locator = page.locator(selector)
                    if locator.count() > 0 and locator.first.is_visible():
                        self._emit_event("flow_run", {"step": "login_detected", "selector": selector})
                        self._emit_event("flow_run", {"step": "login_complete"})
                        return
                except Exception:
                    continue
            if not challenge_notified:
                for selector in challenge_selectors:
                    try:
                        challenge = page.locator(selector)
                        if challenge.count() > 0 and challenge.first.is_visible():
                            last_mfa_message_time = time.time()
                            self._emit_event(
                                "flow_run",
                                {
                                    "step": "mfa_challenge_detected",
                                    "message": (
                                        "Two-factor authentication detected. Approve the login request or enter the security code "
                                        "in the Facebook window. Once verification completes, the automation will continue automatically."
                                    )
                                }
                            )
                            challenge_notified = True
                            break
                    except Exception:
                        continue
            else:
                if time.time() - last_mfa_message_time > 30:
                    last_mfa_message_time = time.time()
                    self._emit_event(
                        "flow_run",
                        {
                            "step": "waiting_for_mfa_completion",
                            "message": "Still waiting for Facebook to confirm two-factor authentication. Complete the challenge to continue."
                        }
                    )
            page.wait_for_timeout(1000)
        raise RuntimeError("Login timeout: Could not detect successful authentication on developers.facebook.com")
    
    def _extract_app_id_from_url(self, url: str) -> str:
        """Extract Facebook app ID from a dashboard URL."""
        if "/apps/" not in url:
            return ""
        try:
            return url.split("/apps/")[1].split("/")[0]
        except Exception:
            return ""
    
    def _retrieve_app_secret_via_ui(self, page: Page, app_id: str) -> str:
        """Navigate to settings/basic and extract the app secret."""
        self._emit_event("flow_run", {"step": "navigating_to_settings"})
        page.goto(f"{self.developers_url}/apps/{app_id}/settings/basic/")
        page.wait_for_load_state()
        page.wait_for_timeout(2000)
        
        show_button_selectors = [
            'button:has-text("Show")',
            'a:has-text("Show")',
            '[data-testid="app-secret-show-button"]',
            '[data-testid="app-secret-reveal-button"]'
        ]
        for selector in show_button_selectors:
            try:
                locator = page.locator(selector)
                if locator.count() > 0:
                    locator.first.click()
                    page.wait_for_timeout(500)
                    break
            except Exception:
                continue
        
        secret_selectors = [
            'input[name="app_secret"]',
            'input[id="app_secret"]',
            'input[data-testid="app-secret-value"]',
            '[data-testid="app-secret-value"]'
        ]
        for selector in secret_selectors:
            try:
                locator = page.locator(selector)
                if locator.count() > 0:
                    try:
                        value = locator.first.input_value().strip()
                    except Exception:
                        value = (locator.first.text_content() or "").strip()
                    if value:
                        self._emit_event("flow_run", {"step": "app_secret_extracted"})
                        return value
            except Exception:
                continue
        
        try:
            script = dedent(
                """\
                () => {
                  const el = document.querySelector('input[name="app_secret"], input#app_secret, input[data-testid="app-secret-value"], [data-testid="app-secret-value"]');
                  if (!el) return '';
                  return el.value || el.textContent || '';
                }
                """
            )
            secret_value = page.evaluate(script)
            if secret_value and secret_value.strip():
                self._emit_event("flow_run", {"step": "app_secret_extracted"})
                return secret_value.strip()
        except Exception:
            pass
        
        self._emit_event(
            "flow_run",
            {
                "step": "manual_secret_required",
                "message": "Could not automatically reveal the App Secret. Copy it manually and update your configuration."
            }
        )
        return ""
    
    def _collect_user_access_token(self, page: Page, app_id: str) -> str:
        """Guide the user through Graph API Explorer to capture a user access token."""
        explorer_url = f"{self.developers_url}/tools/explorer/{app_id}/"
        page.goto(explorer_url)
        page.wait_for_load_state()
        page.wait_for_timeout(2000)
        
        self._emit_event(
                            "flow_run",
                            {
                                "step": "awaiting_token_generation",
                                "message": (
                                    "In Graph API Explorer, choose your app and click 'Get User Access Token'. "
                                    "Enable 'pages_show_list', 'pages_manage_posts', and 'pages_read_engagement', "
                                    "approve prompts, then click 'Generate Access Token'."
                                )
                            }
                        )
        
        token_selectors = [
            'input[placeholder*="Access Token"]',
            'input[name="access_token"]',
            'textarea[placeholder*="Access Token"]',
            '#access_token'
        ]
        
        start_time = time.time()
        timeout_seconds = 300
        while time.time() - start_time < timeout_seconds:
            if self._cancelled:
                raise RuntimeError("Facebook credential flow was cancelled")
            for selector in token_selectors:
                try:
                    locator = page.locator(selector)
                    if locator.count() > 0:
                        token_value = ""
                        try:
                            token_value = locator.first.input_value().strip()
                        except Exception:
                            token_value = (locator.first.text_content() or "").strip()
                        if token_value:
                            self._emit_event("flow_run", {"step": "user_token_captured"})
                            return token_value
                except Exception:
                    continue
            page.wait_for_timeout(1000)
        return ""
    
    def _exchange_for_long_lived_user_token(self, app_id: str, app_secret: str, user_token: str) -> str:
        """Exchange a user token for a long-lived user token."""
        import requests
        
        try:
            response = requests.get(
                f"{self.graph_api_url}/oauth/access_token",
                params={
                    "grant_type": "fb_exchange_token",
                    "client_id": app_id,
                    "client_secret": app_secret,
                    "fb_exchange_token": user_token
                },
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            long_token = data.get("access_token")
            if not long_token:
                raise RuntimeError("Graph API did not return a long-lived user access token")
            return long_token
        except requests.exceptions.HTTPError as e:
            # Log the actual Facebook error response for better debugging
            error_detail = ""
            try:
                error_data = e.response.json()
                if "error" in error_data:
                    error_info = error_data["error"]
                    error_detail = f" - {error_info.get('message', 'Unknown error')} (Code: {error_info.get('code', 'N/A')})"
            except Exception:
                error_detail = f" - HTTP {e.response.status_code}"
            
            logger.error(f"Failed to exchange user access token for long-lived token: {e}{error_detail}")
            raise RuntimeError(f"Failed to exchange user access token: {e}{error_detail}")
        except Exception as e:
            logger.error(f"Failed to exchange user access token: {e}")
            raise RuntimeError(f"Failed to exchange user access token: {e}")
    
    def _fetch_user_pages(self, user_token: str) -> list:
        """Fetch user's Facebook pages using Graph API."""
        import requests
        
        try:
            response = requests.get(
                f"{self.graph_api_url}/me/accounts",
                params={
                    "access_token": user_token,
                    "fields": "id,name,access_token,tasks",
                },
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            
            return data.get("data", [])
        except requests.exceptions.HTTPError as e:
            # Log the actual Facebook error response for better debugging
            error_detail = ""
            try:
                error_data = e.response.json()
                if "error" in error_data:
                    error_info = error_data["error"]
                    error_detail = f" - {error_info.get('message', 'Unknown error')} (Code: {error_info.get('code', 'N/A')})"
            except Exception:
                error_detail = f" - HTTP {e.response.status_code}"
            
            logger.error(f"Failed to fetch Facebook pages: {e}{error_detail}")
            raise RuntimeError(f"Failed to fetch user pages: {e}{error_detail}")
        except Exception as e:
            logger.error(f"Failed to fetch Facebook pages: {e}")
            raise RuntimeError(f"Failed to fetch user pages: {e}")
    
    def _fetch_page_access_token(self, page_id: str, user_token: str) -> str:
        """Retrieve the page access token using a long-lived user token."""
        import requests
        
        try:
            response = requests.get(
                f"{self.graph_api_url}/{page_id}",
                params={
                    "fields": "access_token,name,id",
                    "access_token": user_token
                },
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            return data.get("access_token", "")
        except requests.exceptions.HTTPError as e:
            # Log the actual Facebook error response for better debugging
            error_detail = ""
            try:
                error_data = e.response.json()
                if "error" in error_data:
                    error_info = error_data["error"]
                    error_detail = f" - {error_info.get('message', 'Unknown error')} (Code: {error_info.get('code', 'N/A')})"
            except Exception:
                error_detail = f" - HTTP {e.response.status_code}"
            
            logger.error(f"Failed to fetch page access token for page {page_id}: {e}{error_detail}")
            raise RuntimeError(f"Failed to fetch page access token: {e}{error_detail}")
        except Exception as e:
            logger.error(f"Failed to fetch page access token for page {page_id}: {e}")
            raise RuntimeError(f"Failed to fetch page access token: {e}")
    
    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Persist Facebook credentials."""
        self._emit_event("flow_persist", {"step": "saving_credentials"})
        
        app_id = _coerce_to_str(credentials.get("app_id"))
        app_secret = _coerce_to_str(credentials.get("app_secret"))
        page_access_token = _coerce_to_str(credentials.get("page_access_token"))
        page_id = _coerce_to_str(credentials.get("page_id"))
        page_name = _coerce_to_str(credentials.get("page_name", ""))
        access_token_updated_at = _coerce_to_str(credentials.get("access_token_updated_at", ""))
        
        if not app_id or not app_secret:
            raise RuntimeError("Missing app_id or app_secret in credentials")
        
        if not page_access_token:
            raise RuntimeError("Missing page_access_token in credentials")
        
        app_secret_file = self.app_secret_file or self._resolve_project_path(self.app_secret_path)
        if atomic_write_file(app_secret_file, app_secret):
            self.result.secret_files[str(app_secret_file)] = app_secret
            self._emit_event("flow_persist", {"step": "app_secret_saved", "path": str(app_secret_file)})
        else:
            raise RuntimeError(f"Failed to write app_secret to {app_secret_file}")

        access_token_file = self.access_token_file or self._resolve_project_path(self.access_token_path)
        if atomic_write_file(access_token_file, page_access_token):
            self.result.secret_files[str(access_token_file)] = page_access_token
            self._emit_event("flow_persist", {"step": "access_token_saved", "path": str(access_token_file)})
        else:
            raise RuntimeError(f"Failed to write page access token to {access_token_file}")

        user_access_token = _coerce_to_str(credentials.get("user_access_token"))
        if user_access_token:
            user_access_token_file = self.user_access_token_file or self._resolve_project_path(
                self.user_access_token_path
            )
            if atomic_write_file(user_access_token_file, user_access_token):
                self.result.secret_files[str(user_access_token_file)] = user_access_token
                self._emit_event(
                    "flow_persist",
                    {"step": "user_access_token_saved", "path": str(user_access_token_file)},
                )
            else:
                raise RuntimeError(f"Failed to write user access token to {user_access_token_file}")

        config_updates = {
            "upload": {
                "facebook": {
                    "app_id": app_id,
                    "app_secret": "",  # Clear from config for security
                    "app_secret_path": self.app_secret_path,
                    "access_token_path": self.access_token_path,
                    "user_access_token_path": self.user_access_token_path,
                    "page_id": page_id,
                    "page_name": page_name,
                    "access_token_updated_at": access_token_updated_at,
                    "enabled": True,
                }
            }
        }

        self._emit_event("flow_persist", {"step": "config_prepared"})
        return config_updates


class InstagramCredentialFlow(CredentialFlow):
    """
    Instagram credential flow that leverages existing Facebook credentials.
    
    Retrieves Instagram business account information using the Facebook Graph API
    and obtains long-lived access tokens for Instagram content publishing.
    
    This flow assumes Facebook app credentials and page tokens already exist.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("instagram", config)
        self.graph_api_version = "v18.0"
        self.graph_api_url = f"https://graph.facebook.com/{self.graph_api_version}"
        self.prepare_called = False
        self.auth_token_file: Optional[Path] = None
        self.facebook_config: Dict[str, Any] = {}
    
    def prepare(self) -> bool:
        """Prepare Instagram credential flow."""
        self.prepare_called = True
        self._emit_event("flow_prepare", {"step": "validating_config"})
        
        # Ensure auth_token directory exists
        auth_token_path_str = self.config.get("auth_token_path", "secrets/instagram_auth_token.txt")
        self.auth_token_file = Path(auth_token_path_str)
        try:
            self.auth_token_file.parent.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.result.error_message = f"Failed to create auth token directory: {e}"
            self.result.error_category = "file_system"
            return False
        
        # Ensure secrets directory exists
        try:
            Path("secrets").mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.result.error_message = f"Failed to create secrets directory: {e}"
            self.result.error_category = "file_system"
            return False
        
        self._emit_event("flow_prepare", {"step": "config_validated"})
        return True
    
    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """
        Execute Instagram credential flow.
        
        This flow retrieves Instagram business account information from the
        Facebook Graph API using existing Facebook credentials.
        """
        import datetime
        
        self._emit_event("flow_run", {"step": "loading_facebook_credentials"})
        
        # Load Facebook credentials from the config or files
        # The Facebook flow should have already set these up
        from config.manager import ConfigManager
        from utils.settings import config_manager as global_config_manager
        
        config_manager = global_config_manager
        if not config_manager:
            config_manager = ConfigManager()
            config_manager.load()
        
        # Get Facebook configuration
        upload_config = config_manager.get_module("upload") or {}
        self.facebook_config = upload_config.get("facebook", {})
        
        if not self.facebook_config:
            raise RuntimeError(
                "Facebook configuration not found. Please complete Facebook credential automation first."
            )
        
        # Read Facebook credentials
        app_id = _coerce_to_str(self.facebook_config.get("app_id"))
        app_secret_path = self.facebook_config.get("app_secret_path", "secrets/facebook_app_secret.txt")
        page_access_token_path = self.facebook_config.get("access_token_path", "secrets/facebook_access_token.txt")
        page_id = _coerce_to_str(self.facebook_config.get("page_id"))
        
        if not app_id:
            raise RuntimeError("Facebook app_id not configured. Complete Facebook automation first.")
        
        if not page_id:
            raise RuntimeError("Facebook page_id not configured. Complete Facebook automation first.")
        
        # Read app_secret from file
        app_secret = self._read_secret_file(app_secret_path)
        if not app_secret:
            raise RuntimeError(f"Facebook app_secret not found at {app_secret_path}")
        
        # Read page access token from file
        page_access_token = self._read_secret_file(page_access_token_path)
        if not page_access_token:
            raise RuntimeError(f"Facebook page access token not found at {page_access_token_path}")
        
        self._emit_event("flow_run", {"step": "facebook_credentials_loaded"})
        
        # Fetch connected Instagram account from Facebook page
        self._emit_event("flow_run", {"step": "fetching_instagram_account"})
        ig_account = self._fetch_instagram_account(page_id, page_access_token)
        
        if not ig_account:
            # Log and emit event about missing account
            logger.warning("No Instagram business account found connected to Facebook page")
            self._emit_event("flow_run", {
                "step": "instagram_account_not_found",
                "message": "No Instagram business account connected to your Facebook page. "
                          "Please connect an Instagram business account to your Facebook page, "
                          "or provide your Instagram Business Account ID and access token manually."
            })
            
            # Try manual credential entry as fallback
            manual_creds = self._prompt_for_manual_instagram_creds(page, context, app_id, app_secret)
            
            if manual_creds:
                # Validate the provided credentials
                self._emit_event("flow_run", {"step": "validating_manual_credentials"})
                if not self._validate_instagram_token(
                    manual_creds.get("business_account_id"),
                    manual_creds.get("auth_token")
                ):
                    raise RuntimeError(
                        "Manual Instagram credentials validation failed. "
                        "Please check the business account ID and access token and try again."
                    )
                
                logger.info("Manual Instagram credentials validated successfully")
                self._emit_event("flow_run", {
                    "step": "manual_credentials_validated",
                    "business_account_id": manual_creds.get("business_account_id")
                })
                
                # Use manual credentials
                ig_business_account_id = manual_creds.get("business_account_id")
                ig_username = manual_creds.get("username", "")
                instagram_token = manual_creds.get("auth_token")
            else:
                raise RuntimeError(
                    "No Instagram business account connected to this Facebook page. "
                    "Connect an Instagram business account to your Facebook page and try again, "
                    "or provide your Instagram Business Account ID and access token manually."
                )
        else:
            ig_business_account_id = ig_account.get("id")
            ig_username = ig_account.get("username", "")
        
        if not ig_business_account_id:
            raise RuntimeError("Failed to retrieve Instagram business account ID")
        
        self._emit_event("flow_run", {
            "step": "instagram_account_found",
            "account_id": ig_business_account_id,
            "username": ig_username
        })
        
        # Attempt to exchange token for a long-lived Instagram token
        self._emit_event("flow_run", {"step": "exchanging_instagram_token"})
        instagram_token = self._exchange_for_long_lived_instagram_token(page_access_token, app_secret)
        
        if not instagram_token:
            instagram_token = page_access_token
        
        # Validate the token works with Instagram API
        self._emit_event("flow_run", {"step": "validating_instagram_token"})
        if not self._validate_instagram_token(ig_business_account_id, instagram_token):
            raise RuntimeError("Instagram token validation failed. Check permissions.")
        
        auth_token_updated_at = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
        
        return {
            "business_account_id": ig_business_account_id,
            "username": ig_username,
            "auth_token": instagram_token,
            "auth_token_updated_at": auth_token_updated_at
        }
    
    def _read_secret_file(self, file_path: str) -> str:
        """Read secret from file."""
        try:
            path = Path(file_path)
            if path.exists():
                return path.read_text(encoding="utf-8").strip()
        except Exception as e:
            logger.debug(f"Failed to read secret file {file_path}: {e}")
        return ""
    
    def _prompt_for_manual_instagram_creds(
        self,
        page: Page,
        context: BrowserContext,
        app_id: str,
        app_secret: str,
        page_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Prompt user for manual Instagram credentials when no connected account is found.
        
        This method provides instructions to the user and allows them to input
        their Instagram Business Account ID and access token directly.
        
        Args:
            page: Playwright Page object (for browser interaction)
            context: Playwright BrowserContext object
            app_id: Facebook app ID
            app_secret: Facebook app secret
            
        Returns:
            Dictionary with business_account_id and auth_token, or None if cancelled
        """
        import time
        
        logger.info("Initiating manual Instagram credential entry fallback")
        self._emit_event("flow_run", {
            "step": "manual_credential_fallback",
            "message": "Please follow these steps to provide Instagram credentials manually:"
        })
        
        # Emit detailed guidance
        self._emit_event("flow_run", {
            "step": "manual_instructions",
            "instructions": [
                "1. Go to https://developers.facebook.com and log in",
                "2. Select your app and go to 'Graph API Explorer'",
                "3. Select your Facebook User Token with pages_show_list permission",
                "4. Make a GET request to /me/accounts to find your page ID",
                "5. Make a GET request to /{page_id}?fields=instagram_business_account to find your Instagram Business Account ID",
                "6. Use the page access token or exchange it for an Instagram access token",
                "Alternatively, visit https://business.instagram.com to link your Instagram account to your Facebook page"
            ]
        })
        
        # Try to navigate to helpful resources in the browser
        try:
            self._emit_event("flow_run", {"step": "opening_instagram_resources"})
            
            # Navigate to Facebook Developers Graph API Explorer as a resource
            page.goto("https://developers.facebook.com/tools/explorer/")
            page.wait_for_load_state()
            
            self._emit_event("flow_run", {
                "step": "browser_opened",
                "url": page.url,
                "message": "A browser window has been opened with Facebook Developer tools. "
                          "Use this to find your Instagram Business Account ID."
            })
        except Exception as e:
            logger.debug(f"Could not open browser resources: {e}")
            self._emit_event("flow_run", {
                "step": "browser_resources_unavailable",
                "message": "Could not open browser automatically. Please visit "
                          "https://developers.facebook.com/tools/explorer/ manually."
            })
        
        # Emit event requesting manual input
        self._emit_event("flow_run", {
            "step": "requesting_manual_credentials",
            "input_type": "instagram_manual_credentials",
            "fields": [
                {
                    "name": "business_account_id",
                    "description": "Your Instagram Business Account ID (e.g., 1784140XXXXX)",
                    "required": True
                },
                {
                    "name": "auth_token",
                    "description": "Your Instagram access token (can use Facebook page access token)",
                    "required": True
                },
                {
                    "name": "username",
                    "description": "Your Instagram username (optional, for display purposes)",
                    "required": False
                }
            ],
            "timeout_seconds": 300  # 5 minutes to provide credentials
        })
        
        # Wait for manual credential input via event callback
        credentials = self._wait_for_manual_credential_input(
            timeout_seconds=300, 
            page_id=page_id
        )
        
        if credentials:
            logger.info(f"Received manual Instagram credentials for account ID: {credentials.get('business_account_id')}")
            return credentials
        else:
            logger.warning("No manual Instagram credentials received within timeout")
            return None
    
    def _wait_for_manual_credential_input(
        self,
        timeout_seconds: int = 300,
        page_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Wait for manual credential input from the GUI/event system.
        
        This method polls for credential input events that the GUI should emit
        when the user provides credentials through the interface.
        
        Args:
            timeout_seconds: Maximum time to wait for credentials
            
        Returns:
            Dictionary with credentials or None if timeout/cancelled
        """
        import time
        
        start_time = time.time()
        last_logged_time = start_time
        
        logger.info(f"Waiting for manual Instagram credentials (timeout: {timeout_seconds}s)")
        
        # We'll poll by checking if credentials have been set on the result object
        # The GUI should set flow.result.credentials when user submits input
        while time.time() - start_time < timeout_seconds:
            if self._cancelled:
                raise RuntimeError("Instagram credential flow was cancelled")
            
            # Check if credentials have been provided via the event system
            # The GUI sets this when user submits manual credentials
            if hasattr(self.result, 'credentials') and self.result.credentials:
                creds = self.result.credentials
                if isinstance(creds, dict) and creds.get('business_account_id'):
                    # Clear the credentials from result to avoid reuse
                    self.result.credentials = {}
                    return creds
            
            # Log progress every 30 seconds with specific guidance
            current_time = time.time()
            if current_time - last_logged_time > 30:
                remaining = int(timeout_seconds - (current_time - start_time))
                elapsed = int(current_time - start_time)
                
                # Emit specific guidance based on what's missing
                has_account_id = (
                    hasattr(self.result, 'credentials') and 
                    self.result.credentials and 
                    self.result.credentials.get('business_account_id')
                )
                has_token = (
                    hasattr(self.result, 'credentials') and 
                    self.result.credentials and 
                    self.result.credentials.get('auth_token')
                )
                
                if not has_account_id and not has_token:
                    progress_message = (
                        f"Waiting for Instagram Business Account ID and Access Token... "
                        f"({remaining}s remaining). "
                        f"Open the Facebook Graph API Explorer to find your Instagram Business Account ID."
                    )
                elif not has_account_id:
                    if page_id:
                        progress_message = (
                            f"Waiting for Instagram Business Account ID... ({remaining}s remaining). "
                            f"Find it at: https://developers.facebook.com/tools/explorer/ "
                            f"using /me/accounts then /{page_id}?fields=instagram_business_account"
                        )
                    else:
                        progress_message = (
                            f"Waiting for Instagram Business Account ID... ({remaining}s remaining). "
                            f"Find it at: https://developers.facebook.com/tools/explorer/ "
                            f"using /me/accounts to get your Page ID, then request "
                            f"/{{page_id}}?fields=instagram_business_account"
                        )
                elif not has_token:
                    progress_message = (
                        f"Waiting for Instagram Access Token... ({remaining}s remaining). "
                        f"Use your Facebook page access token or exchange it for an Instagram token."
                    )
                else:
                    progress_message = (
                        f"Processing your Instagram credentials... ({remaining}s remaining)"
                    )
                
                logger.info(f"Still waiting... ({remaining}s remaining)")
                self._emit_event("flow_run", {
                    "step": "waiting_for_manual_credentials",
                    "elapsed_seconds": elapsed,
                    "remaining_seconds": remaining,
                    "message": progress_message,
                    "has_account_id": bool(has_account_id),
                    "has_token": bool(has_token)
                })
                last_logged_time = current_time
            
            time.sleep(1)
        
        logger.warning(f"Manual credential input timed out after {timeout_seconds}s")
        return None
    
    def _fetch_instagram_account(self, page_id: str, page_access_token: str) -> Optional[Dict[str, Any]]:
        """
        Fetch connected Instagram business account from Facebook page.
        
        Args:
            page_id: Facebook page ID
            page_access_token: Page access token
            
        Returns:
            Dictionary with Instagram account info or None
        """
        import requests
        
        try:
            response = requests.get(
                f"{self.graph_api_url}/{page_id}",
                params={
                    "fields": "connected_instagram_account{id,username}",
                    "access_token": page_access_token
                },
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            
            ig_account = data.get("connected_instagram_account")
            return ig_account
            
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Failed to fetch Instagram account from Facebook page: {e}")
    
    def _exchange_for_long_lived_instagram_token(self, page_token: str, app_secret: str) -> Optional[str]:
        """
        Attempt to exchange page token for a long-lived Instagram token.
        
        Note: Instagram uses the page access token directly for API calls.
        This method is provided for potential future token exchange requirements.
        
        Args:
            page_token: Facebook page access token
            app_secret: Facebook app secret
            
        Returns:
            Long-lived token or None if exchange not needed/failed
        """
        import requests
        
        try:
            response = requests.get(
                "https://graph.instagram.com/access_token",
                params={
                    "grant_type": "ig_exchange_token",
                    "client_secret": app_secret,
                    "access_token": page_token
                },
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            token = data.get("access_token")
            if token:
                return token
        except requests.exceptions.RequestException as e:
            logger.debug(f"Instagram token exchange failed: {e}")
        except Exception as e:
            logger.debug(f"Unexpected error during Instagram token exchange: {e}")
        
        return page_token
    
    def _validate_instagram_token(self, business_account_id: str, access_token: str) -> bool:
        """
        Validate Instagram access token by making a test API call.
        
        Args:
            business_account_id: Instagram business account ID
            access_token: Access token to validate
            
        Returns:
            True if token is valid, False otherwise
        """
        import requests
        
        try:
            # Make a simple API call to verify token works
            response = requests.get(
                f"{self.graph_api_url}/{business_account_id}",
                params={
                    "fields": "id,username",
                    "access_token": access_token
                },
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            
            # Check if we got valid data
            return "id" in data and data["id"] == business_account_id
            
        except Exception as e:
            logger.debug(f"Instagram token validation failed: {e}")
            return False
    
    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Persist Instagram credentials."""
        self._emit_event("flow_persist", {"step": "saving_credentials"})
        
        business_account_id = credentials.get("business_account_id")
        username = credentials.get("username", "")
        auth_token = credentials.get("auth_token")
        auth_token_updated_at = credentials.get("auth_token_updated_at", "")
        
        if not business_account_id:
            raise RuntimeError("Missing business_account_id in credentials")
        
        if not auth_token:
            raise RuntimeError("Missing auth_token in credentials")
        
        # Save auth token to file
        token_path = str(self.auth_token_file) if self.auth_token_file else "secrets/instagram_auth_token.txt"
        if atomic_write_file(token_path, auth_token):
            self.result.secret_files[token_path] = auth_token
            self._emit_event("flow_persist", {"step": "auth_token_saved", "path": token_path})
        else:
            raise RuntimeError(f"Failed to write auth token to {token_path}")
        
        # Prepare config updates
        config_updates = {
            "upload": {
                "instagram": {
                    "business_account_id": business_account_id,
                    "username": username,
                    "auth_token_path": token_path,
                    "auth_token_updated_at": auth_token_updated_at,
                    "enabled": True,
                    # Clear password from config if present
                    "password": ""
                }
            }
        }
        
        self._emit_event("flow_persist", {"step": "config_prepared"})
        return config_updates


class TikTokManualCredentialFlow(CredentialFlow):
    """
    Manual TikTok session ID credential flow.
    
    Guides users through manual login in their browser, extracts sessionid from DevTools,
    and saves it for automated uploads. This approach avoids bot detection issues with
    automated browser automation.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("tiktok", config)
        self.session_id_path = self.config.get("session_id_path", "secrets/tiktok_session.txt")
        self.session_id_file: Optional[Path] = None
        self.manual_session_id: Optional[str] = None
        
    def _resolve_project_path(self, path_value: Union[str, Path]) -> Path:
        """Resolve path relative to project root."""
        path = Path(path_value).expanduser()
        if path.is_absolute():
            return path
        project_root = Path(__file__).resolve().parent.parent
        return (project_root / path).resolve()
    
    def prepare(self) -> bool:
        """Prepare TikTok manual credential flow."""
        self._emit_event("flow_prepare", {"step": "validating_config"})
        
        try:
            self.session_id_path = self.config.get("session_id_path", self.session_id_path)
            self.session_id_file = self._resolve_project_path(self.session_id_path)
            self.session_id_file.parent.mkdir(parents=True, exist_ok=True)
            
            self._emit_event(
                "flow_prepare",
                {
                    "step": "config_validated",
                    "session_id_path": self.session_id_path,
                    "instructions": "Manual login required - user will paste sessionid from browser DevTools"
                }
            )
            return True
            
        except Exception as e:
            self.result.error_message = f"Failed to prepare TikTok manual flow: {e}"
            self.result.error_category = "configuration"
            return False
    
    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """Execute TikTok manual credential flow."""
        self._emit_event("flow_run", {"step": "opening_tiktok"})
        
        # Open TikTok in system browser for manual login
        try:
            webbrowser.open("https://www.tiktok.com", new=1, autoraise=True)
            self._emit_event("flow_run", {
                "step": "manual_login_instructions",
                "message": "Please log in to TikTok in your browser, then return here to paste your sessionid."
            })
        except Exception as e:
            self._emit_event("flow_run", {
                "step": "browser_open_failed",
                "message": f"Could not open browser: {e}"
            })
        
        # Wait for manual session ID to be set (either via set_session_id or manual input)
        self._emit_event("flow_run", {
            "step": "waiting_for_manual_input",
            "message": "Waiting for manual session ID input..."
        })
        
        start_time = time.time()
        timeout = 600  # 10 minutes timeout for manual input
        
        while time.time() - start_time < timeout:
            if self._cancelled:
                raise RuntimeError("Manual credential flow was cancelled")
            
            if self.manual_session_id:
                session_id = self.manual_session_id
                self.manual_session_id = None  # Clear after use
                break
            
            time.sleep(0.5)
        else:
            raise RuntimeError(
                "Manual session ID input timeout: No session ID provided within 10 minutes.\n\n"
                "Instructions:\n"
                "1. Log in to TikTok in your browser\n"
                "2. Open Developer Tools (F12)\n"
                "3. Go to Application tab > Storage > Cookies > https://www.tiktok.com\n"
                "4. Find the 'sessionid' cookie and copy its value\n"
                "5. Paste it into the application dialog"
            )
        
        # Validate session ID
        if not session_id or len(session_id) < 10:
            raise RuntimeError("Invalid session ID: Must be at least 10 characters long")
        
        self._emit_event("flow_run", {"step": "session_id_received", "length": len(session_id)})
        
        return {
            "session_id": session_id,
            "manual_entry": True
        }
    
    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Persist TikTok manual session credentials."""
        self._emit_event("flow_persist", {"step": "saving_session"})
        
        session_id = credentials.get("session_id")
        if not session_id:
            raise RuntimeError("Missing session_id in credentials")
        
        # Save session ID to file
        if atomic_write_file(self.session_id_path, session_id):
            self.result.secret_files[self.session_id_path] = session_id
            self._emit_event("flow_persist", {"step": "session_saved", "path": self.session_id_path})
        else:
            raise RuntimeError(f"Failed to write session ID to {self.session_id_path}")
        
        # Prepare config updates
        config_updates = {
            "upload": {
                "tiktok": {
                    "session_id_path": self.session_id_path,
                    "enabled": True,
                    # Clear password from config if present
                    "password": ""
                }
            }
        }
        
        self._emit_event("flow_persist", {"step": "config_prepared"})
        return config_updates
    
    def set_session_id(self, session_id: str) -> None:
        """
        Set the session ID manually (called by GUI).
        
        Args:
            session_id: The sessionid value extracted from browser DevTools
        """
        self.manual_session_id = session_id.strip()
        self._emit_event("flow_run", {
            "step": "session_id_set",
            "length": len(session_id),
            "message": "Session ID received from manual input"
        })


class TikTokSessionCredentialFlow(CredentialFlow):
    """
    TikTok session-based credential flow for API access.

    Uses callback server approach to capture session cookies from system browser,
    avoiding TikTok's bot detection on automated browser automation.
    """

    def __init__(self, config: Dict[str, Any]):
        super().__init__("tiktok", config)
        self.tiktok_url = "https://www.tiktok.com"
        self.login_url = "https://www.tiktok.com/login"
        self.feed_url = "https://www.tiktok.com/foryou"

        # Callback server configuration
        self.callback_port = self.config.get("callback_port", 8888)
        self.redirect_uri = f"http://localhost:{self.callback_port}/tiktok/callback"

        # Track server for cleanup
        self._server = None
        self._server_thread = None

        self.session_id_path = self.config.get("session_id_path", "secrets/tiktok_session.txt")
        self.session_id_file: Optional[Path] = None
        self.login_timeout = 300  # 5 minutes

    def _resolve_project_path(self, path_value: Union[str, Path]) -> Path:
        """Resolve path relative to project root."""
        path = Path(path_value).expanduser()
        if path.is_absolute():
            return path
        project_root = Path(__file__).resolve().parent.parent
        return (project_root / path).resolve()

    def _is_port_available(self, port: int) -> bool:
        """Check if port is available."""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.bind(("localhost", port))
            sock.close()
            return True
        except OSError:
            return False

    def prepare(self) -> bool:
        """Prepare TikTok credential flow."""
        self._emit_event("flow_prepare", {"step": "validating_config"})

        try:
            self.session_id_path = self.config.get("session_id_path", self.session_id_path)
            self.session_id_file = self._resolve_project_path(self.session_id_path)
            self.session_id_file.parent.mkdir(parents=True, exist_ok=True)

            # Check if callback port is available
            if not self._is_port_available(self.callback_port):
                self.result.error_message = f"Port {self.callback_port} is not available"
                self.result.error_category = "network"
                return False

            self._emit_event(
                "flow_prepare",
                {
                    "step": "config_validated",
                    "session_id_path": self.session_id_path,
                    "callback_port": self.callback_port,
                    "redirect_uri": self.redirect_uri,
                    "login_timeout": self.login_timeout,
                }
            )
            return True

        except Exception as e:
            self.result.error_message = f"Failed to prepare TikTok flow: {e}"
            self.result.error_category = "configuration"
            return False

    def cleanup(self) -> None:
        """Clean up callback server and other resources."""
        if self._server:
            try:
                self._server.shutdown()
                if self._server_thread:
                    self._server_thread.join(timeout=2)
                self._server.server_close()
            except Exception as e:
                logger.debug(f"Error cleaning up callback server: {e}")
            finally:
                self._server = None
                self._server_thread = None

    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """Execute TikTok credential flow using callback server."""
        try:
            # Reset callback handler state
            TikTokCallbackHandler.session_id = None
            TikTokCallbackHandler.cookies = {}

            # Start callback server
            self._emit_event("flow_run", {"step": "starting_callback_server"})
            self._start_callback_server()

            # Open TikTok login in system browser
            self._emit_event("flow_run", {"step": "opening_browser"})
            webbrowser.open(self.login_url, new=1, autoraise=True)

            self._emit_event("flow_run", {
                "step": "waiting_for_login",
                "message": "Complete login in your browser. The app will detect success automatically."
            })

            # Wait for callback (timeout: 5 minutes)
            session_id = self._wait_for_callback(timeout=self.login_timeout)

            if not session_id:
                raise RuntimeError(
                    f"Login timeout: No session captured within {self.login_timeout} seconds.\n\n"
                    "Possible reasons:\n"
                    "• You didn't complete the login in your browser\n"
                    "• The redirect to localhost failed due to firewall or network configuration\n"
                    f"• Port {self.callback_port} was blocked or unavailable\n\n"
                    "Troubleshooting:\n"
                    "• Try the login again within 5 minutes\n"
                    f"• Ensure port {self.callback_port} is not blocked by a firewall\n"
                    "• Check that no other application is using this port"
                )

            self._emit_event("flow_run", {"step": "login_detected"})

            return {
                "session_id": session_id,
                "callback_port": self.callback_port
            }

        except Exception as e:
            raise RuntimeError(f"TikTok credential flow failed: {e}")
        finally:
            self.cleanup()

    def _start_callback_server(self) -> None:
        """Start local HTTP server for TikTok redirect."""
        try:
            server = HTTPServer(("localhost", self.callback_port), TikTokCallbackHandler)
            server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server_thread = threading.Thread(target=server.serve_forever, daemon=True)
            server_thread.start()
            self._server = server
            self._server_thread = server_thread
            logger.info(f"TikTok callback server started on port {self.callback_port}")
        except Exception as e:
            raise RuntimeError(f"Failed to start callback server: {e}")

    def _wait_for_callback(self, timeout: int = 300) -> Optional[str]:
        """Wait for TikTok redirect callback with session ID."""
        start_time = time.time()
        last_progress = start_time

        while time.time() - start_time < timeout:
            # Check if session ID was captured
            if TikTokCallbackHandler.session_id:
                return TikTokCallbackHandler.session_id

            # Check cookies for sessionid
            cookies = TikTokCallbackHandler.cookies
            if 'sessionid' in cookies:
                return cookies['sessionid']

            time.sleep(0.5)

            # Progress update every 30 seconds
            if time.time() - last_progress > 30:
                elapsed = int(time.time() - start_time)
                remaining = timeout - elapsed
                self._emit_event("flow_run", {
                    "step": "waiting_for_login",
                    "elapsed_seconds": elapsed,
                    "remaining_seconds": remaining
                })
                last_progress = time.time()

        return None

    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Persist TikTok session credentials."""
        self._emit_event("flow_persist", {"step": "saving_session"})

        session_id = credentials.get("session_id")
        if not session_id:
            raise RuntimeError("Missing session_id in credentials")

        # Save session ID to file
        if atomic_write_file(self.session_id_path, session_id):
            self.result.secret_files[self.session_id_path] = session_id
            self._emit_event("flow_persist", {"step": "session_saved", "path": self.session_id_path})
        else:
            raise RuntimeError(f"Failed to write session ID to {self.session_id_path}")

        # Prepare config updates
        config_updates = {
            "upload": {
                "tiktok": {
                    "session_id_path": self.session_id_path,
                    "enabled": True,
                    # Clear password from config if present
                    "password": ""
                }
            }
        }

        self._emit_event("flow_persist", {"step": "config_prepared"})
        return config_updates
