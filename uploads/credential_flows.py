"""
Example credential flow implementations.

These demonstrate how to implement platform-specific credential flows
using the CredentialAutomationManager framework.
"""

import json
import logging
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import quote, urlencode, urlparse, parse_qs

from playwright.sync_api import BrowserContext, Page

from uploads.credential_automation import CredentialFlow, CredentialFlowStatus
from uploads.credential_automation import atomic_write_file, persist_config_updates

logger = logging.getLogger(__name__)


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


class YouTubeOAuthFlow(CredentialFlow):
    """
    YouTube OAuth2 credential flow using browser automation.
    
    This flow handles the OAuth2 dance for YouTube API access,
    storing both refresh tokens and API keys as needed.
    Includes support for 2FA, channel metadata validation, and atomic persistence.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("youtube", config)
        self.auth_url = "https://accounts.google.com/o/oauth2/auth"
        self.token_url = "https://oauth2.googleapis.com/token"
        self.youtube_api_url = "https://www.googleapis.com/youtube/v3"
        self.scope = "https://www.googleapis.com/auth/youtube.upload"
        self.prepare_called = False
        self.callback_port = 8080
        self.redirect_uri = f"http://localhost:{self.callback_port}/oauth/youtube"
    
    def prepare(self) -> bool:
        """Prepare YouTube OAuth flow."""
        self.prepare_called = True
        self._emit_event("flow_prepare", {"step": "validating_config"})
        
        # Check required configuration
        required_fields = ["client_id", "client_secret"]
        for field in required_fields:
            if not self.config.get(field):
                self.result.error_message = f"Missing required field: {field}"
                self.result.error_category = "validation"
                return False
        
        # Ensure secrets directory exists
        secrets_dir = Path("secrets")
        try:
            secrets_dir.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.result.error_message = f"Failed to create secrets directory: {e}"
            self.result.error_category = "file_system"
            return False
        
        # Check if port is available
        if not self._is_port_available(self.callback_port):
            self.result.error_message = f"Port {self.callback_port} is not available"
            self.result.error_category = "network"
            return False
        
        self._emit_event("flow_prepare", {"step": "config_validated"})
        return True
    
    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """Execute YouTube OAuth flow."""
        self._emit_event("flow_run", {"step": "starting_oauth"})
        
        # Start local HTTP server for callback
        oauth_code = None
        oauth_error = None
        server = None
        server_thread = None
        
        try:
            # Start callback server
            self._emit_event("flow_run", {"step": "starting_callback_server"})
            server, server_thread = self._start_callback_server()
            
            # Build OAuth URL with proper encoding
            auth_params = {
                "client_id": self.config["client_id"],
                "redirect_uri": self.redirect_uri,
                "scope": self.scope,
                "response_type": "code",
                "access_type": "offline",
                "prompt": "consent"
            }
            
            auth_url = f"{self.auth_url}?" + urlencode(auth_params)
            
            self._emit_event("flow_run", {"step": "navigating_to_oauth"})
            
            # Navigate to OAuth URL
            page.goto(auth_url)
            page.wait_for_load_state()
            
            # Wait for user to complete OAuth flow
            self._emit_event("flow_run", {"step": "waiting_for_user_authorization"})
            
            # Wait for callback with timeout (5 minutes)
            oauth_code, oauth_error = self._wait_for_callback(timeout=300)
            
            if oauth_error:
                raise RuntimeError(f"User denied authorization: {oauth_error}")
            
            if not oauth_code:
                raise RuntimeError("OAuth flow timeout: no authorization code received")
            
            self._emit_event("flow_run", {"step": "authorization_received", "code": oauth_code[:10] + "..."})
            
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
                "channel_title": channel_info.get("title")
            }
            
        except Exception as e:
            raise RuntimeError(f"OAuth flow failed: {e}")
        finally:
            # Stop callback server
            if server:
                try:
                    server.shutdown()
                    if server_thread:
                        server_thread.join(timeout=2)
                except Exception as e:
                    logger.debug(f"Error shutting down callback server: {e}")
    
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
            server = HTTPServer(("localhost", self.callback_port), YouTubeCallbackHandler)
            server_thread = threading.Thread(target=server.serve_forever, daemon=True)
            server_thread.start()
            return server, server_thread
        except Exception as e:
            raise RuntimeError(f"Failed to start callback server: {e}")
    
    def _wait_for_callback(self, timeout: int = 300) -> tuple:
        """Wait for OAuth callback."""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if YouTubeCallbackHandler.oauth_code:
                code = YouTubeCallbackHandler.oauth_code
                YouTubeCallbackHandler.oauth_code = None
                return code, None
            
            if YouTubeCallbackHandler.oauth_error:
                error = YouTubeCallbackHandler.oauth_error
                YouTubeCallbackHandler.oauth_error = None
                return None, error
            
            time.sleep(0.5)
        
        return None, None
    
    def _exchange_code_for_tokens(self, auth_code: str) -> Dict[str, Any]:
        """Exchange authorization code for tokens."""
        import requests
        
        data = {
            "code": auth_code,
            "client_id": self.config["client_id"],
            "client_secret": self.config["client_secret"],
            "redirect_uri": self.redirect_uri,
            "grant_type": "authorization_code"
        }
        
        try:
            response = requests.post(self.token_url, data=data, timeout=10)
            response.raise_for_status()
            tokens = response.json()
            
            # Validate scopes
            if "scope" in tokens:
                scopes = tokens["scope"].split()
                if self.scope not in scopes:
                    raise RuntimeError(f"Missing required scope: {self.scope}")
            
            return tokens
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Token exchange failed: {e}")
    
    def _fetch_channel_info(self, access_token: str) -> Dict[str, Any]:
        """Fetch channel information using YouTube Data API."""
        import requests
        
        headers = {"Authorization": f"Bearer {access_token}"}
        params = {"part": "snippet", "mine": "true"}
        
        try:
            response = requests.get(
                f"{self.youtube_api_url}/channels",
                headers=headers,
                params=params,
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            
            if data.get("items"):
                channel = data["items"][0]
                return {
                    "id": channel.get("id"),
                    "title": channel.get("snippet", {}).get("title")
                }
            else:
                raise RuntimeError("No channels found for this account")
        except requests.exceptions.RequestException as e:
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
        """Execute TikTok credential flow."""
        self._emit_event("flow_run", {"step": "navigating_to_login"})
        
        # Navigate to TikTok login page
        page.goto(self.login_url)
        page.wait_for_load_state()
        
        # Wait for user to complete login (including MFA/SMS verification)
        self._emit_event("flow_run", {"step": "waiting_for_user_login"})
        
        try:
            # Wait for login completion indicators - check for user profile elements
            # TikTok shows user avatar/menu after successful login
            # Try multiple selectors that indicate successful login
            selectors_to_try = [
                '[data-e2e="profile-icon"]',  # User profile icon
                '[data-e2e="user-avatar"]',   # User avatar
                'div[data-e2e="browse-user-avatar"]',  # Browse page avatar
                'div[class*="avatar"]',  # Generic avatar class
            ]
            
            login_detected = False
            timeout_ms = 300000  # 5 minutes for user to complete login + MFA
            
            for selector in selectors_to_try:
                try:
                    page.wait_for_selector(selector, timeout=timeout_ms, state="visible")
                    login_detected = True
                    self._emit_event("flow_run", {"step": "login_detected", "selector": selector})
                    break
                except Exception:
                    continue
            
            if not login_detected:
                # Fallback: check if we're no longer on the login page
                current_url = page.url
                if "login" not in current_url.lower():
                    login_detected = True
                    self._emit_event("flow_run", {"step": "login_detected_via_url"})
            
            if not login_detected:
                raise RuntimeError("Login timeout: Could not detect successful login")
            
            self._emit_event("flow_run", {"step": "login_complete"})
            
            # Give page a moment to fully load
            page.wait_for_timeout(2000)
            
            # Extract cookies from browser context
            self._emit_event("flow_run", {"step": "extracting_cookies"})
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
                raise RuntimeError("Failed to extract sessionid cookie")
            
            self._emit_event("flow_run", {
                "step": "cookies_extracted",
                "cookie_count": len(cookies),
                "has_sessionid": bool(session_id),
                "has_tt_chain_token": bool(tt_chain_token)
            })
            
            # Try to extract username from page
            username = self.config.get("username", "")
            if not username:
                try:
                    # Try to get username from profile link or data attribute
                    username_element = page.locator('[data-e2e="profile-icon"]').first
                    if username_element:
                        username_href = username_element.get_attribute("href")
                        if username_href and "/@" in username_href:
                            username = username_href.split("/@")[1].split("?")[0]
                except Exception:
                    pass
            
            if not username:
                username = "tiktok_user"  # Fallback username
            
            self._emit_event("flow_run", {"step": "username_extracted", "username": username})
            
            # Get storage state for profile reuse
            storage_state = context.storage_state()
            
            return {
                "sessionid": session_id,
                "tt_chain_token": tt_chain_token,
                "cookies": cookie_dict,
                "storage_state": storage_state,
                "username": username
            }
            
        except Exception as e:
            raise RuntimeError(f"TikTok login flow failed: {e}")
    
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
    Facebook credential flow for Graph API access.
    
    Handles OAuth flow for Facebook page/album access.
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("facebook", config)
        self.auth_url = "https://www.facebook.com/v18.0/dialog/oauth"
        self.prepare_called = False
    
    def prepare(self) -> bool:
        """Prepare Facebook credential flow."""
        self.prepare_called = True
        self._emit_event("flow_prepare", {"step": "validating_config"})
        
        # Check required configuration
        required_fields = ["app_id", "app_secret"]
        for field in required_fields:
            if not self.config.get(field):
                self.result.error_message = f"Missing required field: {field}"
                self.result.error_category = "validation"
                return False
        
        # Ensure secrets directory exists
        secrets_dir = Path("secrets")
        secrets_dir.mkdir(exist_ok=True)
        
        self._emit_event("flow_prepare", {"step": "config_validated"})
        return True
    
    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """Execute Facebook credential flow."""
        self._emit_event("flow_run", {"step": "starting_oauth"})
        
        # Build OAuth URL
        auth_params = {
            "client_id": self.config["app_id"],
            "redirect_uri": "http://localhost:8080/fb/callback",
            "scope": "pages_manage_posts,pages_read_engagement",
            "response_type": "code"
        }
        
        auth_url = f"{self.auth_url}?" + "&".join([f"{k}={v}" for k, v in auth_params.items()])
        
        # Navigate to OAuth URL
        page.goto(auth_url)
        page.wait_for_load_state()
        
        # Wait for user to complete OAuth flow
        self._emit_event("flow_run", {"step": "waiting_for_user"})
        
        try:
            # Wait for redirect to callback URL
            page.wait_for_url("**/fb/callback*", timeout=300000)
            
            # Extract authorization code
            url = page.url
            if "code=" in url:
                auth_code = url.split("code=")[1].split("&")[0]
                
                self._emit_event("flow_run", {"step": "got_auth_code"})
                
                # Exchange code for access token
                token_data = self._exchange_code_for_token(auth_code)
                
                self._emit_event("flow_run", {"step": "token_exchanged"})
                
                return {
                    "access_token": token_data.get("access_token"),
                    "expires_in": token_data.get("expires_in"),
                    "app_id": self.config["app_id"],
                    "app_secret": self.config["app_secret"]
                }
            else:
                raise RuntimeError("No authorization code found in callback")
                
        except Exception as e:
            raise RuntimeError(f"Facebook OAuth flow failed: {e}")
    
    def _exchange_code_for_token(self, auth_code: str) -> Dict[str, Any]:
        """Exchange authorization code for access token."""
        import requests
        
        data = {
            "code": auth_code,
            "client_id": self.config["app_id"],
            "client_secret": self.config["app_secret"],
            "redirect_uri": "http://localhost:8080/fb/callback",
            "grant_type": "authorization_code"
        }
        
        response = requests.post("https://graph.facebook.com/v18.0/oauth/access_token", data=data)
        response.raise_for_status()
        
        return response.json()
    
    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Persist Facebook credentials."""
        self._emit_event("flow_persist", {"step": "saving_tokens"})
        
        # Save access token to secrets file
        access_token = credentials.get("access_token")
        if access_token:
            token_path = "secrets/facebook_access_token.txt"
            if atomic_write_file(token_path, access_token):
                self.result.secret_files[token_path] = access_token
        
        # Prepare config updates
        config_updates = {
            "upload": {
                "facebook": {
                    "app_id": credentials["app_id"],
                    "app_secret": credentials["app_secret"],
                    "access_token_path": "secrets/facebook_access_token.txt",
                    "enabled": True
                }
            }
        }
        
        self._emit_event("flow_persist", {"step": "config_prepared"})
        return config_updates