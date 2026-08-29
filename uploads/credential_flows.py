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
from typing import Any, Dict, List, Optional, Union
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

    @staticmethod
    def _is_port_available(port: int) -> bool:
        """Return whether the loopback OAuth callback port can be bound."""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("localhost", port))
            return True
        except OSError:
            return False
    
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
                "• Check that no other application is using this port\n\n"
                "If you continue to have issues, you may need to use a different network or disable your firewall temporarily."
            )
        else:
            return base_msg + " Please check the Playwright browser window for any errors."
    
    def _start_callback_server(self) -> tuple:
        """Start local HTTP server for OAuth callback."""
        server = HTTPServer(("localhost", self.callback_port), YouTubeCallbackHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        logger.info(f"OAuth callback server started on port {self.callback_port}")
        return server, thread
    
    def _wait_for_callback(self, timeout: int) -> tuple:
        """Wait for OAuth callback with timeout."""
        start_time = time.time()
        last_progress = start_time
        
        while time.time() - start_time < timeout:
            # Check for code or error
            if YouTubeCallbackHandler.oauth_code:
                code = YouTubeCallbackHandler.oauth_code
                # Reset for next run
                YouTubeCallbackHandler.oauth_code = None
                return code, None
            
            if YouTubeCallbackHandler.oauth_error:
                error = YouTubeCallbackHandler.oauth_error
                YouTubeCallbackHandler.oauth_error = None
                return None, error
            
            time.sleep(0.5)
            
            # Progress update every 30 seconds
            if time.time() - last_progress > 30:
                elapsed = int(time.time() - start_time)
                remaining = timeout - elapsed
                self._emit_event("flow_run", {
                    "step": "waiting_for_authorization_redirect",
                    "elapsed_seconds": elapsed,
                    "remaining_seconds": remaining
                })
                last_progress = time.time()
        
        return None, None
    
    def _exchange_code_for_tokens(self, code: str) -> Dict[str, Any]:
        """Exchange OAuth code for access and refresh tokens."""
        self._emit_event("flow_run", {"step": "exchanging_code_for_tokens"})
        
        token_data = {
            "code": code,
            "client_id": self.config["client_id"],
            "client_secret": self.config["client_secret"],
            "redirect_uri": self.redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": self.code_verifier
        }
        
        response = requests.post(self.token_url, data=token_data, timeout=30)
        response.raise_for_status()
        tokens = response.json()
        
        if "access_token" not in tokens:
            raise RuntimeError("No access token in response")

        granted_scope_value = tokens.get("scope")
        if granted_scope_value:
            granted_scopes = set(str(granted_scope_value).split())
            missing_scopes = [
                required_scope
                for required_scope in self.scope.split()
                if required_scope not in granted_scopes
            ]
            if missing_scopes:
                raise RuntimeError(
                    f"Missing required scope(s): {', '.join(missing_scopes)}"
                )
        else:
            logger.warning("Token response did not include a scope field; scope validation skipped")
        
        return tokens
    
    def _fetch_channel_info(self, access_token: str) -> Dict[str, Any]:
        """Fetch YouTube channel information to validate token."""
        self._emit_event("flow_run", {"step": "fetching_channel_info"})
        
        response = requests.get(
            f"{self.youtube_api_url}/channels",
            params={
                "part": "id,snippet,contentDetails",
                "mine": "true",
                "access_token": access_token
            },
            timeout=30
        )
        response.raise_for_status()
        data = response.json()
        
        if not data.get("items"):
            raise RuntimeError("No YouTube channels found for this account")
        
        channel = data["items"][0]
        return {
            "id": channel["id"],
            "title": channel["snippet"]["title"]
        }
    
    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Persist YouTube OAuth credentials."""
        logger.info("Persist: Starting YouTube OAuth persistence")
        self._emit_event("flow_persist", {"step": "saving_credentials"})
        
        refresh_token = credentials.get("refresh_token")
        access_token = credentials.get("access_token")
        
        if not refresh_token:
            logger.error("Persist: Missing refresh_token in credentials")
            raise RuntimeError("No refresh token received from OAuth flow")
        
        # Save refresh token to file
        refresh_token_path = self.config.get("refresh_token_path", "secrets/youtube_refresh_token.txt")
        refresh_token_file = self._resolve_project_path(refresh_token_path)
        
        try:
            logger.debug(f"Persist: Saving refresh token to {refresh_token_file}")
            if atomic_write_file(str(refresh_token_file), refresh_token):
                self.result.secret_files[str(refresh_token_file)] = refresh_token
                logger.info("Persist: Refresh token saved successfully")
            else:
                logger.error("Persist: Failed to write refresh token")
                raise RuntimeError("Failed to write refresh token to file")
        except Exception as e:
            logger.error(f"Persist: Error saving refresh token: {e}")
            raise RuntimeError(f"Error saving refresh token: {e}")
        
        # Prepare config updates
        config_updates = {
            "upload": {
                "youtube": {
                    "refresh_token_path": str(refresh_token_file),
                    "client_id": credentials["client_id"],
                    "client_secret": credentials["client_secret"],
                    "enabled": True,
                    "channel_id": credentials["channel_id"],
                    "channel_name": credentials["channel_title"],
                    "use_system_browser": credentials["used_system_browser"]
                }
            }
        }
        
        logger.info("Persist: YouTube OAuth persistence completed")
        self._emit_event("flow_persist", {"step": "config_prepared"})
        return config_updates


class FacebookCredentialFlow(CredentialFlow):
    """
    Facebook credential flow with extended token exchange and page management.
    
    This flow follows Facebook's OAuth flow best practices:
    1. OAuth authorization via system browser (avoid bot detection)
    2. Exchange short-lived token for long-lived token (60 days)
    3. Fetch accessible Facebook pages
    4. Allow user to select page and retrieve page access token
    5. Validate token can be used for Instagram API access
    
    System browser mode is preferred to avoid Facebook's bot detection warnings.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("facebook", config)
        self.graph_api_version = "v18.0"
        self.graph_api_url = f"https://graph.facebook.com/{self.graph_api_version}"
        self.oauth_url = "https://www.facebook.com/v18.0/dialog/oauth"
        self.token_url = f"{self.graph_api_url}/oauth/access_token"
        
        # Callback server
        self.callback_port = 8081
        self.redirect_uri = f"http://localhost:{self.callback_port}/facebook/callback"
        
        # Token paths
        self.app_secret_path = self.config.get("app_secret_path", "secrets/facebook_app_secret.txt")
        self.access_token_path = self.config.get("access_token_path", "secrets/facebook_access_token.txt")
        self.app_secret_file: Optional[Path] = None
        self.access_token_file: Optional[Path] = None
        
        # Track server for cleanup
        self._server = None
        self._server_thread = None
        
        # System browser mode (default based on platform)
        system_name = platform.system().lower()
        default_system_browser = system_name.startswith("win")
        config_browser_flag = config.get("use_system_browser")
        if config_browser_flag is None:
            self.use_system_browser = default_system_browser
        else:
            self.use_system_browser = bool(config_browser_flag)
        
        # Permissions (scopes)
        self.scope = "pages_show_list,pages_read_engagement,pages_manage_posts"
    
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
    
    def cleanup(self) -> None:
        """Clean up callback server and other resources."""
        logger.debug("Cleanup: Starting Facebook OAuth callback server cleanup")
        if self._server:
            try:
                logger.debug("Cleanup: Shutting down callback server")
                self._server.shutdown()
                if self._server_thread:
                    logger.debug("Cleanup: Waiting for callback server thread to finish (timeout: 2s)")
                    self._server_thread.join(timeout=2)
                self._server.server_close()
                logger.info("Cleanup: Facebook OAuth callback server cleaned up successfully")
            except Exception as e:
                logger.warning(f"Cleanup: Error cleaning up Facebook OAuth server: {e}")
            finally:
                self._server = None
                self._server_thread = None
        else:
            logger.debug("Cleanup: No callback server to clean up")
    
    def prepare(self) -> bool:
        """Prepare Facebook OAuth flow."""
        logger.info("Prepare: Starting Facebook OAuth flow preparation")
        self._emit_event("flow_prepare", {"step": "validating_config"})
        
        # Check required Facebook app configuration
        required_fields = ["app_id"]
        for field in required_fields:
            if not self.config.get(field):
                logger.error(f"Prepare: Missing required field: {field}")
                self.result.error_message = f"Missing required field: {field}"
                self.result.error_category = "validation"
                return False
        
        # Check app_secret from config or file
        app_secret = self.config.get("app_secret")
        if not app_secret and self.app_secret_path:
            try:
                self.app_secret_file = self._resolve_project_path(self.app_secret_path)
                if self.app_secret_file.exists():
                    app_secret = self.app_secret_file.read_text(encoding="utf-8").strip()
                else:
                    logger.error("Prepare: App secret not found in config or file")
                    self.result.error_message = "app_secret not found in config or at " + str(self.app_secret_file)
                    self.result.error_category = "validation"
                    return False
            except Exception as e:
                logger.error(f"Prepare: Failed to read app secret: {e}")
                self.result.error_message = f"Failed to read app secret: {e}"
                self.result.error_category = "file_system"
                return False
        
        if not app_secret:
            logger.error("Prepare: No app secret available")
            self.result.error_message = "App secret not provided in config or file"
            self.result.error_category = "validation"
            return False
        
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
        
        # Check if callback port is available
        logger.debug(f"Prepare: Checking if port {self.callback_port} is available")
        if not self._is_port_available(self.callback_port):
            logger.error(f"Prepare: Port {self.callback_port} is not available")
            self.result.error_message = f"Port {self.callback_port} is not available"
            self.result.error_category = "network"
            return False
        logger.debug(f"Prepare: Port {self.callback_port} is available")
        
        # Resolve token file paths
        self.access_token_file = self._resolve_project_path(self.access_token_path)
        
        mode_desc = "system browser" if self.use_system_browser else "Playwright automation"
        logger.info(f"Prepare: Facebook OAuth flow prepared (using {mode_desc})")
        self._emit_event("flow_prepare", {"step": "config_validated", "mode": mode_desc})
        return True
    
    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """Execute Facebook OAuth flow."""
        logger.info("Run: Starting Facebook OAuth flow")
        self._emit_event("flow_run", {"step": "starting_oauth"})
        
        # Reset callback handler state
        logger.debug("Run: Resetting callback handler state")
        FacebookCallbackHandler.oauth_code = None
        FacebookCallbackHandler.oauth_error = None
        FacebookCallbackHandler.oauth_event.clear()
        FacebookCallbackHandler.last_request_path = None
        
        short_lived_token = None
        server = None
        server_thread = None
        auth_url = None
        used_system_browser = False
        
        try:
            # Start callback server
            logger.info("Run: Starting Facebook OAuth callback server")
            self._emit_event("flow_run", {"step": "starting_callback_server"})
            server, server_thread = self._start_callback_server()
            # Track server for cleanup
            self._server = server
            self._server_thread = server_thread
            logger.debug(f"Run: Callback server started successfully on port {self.callback_port}")
            
            # Build OAuth URL
            logger.debug("Run: Building OAuth URL")
            auth_params = {
                "client_id": self.config["app_id"],
                "redirect_uri": self.redirect_uri,
                "state": secrets.token_urlsafe(16),
                "scope": self.scope
            }
            auth_url = f"{self.oauth_url}?" + urlencode(auth_params)
            
            logger.info(f"Run: Facebook OAuth URL ready, mode: {'system browser' if self.use_system_browser else 'embedded'}")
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
                                "message": "Complete Facebook login in your default browser. The app will continue automatically once authorization succeeds.",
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
                        "message": "Sign in to Facebook in the Playwright window and approve the requested permissions."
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
                        "message": "Waiting for Facebook to redirect back to the application..."
                    }
                )
                logger.info("Browser: Using system browser, waiting for OAuth callback")
            
            # Wait for callback (timeout: 5 minutes)
            code_or_error = self._wait_for_callback(timeout=300)
            if code_or_error[1]:  # Error occurred
                raise RuntimeError(f"User denied authorization: {code_or_error[1]}")
            if not code_or_error[0]:  # No code received (timeout)
                raise RuntimeError(
                    f"Login timeout: No authorization code received within 5 minutes.\n\n"
                    "Possible reasons:\n"
                    "• You didn't complete the login in your browser\n"
                    f"• The redirect to localhost:{self.callback_port} failed due to firewall or network configuration\n\n"
                    "Troubleshooting:\n"
                    "• Try the login again within 5 minutes\n"
                    f"• Ensure port {self.callback_port} is not blocked by a firewall or VPN\n"
                    "• Check that no other application is using this port"
                )
            
            short_lived_token = code_or_error[0]
            
            self._emit_event("flow_run", {"step": "authorization_received"})
            
            # Save the short-lived token to config file (in case we need to debug)
            logger.debug("Run: Saving short-lived token for debugging/extended flow")
            
            # Exchange for long-lived token
            logger.debug("Run: Starting token exchange for long-lived token")
            self._emit_event("flow_run", {"step": "exchanging_for_long_lived_token"})
            long_lived_token = self._exchange_for_long_lived_token(short_lived_token)
            
            if not long_lived_token:
                raise RuntimeError("Failed to exchange for long-lived token")
            
            self._emit_event("flow_run", {"step": "long_lived_token_received"})
            
            # Fetch pages
            self._emit_event("flow_run", {"step": "fetching_facebook_pages"})
            pages = self._fetch_pages(long_lived_token)
            if not pages:
                raise RuntimeError(
                    "No Facebook pages found with posting permissions. "
                    "Please create a Facebook page or check your page permissions."
                )
            
            # If multiple pages, prompt user to select one
            if len(pages) == 1:
                selected_page = pages[0]
                logger.info(f"Single page found, auto-selecting: {selected_page['name']}")
            else:
                # Prompt user to select a page
                self._emit_event("flow_run", {
                    "step": "select_facebook_page",
                    "pages": pages,
                    "message": f"Found {len(pages)} Facebook pages. Please select one for automation."
                })
                selected_page = self._wait_for_page_selection(pages, timeout=120)
                if not selected_page:
                    raise RuntimeError("No page selected")
            
            page_id = selected_page["id"]
            page_name = selected_page["name"]
            logger.info(f"Selected page: {page_name} (ID: {page_id})")
            
            self._emit_event("flow_run", {
                "step": "page_selected",
                "page_id": page_id,
                "page_name": page_name
            })
            
            # Exchange token for page access token
            self._emit_event("flow_run", {"step": "exchanging_for_page_token"})
            page_access_token = self._exchange_for_page_token(long_lived_token, page_id)
            
            if not page_access_token:
                raise RuntimeError("Failed to exchange for page access token")
            
            access_token_updated_at = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
            
            self._emit_event("flow_run", {
                "step": "page_token_received",
                "page_id": page_id,
                "page_name": page_name
            })
            
            return {
                "page_id": page_id,
                "page_name": page_name,
                "access_token": page_access_token,
                "short_lived_token": short_lived_token,
                "access_token_updated_at": access_token_updated_at
            }
            
        except Exception as e:
            raise RuntimeError(f"Facebook OAuth flow failed: {e}")
        finally:
            self.cleanup()
    
    def _start_callback_server(self) -> tuple:
        """Start local HTTP server for Facebook OAuth callback."""
        server = HTTPServer(("localhost", self.callback_port), FacebookCallbackHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        logger.info(f"Facebook callback server started on port {self.callback_port}")
        return server, thread
    
    def _wait_for_callback(self, timeout: int = 300) -> tuple:
        """Wait for Facebook OAuth callback with timeout."""
        start_time = time.time()
        last_progress = start_time
        
        while time.time() - start_time < timeout:
            if FacebookCallbackHandler.oauth_event.is_set():
                break
            
            # Check if code was captured
            if FacebookCallbackHandler.oauth_code:
                code = FacebookCallbackHandler.oauth_code
                FacebookCallbackHandler.oauth_code = None
                return (code, None)
            
            # Check if error occurred
            if FacebookCallbackHandler.oauth_error:
                error = FacebookCallbackHandler.oauth_error
                FacebookCallbackHandler.oauth_error = None
                return (None, error)
            
            time.sleep(0.5)
            
            # Progress update every 30 seconds
            if time.time() - last_progress > 30:
                elapsed = int(time.time() - start_time)
                remaining = timeout - elapsed
                self._emit_event("flow_run", {
                    "step": "waiting_for_authorization_redirect",
                    "elapsed_seconds": elapsed,
                    "remaining_seconds": remaining
                })
                last_progress = time.time()
        
        # Timeout: check one last time before returning
        if FacebookCallbackHandler.oauth_code:
            code = FacebookCallbackHandler.oauth_code
            FacebookCallbackHandler.oauth_code = None
            return (code, None)
        if FacebookCallbackHandler.oauth_error:
            error = FacebookCallbackHandler.oauth_error
            FacebookCallbackHandler.oauth_error = None
            return (None, error)
        
        return (None, None)
    
    def _exchange_for_long_lived_token(self, short_lived_token: str) -> Optional[str]:
        """Exchange short-lived token for long-lived token (60 days)."""
        logger.debug("Exchanging for long-lived token")
        
        exchange_url = f"{self.graph_api_url}/oauth/access_token"
        params = {
            "grant_type": "fb_exchange_token",
            "client_id": self.config["app_id"],
            "client_secret": self.config["app_secret"],
            "fb_exchange_token": short_lived_token
        }
        
        response = requests.get(exchange_url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        long_lived_token = data.get("access_token")
        if long_lived_token:
            logger.info("Successfully exchanged for long-lived token")
            return long_lived_token
        else:
            logger.error("No access token in exchange response")
            return None
    
    def _fetch_pages(self, access_token: str) -> List[Dict[str, Any]]:
        """Fetch Facebook pages accessible to the user."""
        logger.debug("Fetching Facebook pages")
        
        response = requests.get(
            f"{self.graph_api_url}/me/accounts",
            params={"access_token": access_token},
            timeout=30
        )
        response.raise_for_status()
        data = response.json()
        
        pages = data.get("data", [])
        logger.info(f"Found {len(pages)} Facebook pages")
        
        for page in pages:
            logger.debug(f"Page: {page.get('name')} (ID: {page.get('id')})")
        
        return pages
    
    def _wait_for_page_selection(self, pages: List[Dict[str, Any]], timeout: int = 120) -> Optional[Dict[str, Any]]:
        """Wait for user to select a Facebook page via GUI."""
        import time
        start_time = time.time()
        last_logged_time = start_time
        
        logger.info(f"Waiting for Facebook page selection (timeout: {timeout}s)")
        self._emit_event("flow_run", {
            "step": "waiting_for_page_selection",
            "pages": pages
        })
        
        while time.time() - start_time < timeout:
            if self._cancelled:
                logger.warning("Facebook credential flow was cancelled")
                raise RuntimeError("Facebook credential flow was cancelled")
            
            # Check if page was selected via GUI
            if hasattr(self.result, 'selected_page_id') and hasattr(self.result, 'selected_page_name'):
                page_id = self.result.selected_page_id
                page_name = self.result.selected_page_name
                if page_id:
                    logger.info(f"Page selected via GUI: {page_name} (ID: {page_id})")
                    # Clear for next use
                    self.result.selected_page_id = None
                    self.result.selected_page_name = None
                    return {"id": page_id, "name": page_name}
            
            # Log progress every 30 seconds with guidance
            current_time = time.time()
            if current_time - last_logged_time > 30:
                remaining = int(timeout - (current_time - start_time))
                logger.info(f"Still waiting for page selection... ({remaining}s remaining)")
                self._emit_event("flow_run", {
                    "step": "waiting_for_page_selection",
                    "remaining_seconds": remaining,
                    "pages": pages
                })
                last_logged_time = current_time
            
            time.sleep(1)
        
        logger.warning(f"Page selection timed out after {timeout}s")
        return None
    
    def _exchange_for_page_token(self, user_token: str, page_id: str) -> Optional[str]:
        """Exchange user token for page access token."""
        logger.debug("Exchanging for page access token")
        
        response = requests.get(
            f"{self.graph_api_url}/{page_id}",
            params={
                "fields": "access_token",
                "access_token": user_token
            },
            timeout=30
        )
        response.raise_for_status()
        data = response.json()
        
        access_token = data.get("access_token")
        if access_token:
            logger.info("Successfully exchanged for page access token")
            return access_token
        else:
            logger.error("No access token in page response")
            return None
    
    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Persist Facebook OAuth credentials."""
        logger.info("Persist: Starting Facebook OAuth persistence")
        self._emit_event("flow_persist", {"step": "saving_credentials"})
        
        page_id = credentials.get("page_id")
        page_name = credentials.get("page_name")
        page_access_token = credentials.get("access_token")
        access_token_updated_at = credentials.get("access_token_updated_at")
        
        if not page_id:
            logger.error("Persist: Missing page_id in credentials")
            raise RuntimeError("Missing page_id in credentials")
        if not page_access_token:
            logger.error("Persist: Missing access_token in credentials")
            raise RuntimeError("Missing access_token in credentials")
        
        # Save app secret to file (if exists in config, overwrite/sync)
        app_secret = self.config.get("app_secret")
        if app_secret:
            try:
                logger.debug(f"Persist: Saving app secret to {self.app_secret_path}")
                if atomic_write_file(self.app_secret_path, app_secret):
                    self.result.secret_files[self.app_secret_path] = app_secret
                else:
                    logger.error("Persist: Failed to write app secret")
            except Exception as e:
                logger.error(f"Persist: Error saving app secret: {e}")
                # Continue, don't fail on app secret write error
        
        # Ensure token file path is resolved
        self.access_token_file = self._resolve_project_path(self.access_token_path)
        
        # Save page access token to file
        try:
            logger.debug(f"Persist: Saving access token to {self.access_token_file}")
            if atomic_write_file(str(self.access_token_file), page_access_token):
                self.result.secret_files[str(self.access_token_file)] = page_access_token
                logger.info("Persist: Access token saved successfully")
            else:
                logger.error("Persist: Failed to write access token")
                raise RuntimeError("Failed to write access token to file")
        except Exception as e:
            logger.error(f"Persist: Error saving access token: {e}")
            raise RuntimeError(f"Error saving access token: {e}")
        
        # Prepare config updates
        config_updates = {
            "upload": {
                "facebook": {
                    "page_id": page_id,
                    "page_name": page_name,
                    "access_token_path": str(self.access_token_file),
                    "access_token_updated_at": access_token_updated_at,
                    "enabled": True,
                }
            }
        }
        
        logger.info("Persist: Facebook OAuth persistence completed")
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
            manual_creds = self._prompt_for_manual_instagram_creds(page, context, app_id, app_secret, page_id)
            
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
        page_id: str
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
            page_id: Facebook page ID (used for guidance)
            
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
            timeout_seconds=300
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

            # Ensure secrets directory exists
            secrets_dir = Path("secrets")
            secrets_dir.mkdir(parents=True, exist_ok=True)

            # Check if port is available
            if not self._is_port_available(self.callback_port):
                raise RuntimeError(f"Port {self.callback_port} is not available")

            self._emit_event("flow_prepare", {"step": "config_validated"})

        except Exception as e:
            self.result.error_message = str(e)
            self.result.error_category = "file_system"
            return False

        return True

    def cleanup(self) -> None:
        """Clean up callback server."""
        if self._server:
            try:
                self._server.shutdown()
                if self._server_thread:
                    self._server_thread.join(timeout=2)
                self._server.server_close()
            except Exception:
                pass
            finally:
                self._server = None
                self._server_thread = None

    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """Execute TikTok credential flow using system browser + callback server."""
        self._emit_event("flow_run", {"step": "starting_session_capture"})

        try:
            # Start callback server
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


class TikTokManualCredentialFlow(CredentialFlow):
    """
    TikTok manual session ID entry flow.
    
    This flow guides users through logging into TikTok in their normal browser,
    extracting the sessionid cookie from DevTools, and pasting it into the app.
    This avoids TikTok's bot detection that occurs with automated browsers.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("tiktok", config)
        self.session_id_path = self.config.get("session_id_path", "secrets/tiktok_session.txt")
        self.session_id_file: Optional[Path] = None
        self._manual_session_id: Optional[str] = None
    
    def _resolve_project_path(self, path_value: Union[str, Path]) -> Path:
        """Resolve path relative to project root."""
        path = Path(path_value).expanduser()
        if path.is_absolute():
            return path
        project_root = Path(__file__).resolve().parent.parent
        return (project_root / path).resolve()
    
    def prepare(self) -> bool:
        """Prepare TikTok credential flow by validating directories."""
        logger.info("Prepare: Starting TikTok manual session flow preparation")
        self._emit_event("flow_prepare", {"step": "validating_config"})
        
        # Ensure secrets directory exists
        logger.debug("Prepare: Ensuring secrets directory exists")
        try:
            Path("secrets").mkdir(parents=True, exist_ok=True)
            logger.debug("Prepare: Secrets directory ready")
        except Exception as e:
            logger.error(f"Prepare: Failed to create secrets directory: {e}")
            self.result.error_message = f"Failed to create secrets directory: {e}"
            self.result.error_category = "file_system"
            return False
        
        self._emit_event("flow_prepare", {"step": "config_validated"})
        logger.info("Prepare: TikTok manual session flow prepared")
        return True
    
    def set_session_id(self, session_id: str) -> None:
        """
        Set the manually extracted session ID from the GUI.
        
        This method is called by the GUI to provide the session ID
        that the user extracted from browser DevTools.
        
        Args:
            session_id: The sessionid cookie value from TikTok
        """
        self._manual_session_id = session_id
        logger.debug(f"Manual session ID set (length: {len(session_id) if session_id else 0})")
    
    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """
        Execute the TikTok manual credential flow.
        
        This flow:
        1. Opens TikTok in the system browser
        2. Waits for the GUI to provide session ID via set_session_id()
        3. Validates the session ID
        
        Args:
            page: Playwright Page object
            context: Playwright BrowserContext object
            
        Returns:
            Dictionary containing session ID
        """
        logger.info("Run: Starting TikTok manual session flow")
        self._emit_event("flow_run", {"step": "starting_flow"})
        
        # Open TikTok in system browser
        tiktok_url = "https://www.tiktok.com"
        try:
            self._emit_event("flow_run", {"step": "opening_browser"})
            logger.info(f"Opening TikTok in system browser: {tiktok_url}")
            opened = webbrowser.open(tiktok_url, new=1, autoraise=True)
            
            if not opened:
                logger.warning("Failed to open system browser, giving instructions")
            
            self._emit_event("flow_run", {
                "step": "waiting_for_session_id",
                "message": (
                    "1. Login to TikTok in the opened browser window (or manually visit tiktok.com)\\n"
                    "2. Open DevTools (F12 or Ctrl+Shift+I)\\n"
                    "3. Go to Application > Cookies > https://www.tiktok.com\\n"
                    "4. Find the 'sessionid' cookie and copy its value"
                ),
                "instructions": [
                    "Login to TikTok in the opened browser window (or manually visit tiktok.com)",
                    "Open DevTools (F12 or Ctrl+Shift+I)",
                    "Go to Application > Cookies > https://www.tiktok.com",
                    "Find the 'sessionid' cookie and copy its value"
                ]
            })
            
        except Exception as e:
            logger.warning(f"Error opening browser: {e}. Providing manual URL.")
            self._emit_event("flow_run", {
                "step": "provide_manual_url",
                "url": tiktok_url,
                "message": (
                    "Could not automatically open browser. Please manually visit:\\n"
                    f"{tiktok_url}\\n\\n"
                    "Then follow the instructions to extract your sessionid cookie."
                )
            })
        
        # Wait for session ID to be provided by GUI (timeout: 10 minutes)
        session_id = self._wait_for_session_id(timeout=600)
        
        if not session_id:
            raise RuntimeError(
                "No session ID provided within timeout period. "
                "Please complete the authentication process and paste your sessionid cookie."
            )
        
        # Validate session ID
        if len(session_id) < 10:
            raise RuntimeError(
                f"Session ID too short ({len(session_id)} characters). "
                "A valid TikTok sessionid should be at least 10 characters long."
            )
        
        self._emit_event("flow_run", {
            "step": "session_received",
            "session_id_length": len(session_id)
        })
        
        return {
            "session_id": session_id
        }
    
    def _wait_for_session_id(self, timeout: int = 600) -> Optional[str]:
        """
        Wait for session ID to be provided via set_session_id().
        
        Args:
            timeout: Maximum time to wait in seconds
        
        Returns:
            Session ID string or None if timeout/cancelled
        """
        start_time = time.time()
        last_progress = start_time
        
        logger.info(f"Waiting for manual session ID input (timeout: {timeout}s)")
        
        while time.time() - start_time < timeout:
            if self._cancelled:
                logger.warning("TikTok credential flow was cancelled")
                raise RuntimeError("TikTok credential flow was cancelled")
            
            # Check if session ID has been provided
            if self._manual_session_id:
                session_id = self._manual_session_id
                self._manual_session_id = None  # Clear for next use
                logger.info("Session ID received from GUI")
                return session_id
            
            # Progress update every 30 seconds
            if time.time() - last_progress > 30:
                elapsed = int(time.time() - start_time)
                remaining = timeout - elapsed
                
                logger.info(f"Still waiting for session ID... ({remaining}s remaining)")
                self._emit_event("flow_run", {
                    "step": "waiting_for_session_id",
                    "elapsed_seconds": elapsed,
                    "remaining_seconds": remaining,
                    "message": "Waiting for you to paste the sessionid from DevTools. Click \"Setup TikTok\" button in the instructions dialog when ready."
                })
                last_progress = time.time()
            
            time.sleep(1)
        
        logger.warning(f"Manual session ID input timed out after {timeout}s")
        return None
    
    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Persist TikTok session credentials."""
        logger.info("Persist: Starting TikTok session persistence")
        self._emit_event("flow_persist", {"step": "saving_session"})
        
        session_id = credentials.get("session_id")
        if not session_id:
            logger.error("Persist: Missing session_id in credentials")
            raise RuntimeError("Missing session_id in credentials")
        
        # Validate session ID before saving
        if len(session_id) < 10:
            logger.error(f"Persist: Session ID too short ({len(session_id)} characters)")
            raise RuntimeError("Session ID too short. Should be at least 10 characters.")
        
        # Ensure secrets directory exists
        try:
            secrets_dir = Path("secrets")
            secrets_dir.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Persist: Secrets directory ready at {secrets_dir.absolute()}")
        except Exception as e:
            logger.error(f"Persist: Failed to create secrets directory: {e}")
            raise RuntimeError(f"Failed to create secrets directory: {e}")
        
        # Save session ID to file
        try:
            session_id_path = Path(self.session_id_path)
            logger.debug(f"Persist: Saving session ID to {session_id_path}")
            
            if atomic_write_file(str(session_id_path), session_id):
                self.result.secret_files[str(session_id_path)] = session_id
                logger.info("Persist: Session ID saved successfully")
                self._emit_event("flow_persist", {"step": "session_saved", "path": str(session_id_path)})
            else:
                logger.error(f"Persist: Failed to write session ID to {session_id_path}")
                raise RuntimeError(f"Failed to write session ID to {session_id_path}")
        except Exception as e:
            logger.error(f"Persist: Error saving session ID: {e}")
            raise RuntimeError(f"Error saving session ID: {e}")
        
        # Prepare config updates for both modular and legacy modes
        config_updates = {
            "upload": {
                "tiktok": {
                    "session_id_path": str(self.session_id_path),
                    "enabled": True,
                    # Clear any password if present (legacy format)
                    "password": ""
                }
            }
        }
        
        logger.info("Persist: TikTok session persistence completed")
        self._emit_event("flow_persist", {"step": "config_prepared"})
        return config_updates


# Alias for backward compatibility - TikTokCredentialFlow points to TikTokSessionCredentialFlow
TikTokCredentialFlow = TikTokSessionCredentialFlow
