"""
Session Validation Module - Enhanced TikTok session management

This module provides enhanced session validation utilities that can be used
by both the GUI and the TikTok uploader for consistent session management.
"""

import time
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Callable

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class SessionStatus:
    """Session status enumeration"""
    VALID = "valid"
    INVALID = "invalid"
    EXPIRED = "expired"
    UNKNOWN = "unknown"
    NONE = "none"


class SessionValidator:
    """
    Enhanced TikTok session validator with comprehensive checking and caching
    """
    
    def __init__(self, profile_dir: str, log_callback: Optional[Callable[[str, str], None]] = None):
        """
        Initialize session validator
        
        Args:
            profile_dir: Path to TikTok browser profile directory
            log_callback: Optional callback for logging messages (level, message)
        """
        self.profile_dir = Path(profile_dir)
        self.log_callback = log_callback or self._default_log
        self.logger = logging.getLogger(__name__)
        
        # Cache for validation results
        self._last_validation: Optional[datetime] = None
        self._last_status: Optional[str] = None
        self._validation_cache_duration = 300  # 5 minutes
        
    def _default_log(self, level: str, message: str):
        """Default logging callback"""
        getattr(self.logger, level.lower(), self.logger.info)(message)
    
    def log(self, level: str, message: str):
        """Log message using callback"""
        self.log_callback(level, message)
    
    def validate_session(self, force_full: bool = False, timeout: int = 30) -> Tuple[SessionStatus, List[str]]:
        """
        Validate TikTok session with caching and comprehensive checking
        
        Args:
            force_full: Force full validation even if cached result exists
            timeout: Timeout for full validation in seconds
            
        Returns:
            Tuple of (SessionStatus, list of validation errors)
        """
        current_time = datetime.now()
        
        # Check cache first
        if (not force_full and 
            self._last_validation and 
            self._last_status and 
            (current_time - self._last_validation).seconds < self._validation_cache_duration):
            
            self.log("info", f"Using cached session status: {self._last_status}")
            # Return the cached status string directly (SessionStatus constants are strings)
            errors = [] if self._last_status == SessionStatus.VALID else ["Cached validation result"]
            return self._last_status, errors
        
        try:
            self.log("info", "Starting session validation...")
            
            # Phase 1: Quick file-based check
            quick_result = self._quick_file_check()
            
            if quick_result == SessionStatus.NONE:
                self.log("error", "No TikTok session files found")
                self._cache_result(SessionStatus.NONE, current_time)
                return SessionStatus.NONE, ["No session files found"]
            
            elif quick_result == SessionStatus.EXPIRED:
                self.log("warning", "Session files appear to be expired")
                # Still try full validation
            
            # Phase 2: Full Playwright validation
            if sync_playwright is None:
                error = "Playwright not available for full validation"
                self.log("error", error)
                self._cache_result(SessionStatus.UNKNOWN, current_time)
                return SessionStatus.UNKNOWN, [error]
            
            full_status, errors = self._full_playwright_validation(timeout)
            
            # full_status is already a string (SessionStatus constants are strings)
            self._cache_result(full_status, current_time)
            return full_status, errors
            
        except Exception as e:
            error_msg = f"Session validation failed: {str(e)}"
            self.log("error", error_msg)
            self._cache_result(SessionStatus.UNKNOWN, current_time)
            return SessionStatus.UNKNOWN, [error_msg]
    
    def _cache_result(self, status: str, timestamp: datetime):
        """Cache validation result"""
        self._last_status = status
        self._last_validation = timestamp
    
    def _quick_file_check(self) -> SessionStatus:
        """
        Perform quick file-based session validation
        
        Returns:
            SessionStatus based on file analysis
        """
        try:
            if not self.profile_dir.exists():
                return SessionStatus.NONE
            
            default_dir = self.profile_dir / "Default"
            if not default_dir.exists():
                return SessionStatus.NONE
            
            # Check for session indicators
            session_indicators = self._check_session_indicators(default_dir)
            if not session_indicators:
                return SessionStatus.NONE
            
            # Analyze file ages
            file_status = self._analyze_file_ages(default_dir)
            
            return file_status
            
        except Exception as e:
            self.log("warning", f"Quick file check failed: {e}")
            return SessionStatus.UNKNOWN
    
    def _check_session_indicators(self, default_dir: Path) -> bool:
        """Check for session file indicators"""
        try:
            # Check for key session files
            session_files = ["Cookies", "Login Data", "Cookies-journal", "Login Data-journal"]
            cookies_exist = any((default_dir / f).exists() for f in session_files)
            
            # Check for local storage
            local_storage_dir = default_dir / "Local Storage"
            storage_exists = local_storage_dir.exists() and any(local_storage_dir.glob("*"))
            
            # Check for session storage
            session_storage_dir = default_dir / "Session Storage"
            session_storage_exists = session_storage_dir.exists() and any(session_storage_dir.glob("*"))
            
            # Check for other browser data
            other_data = [
                "Web Data", "History", "Preferences", "QuotaManager",
                "Network", "GPUCache", "Code Cache"
            ]
            other_data_exists = any((default_dir / f).exists() for f in other_data)
            
            has_indicators = cookies_exist or storage_exists or session_storage_exists or other_data_exists
            
            if has_indicators:
                self.log("info", f"Session indicators found: cookies={cookies_exist}, storage={storage_exists}, session_storage={session_storage_exists}, other_data={other_data_exists}")
            
            return has_indicators
            
        except Exception as e:
            self.log("warning", f"Error checking session indicators: {e}")
            return False
    
    def _analyze_file_ages(self, default_dir: Path) -> SessionStatus:
        """Analyze file modification times to determine session freshness"""
        try:
            current_time = time.time()
            
            # Define age thresholds
            very_recent_threshold = 1 * 3600    # 1 hour
            valid_threshold = 48 * 3600         # 48 hours  
            expired_threshold = 7 * 24 * 3600   # 7 days
            
            very_recent_files = 0
            recent_files = 0
            old_files = 0
            very_old_files = 0
            
            # Analyze relevant files
            relevant_extensions = [".db", ".json", ".dat", ".log", ""]
            
            for file_path in default_dir.rglob("*"):
                if not file_path.is_file():
                    continue
                
                # Skip certain file types that aren't relevant
                if any(skip in str(file_path).lower() for skip in ["cache", "temp", "tmp"]):
                    continue
                
                try:
                    file_age = current_time - file_path.stat().st_mtime
                    
                    if file_age <= very_recent_threshold:
                        very_recent_files += 1
                    elif file_age <= valid_threshold:
                        recent_files += 1
                    elif file_age <= expired_threshold:
                        old_files += 1
                    else:
                        very_old_files += 1
                        
                except (OSError, AttributeError):
                    continue
            
            self.log("info", f"File age analysis: very_recent={very_recent_files}, recent={recent_files}, old={old_files}, very_old={very_old_files}")
            
            # Determine status based on file ages
            if very_recent_files > 0:
                return SessionStatus.VALID
            elif recent_files > 0:
                return SessionStatus.VALID
            elif old_files > 0:
                return SessionStatus.EXPIRED
            elif very_old_files > 0:
                return SessionStatus.EXPIRED
            else:
                return SessionStatus.NONE
                
        except Exception as e:
            self.log("warning", f"Error analyzing file ages: {e}")
            return SessionStatus.UNKNOWN
    
    def _full_playwright_validation(self, timeout: int) -> Tuple[SessionStatus, List[str]]:
        """
        Perform full Playwright-based session validation
        
        Args:
            timeout: Validation timeout in seconds
            
        Returns:
            Tuple of (SessionStatus, list of validation errors)
        """
        errors = []
        
        try:
            with sync_playwright() as p:
                # Launch browser with session
                browser = p.chromium.launch_persistent_context(
                    user_data_dir=str(self.profile_dir),
                    headless=True,
                    args=[
                        '--disable-blink-features=AutomationControlled',
                        '--disable-web-security',
                        '--disable-background-timer-throttling',
                        '--no-sandbox',
                        '--disable-dev-shm-usage'
                    ]
                )
                
                page = browser.new_page()
                
                try:
                    # Test navigation to upload page
                    self.log("info", "Testing navigation to TikTok upload page...")
                    page.goto("https://www.tiktok.com/upload", timeout=timeout * 1000, wait_until="domcontentloaded")
                    
                    # Wait for redirects to complete
                    page.wait_for_timeout(3000)
                    
                    current_url = page.url.lower()
                    self.log("info", f"Current URL after navigation: {current_url}")
                    
                    # Check if redirected to login
                    if "login" in current_url or "signin" in current_url:
                        errors.append("Redirected to login page - session invalid")
                        return SessionStatus.INVALID, errors
                    
                    # Check if we're on an authenticated page
                    authenticated_patterns = [
                        "tiktok.com/upload",
                        "tiktok.com/creator",
                        "tiktokstudio/upload", 
                        "studio.tiktok.com",
                        "tiktok.com/@"  # Profile pages
                    ]
                    
                    url_authenticated = any(pattern in current_url for pattern in authenticated_patterns)
                    
                    if not url_authenticated:
                        errors.append(f"Not on authenticated page: {current_url}")
                        return SessionStatus.INVALID, errors
                    
                    # Test for authenticated elements
                    authenticated_found = self._check_authenticated_elements(page)
                    
                    if authenticated_found:
                        self.log("info", "Session validation successful - authenticated elements found")
                        return SessionStatus.VALID, []
                    else:
                        # Additional test: try to access profile
                        profile_test = self._test_profile_access(browser)
                        if profile_test:
                            self.log("info", "Session validation successful - profile access confirmed")
                            return SessionStatus.VALID, []
                        else:
                            errors.append("No authenticated elements found and profile access failed")
                            return SessionStatus.INVALID, errors
                
                finally:
                    browser.close()
                    
        except Exception as e:
            error_msg = f"Playwright validation failed: {str(e)}"
            self.log("error", error_msg)
            errors.append(error_msg)
            return SessionStatus.UNKNOWN, errors
    
    def _check_authenticated_elements(self, page) -> bool:
        """Check for elements that indicate authenticated session"""
        try:
            # Comprehensive list of authenticated element selectors
            authenticated_selectors = [
                # Upload-related elements
                '[data-testid*="upload"]',
                '[aria-label*="Upload"]',
                '[role="button"]:has-text("Upload")',
                '.upload-button',
                'input[type="file"][accept*="video"]',
                
                # Caption/input elements
                'textarea[placeholder*="caption"]',
                'textarea[placeholder*="describe"]',
                'textarea[placeholder*="post"]',
                '[data-testid="caption-input"]',
                
                # Profile/user elements
                '[href*="profile"]',
                '.profile-icon',
                '.user-avatar',
                '.header-profile',
                '[data-testid="user-menu"]',
                
                # Creator/Studio elements
                '[data-testid="creator-nav"]',
                '.studio-nav',
                'text=Creator tools',
                'text=Analytics',
                
                # General authenticated indicators
                '.logout-button',
                '[data-testid="logout"]',
                'text=Log out',
                'text=Settings'
            ]
            
            for selector in authenticated_selectors:
                try:
                    element = page.wait_for_selector(selector, timeout=2000)
                    if element and element.is_visible():
                        self.log("info", f"Found authenticated element: {selector}")
                        return True
                except:
                    continue
            
            return False
            
        except Exception as e:
            self.log("warning", f"Error checking authenticated elements: {e}")
            return False
    
    def _test_profile_access(self, browser) -> bool:
        """Test if we can access profile pages (indicates valid session)"""
        try:
            test_page = browser.new_page()
            
            # Try to access a generic profile page
            test_page.goto("https://www.tiktok.com/@test", timeout=10000, wait_until="domcontentloaded")
            
            # If we're not redirected to login, session is likely valid
            current_url = test_page.url.lower()
            profile_valid = "login" not in current_url and "signin" not in current_url
            
            test_page.close()
            
            if profile_valid:
                self.log("info", "Profile access test successful")
            
            return profile_valid
            
        except Exception as e:
            self.log("warning", f"Profile access test failed: {e}")
            return False
    
    def get_session_info(self) -> Dict[str, any]:
        """
        Get comprehensive session information
        
        Returns:
            Dictionary with session details
        """
        info = {
            "profile_dir": str(self.profile_dir),
            "profile_exists": self.profile_dir.exists(),
            "last_validation": self._last_validation.isoformat() if self._last_validation else None,
            "last_status": self._last_status,
            "session_files": [],
            "file_ages": {},
            "indicators": {}
        }
        
        try:
            if self.profile_dir.exists():
                default_dir = self.profile_dir / "Default"
                if default_dir.exists():
                    # Get session files
                    session_files = []
                    current_time = time.time()
                    
                    for file_path in default_dir.rglob("*"):
                        if file_path.is_file():
                            try:
                                file_age_seconds = current_time - file_path.stat().st_mtime
                                file_age_hours = file_age_seconds / 3600
                                
                                session_files.append({
                                    "name": file_path.name,
                                    "path": str(file_path.relative_to(self.profile_dir)),
                                    "size": file_path.stat().st_size,
                                    "age_hours": round(file_age_hours, 2),
                                    "modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
                                })
                            except:
                                continue
                    
                    info["session_files"] = sorted(session_files, key=lambda x: x["age_hours"])
                    info["indicators"] = {
                        "cookies": any((default_dir / f).exists() for f in ["Cookies", "Login Data"]),
                        "local_storage": (default_dir / "Local Storage").exists(),
                        "session_storage": (default_dir / "Session Storage").exists(),
                        "browser_data": any((default_dir / f).exists() for f in ["Web Data", "History", "Preferences"])
                    }
        
        except Exception as e:
            info["error"] = str(e)
        
        return info
    
    def clear_cache(self):
        """Clear validation cache"""
        self._last_validation = None
        self._last_status = None
        self.log("info", "Session validation cache cleared")