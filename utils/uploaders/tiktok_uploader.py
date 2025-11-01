"""
TikTok Uploader Module - Robust TikTok video upload automation

This module provides a hardened TikTok uploader with:
- Multiple selector fallbacks for different TikTok UIs
- Resilient waits and retry logic
- Session validation integration
- Detailed error handling and reporting
- Structured upload job processing
"""

import time
import logging
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any, Tuple
from datetime import datetime

try:
    from playwright.sync_api import Page, BrowserContext, TimeoutError as PlaywrightTimeoutError
except ImportError:
    Page = None
    BrowserContext = None
    PlaywrightTimeoutError = Exception


class UploadStatus(Enum):
    """Upload status enumeration"""
    QUEUED = "queued"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    POSTING = "posting"
    SCHEDULED = "scheduled"
    POSTED = "posted"
    FAILED = "failed"
    CANCELLED = "cancelled"


class UploadResult(Enum):
    """Upload result enumeration"""
    SUCCESS = "success"
    FAILED = "failed"
    SCHEDULED = "scheduled"
    SESSION_INVALID = "session_invalid"
    FILE_ERROR = "file_error"
    NETWORK_ERROR = "network_error"
    UI_ERROR = "ui_error"


@dataclass
class UploadJob:
    """Data class representing an upload job"""
    file_path: str
    caption: str = ""
    hashtags: str = ""
    visibility: str = "public"  # public, friends, private
    schedule_upload: bool = False
    schedule_date: Optional[str] = None
    schedule_time: Optional[str] = None
    job_id: Optional[str] = None
    
    def __post_init__(self):
        if self.job_id is None:
            self.job_id = f"upload_{int(time.time())}_{Path(self.file_path).stem}"
    
    @property
    def full_caption(self) -> str:
        """Get full caption with hashtags, limited to TikTok's 2200 character limit"""
        combined = f"{self.caption} {self.hashtags}".strip()
        return combined[:2200] if combined else " "  # Minimum content required
    
    def validate(self) -> List[str]:
        """Validate upload job parameters"""
        errors = []
        
        if not self.file_path or not Path(self.file_path).exists():
            errors.append("Video file does not exist")
        
        if self.schedule_upload:
            if not self.schedule_date:
                errors.append("Schedule date is required when scheduling upload")
            if not self.schedule_time:
                errors.append("Schedule time is required when scheduling upload")
        
        if self.visibility not in ["public", "friends", "private"]:
            errors.append("Visibility must be one of: public, friends, private")
        
        return errors


@dataclass
class UploadSession:
    """TikTok upload session information"""
    profile_dir: str
    is_valid: bool = False
    last_validated: Optional[datetime] = None
    validation_errors: List[str] = field(default_factory=list)


class TikTokUploadError(Exception):
    """Custom exception for TikTok upload errors"""
    
    def __init__(self, message: str, error_type: UploadResult = UploadResult.FAILED, 
                 context: Optional[Dict[str, Any]] = None, selector: Optional[str] = None):
        super().__init__(message)
        self.error_type = error_type
        self.context = context or {}
        self.selector = selector


class TikTokUploader:
    """
    Robust TikTok uploader with resilient automation and comprehensive error handling
    """
    
    # Multiple selector fallbacks for different TikTok UI versions
    UPLOAD_SELECTORS = [
        'input[type="file"]',
        'input[accept*="video"]',
        '[data-testid="upload-input"]',
        '.upload-input',
        '[role="button"]:has-text("Select video")',
        'button:has-text("Upload")',
        '.file-input',
        'input[name="video"]'
    ]
    
    CAPTION_SELECTORS = [
        'textarea[placeholder*="Describe your post"]',
        'textarea[placeholder*="caption"]',
        'textarea[placeholder*="describe"]',
        'textarea[placeholder*="post"]',
        '[data-testid="caption-input"]',
        '.caption-textarea',
        'textarea[aria-label*="caption"]',
        'textarea[aria-label*="describe"]'
    ]
    
    SCHEDULE_TOGGLE_SELECTORS = [
        'label:has-text("Schedule")',
        'button:has-text("Schedule")',
        '[data-testid="schedule-toggle"]',
        '.schedule-toggle',
        'input[type="checkbox"][data-schedule]',
        '.schedule-option'
    ]
    
    DATE_INPUT_SELECTORS = [
        'input[type="date"]',
        'input[placeholder*="date"]',
        '[data-testid="schedule-date"]',
        '.schedule-date-input'
    ]
    
    TIME_INPUT_SELECTORS = [
        'input[type="time"]',
        'input[placeholder*="time"]',
        '[data-testid="schedule-time"]',
        '.schedule-time-input'
    ]
    
    POST_BUTTON_SELECTORS = [
        'button:has-text("Post")',
        'button:has-text("Post now")',
        '[data-testid="post-button"]',
        '.post-button',
        'button[type="submit"]',
        '.upload-post-button'
    ]
    
    SCHEDULE_BUTTON_SELECTORS = [
        'button:has-text("Schedule")',
        'button:has-text("Schedule post")',
        '[data-testid="schedule-button"]',
        '.schedule-button'
    ]
    
    VISIBILITY_BUTTON_SELECTORS = [
        'div[role="button"]:has-text("Who can view this video")',
        'button:has-text("Privacy")',
        '[data-testid="privacy-selector"]',
        '.privacy-settings',
        'button:has-text("Visibility")'
    ]
    
    SUCCESS_INDICATORS = [
        '[data-testid="success-toast"]',
        '.success-message',
        '[role="alert"]:has-text("posted")',
        '[role="alert"]:has-text("scheduled")',
        '.upload-success',
        'text=Your video has been posted',
        'text=Your video has been scheduled'
    ]
    
    def __init__(self, profile_dir: str, log_callback: Optional[Callable[[str, str], None]] = None):
        """
        Initialize TikTok uploader
        
        Args:
            profile_dir: Path to TikTok browser profile directory
            log_callback: Optional callback for logging messages (level, message)
        """
        self.profile_dir = Path(profile_dir)
        self.log_callback = log_callback or self._default_log
        self.logger = logging.getLogger(__name__)
        
        # Session management
        self.session = UploadSession(str(self.profile_dir))
        
    def _default_log(self, level: str, message: str):
        """Default logging callback"""
        getattr(self.logger, level.lower(), self.logger.info)(message)
    
    def log(self, level: str, message: str):
        """Log message using callback"""
        self.log_callback(level, message)
    
    def validate_session(self, quick_check: bool = True) -> bool:
        """
        Validate TikTok session before upload
        
        Args:
            quick_check: If True, perform quick file-based check first
            
        Returns:
            True if session is valid, False otherwise
        """
        try:
            self.log("info", f"Validating TikTok session from {self.profile_dir}")
            
            # Quick file-based check
            if quick_check:
                quick_result = self._quick_session_check()
                if quick_result == "none":
                    self.session.validation_errors = ["No session files found"]
                    self.log("error", "No TikTok session files found")
                    return False
                elif quick_result == "expired":
                    self.session.validation_errors = ["Session files are too old"]
                    self.log("warning", "Session files appear to be expired")
                    # Still try full validation
            
            # Full validation with Playwright
            return self._full_session_validation()
            
        except Exception as e:
            error_msg = f"Session validation failed: {str(e)}"
            self.session.validation_errors = [error_msg]
            self.log("error", error_msg)
            return False
    
    def _quick_session_check(self) -> str:
        """Quick file-based session validation"""
        try:
            if not self.profile_dir.exists():
                return "none"
            
            default_dir = self.profile_dir / "Default"
            if not default_dir.exists():
                return "none"
            
            # Check for session indicators
            local_storage_dir = default_dir / "Local Storage"
            cookies_exist = any((default_dir / f).exists() for f in ["Cookies", "Login Data"])
            storage_exists = local_storage_dir.exists() and any(local_storage_dir.glob("*"))
            
            if not (cookies_exist or storage_exists):
                return "none"
            
            # Check file ages
            current_time = time.time()
            max_valid_age = 48 * 3600  # 48 hours
            max_expired_age = 7 * 24 * 3600  # 7 days
            
            recent_files_found = False
            too_old_files_found = False
            
            for file_path in default_dir.rglob("*"):
                if file_path.is_file():
                    try:
                        file_age = current_time - file_path.stat().st_mtime
                        if file_age <= max_valid_age:
                            recent_files_found = True
                            break
                        elif file_age <= max_expired_age:
                            too_old_files_found = True
                    except (OSError, AttributeError):
                        continue
            
            if recent_files_found:
                return "valid"
            elif too_old_files_found:
                return "expired"
            else:
                return "none"
                
        except Exception as e:
            self.log("warning", f"Quick session check failed: {e}")
            return "unknown"
    
    def _full_session_validation(self) -> bool:
        """Full session validation using Playwright"""
        try:
            from playwright.sync_api import sync_playwright
            
            with sync_playwright() as p:
                browser = p.chromium.launch_persistent_context(
                    user_data_dir=str(self.profile_dir),
                    headless=True,
                    args=[
                        '--disable-blink-features=AutomationControlled',
                        '--disable-web-security',
                        '--disable-background-timer-throttling'
                    ]
                )
                
                page = browser.new_page()
                try:
                    # Navigate to upload page
                    page.goto("https://www.tiktok.com/upload", timeout=20000, wait_until="domcontentloaded")
                    page.wait_for_timeout(3000)  # Allow redirects to complete
                    
                    # Check if redirected to login
                    if "login" in page.url.lower():
                        self.session.validation_errors = ["Redirected to login page"]
                        return False
                    
                    # Check for authenticated elements
                    authenticated_patterns = [
                        "tiktok.com/upload",
                        "tiktok.com/creator", 
                        "tiktokstudio/upload",
                        "studio.tiktok.com"
                    ]
                    
                    url_authenticated = any(pattern in page.url.lower() for pattern in authenticated_patterns)
                    
                    # Try to find upload-related elements
                    for selector in self.UPLOAD_SELECTORS + self.CAPTION_SELECTORS:
                        try:
                            page.wait_for_selector(selector, timeout=2000)
                            browser.close()
                            self.session.last_validated = datetime.now()
                            return True
                        except:
                            continue
                    
                    # If URL is authenticated but no elements found, still consider valid
                    if url_authenticated:
                        browser.close()
                        self.session.last_validated = datetime.now()
                        return True
                    
                    self.session.validation_errors = ["No authenticated elements found"]
                    return False
                    
                finally:
                    browser.close()
                    
        except Exception as e:
            error_msg = f"Full session validation failed: {str(e)}"
            self.session.validation_errors = [error_msg]
            self.log("error", error_msg)
            return False
    
    def upload_video(self, job: UploadJob, page: Page) -> UploadResult:
        """
        Upload a single video to TikTok
        
        Args:
            job: Upload job containing video and metadata
            page: Playwright page instance with valid session
            
        Returns:
            UploadResult indicating success or failure type
        """
        try:
            self.log("info", f"Starting upload for {job.job_id}: {Path(job.file_path).name}")
            
            # Validate job
            validation_errors = job.validate()
            if validation_errors:
                raise TikTokUploadError(
                    f"Invalid upload job: {'; '.join(validation_errors)}",
                    UploadResult.FILE_ERROR
                )
            
            # Navigate to upload page with retry
            self._navigate_to_upload_page(page)
            
            # Upload video file
            self._upload_file(page, job.file_path)
            
            # Wait for upload processing
            self._wait_for_upload_processing(page)
            
            # Fill caption and hashtags
            self._fill_caption(page, job.full_caption)
            
            # Handle scheduling if requested
            if job.schedule_upload:
                self._handle_scheduling(page, job.schedule_date, job.schedule_time)
            
            # Set visibility
            self._set_visibility(page, job.visibility)
            
            # Post or schedule the video
            if job.schedule_upload:
                self._schedule_video(page)
                return UploadResult.SCHEDULED
            else:
                self._post_video(page)
                return UploadResult.SUCCESS
                
        except TikTokUploadError:
            raise
        except Exception as e:
            raise TikTokUploadError(
                f"Upload failed: {str(e)}",
                UploadResult.FAILED,
                {"exception_type": type(e).__name__}
            )
    
    def _navigate_to_upload_page(self, page: Page, max_retries: int = 3):
        """Navigate to TikTok upload page with retry logic"""
        for attempt in range(max_retries):
            try:
                self.log("info", f"Navigating to upload page (attempt {attempt + 1}/{max_retries})")
                page.goto("https://www.tiktok.com/upload", timeout=60000, wait_until="networkidle")
                
                # Wait a bit for dynamic content to load
                page.wait_for_timeout(2000)
                
                # Check if we're on upload page or redirected
                current_url = page.url.lower()
                if "login" in current_url:
                    raise TikTokUploadError(
                        "Redirected to login page - session invalid",
                        UploadResult.SESSION_INVALID
                    )
                
                # Try to find upload interface
                for selector in self.UPLOAD_SELECTORS[:3]:  # Try main selectors first
                    try:
                        page.wait_for_selector(selector, timeout=5000)
                        self.log("info", "Successfully navigated to upload page")
                        return
                    except:
                        continue
                
                # If no main selectors found but URL looks good, continue
                if any(pattern in current_url for pattern in ["upload", "creator", "studio"]):
                    self.log("info", "Upload page URL detected, proceeding with upload")
                    return
                else:
                    raise TikTokUploadError(
                        f"Unable to find upload interface on page: {current_url}",
                        UploadResult.UI_ERROR
                    )
                    
            except PlaywrightTimeoutError:
                if attempt < max_retries - 1:
                    self.log("warning", f"Navigation timeout, retrying...")
                    page.wait_for_timeout(3000)
                    continue
                else:
                    raise TikTokUploadError(
                        "Failed to navigate to upload page after multiple attempts",
                        UploadResult.NETWORK_ERROR
                    )
            except TikTokUploadError:
                raise
            except Exception as e:
                if attempt < max_retries - 1:
                    self.log("warning", f"Navigation error: {e}, retrying...")
                    page.wait_for_timeout(3000)
                    continue
                else:
                    raise TikTokUploadError(
                        f"Navigation failed: {str(e)}",
                        UploadResult.NETWORK_ERROR
                    )
    
    def _upload_file(self, page: Page, file_path: str):
        """Upload video file using multiple selector fallbacks"""
        self.log("info", f"Uploading file: {Path(file_path).name}")
        
        upload_errors = []
        
        for i, selector in enumerate(self.UPLOAD_SELECTORS):
            try:
                self.log("info", f"Trying upload selector {i+1}/{len(self.UPLOAD_SELECTORS)}: {selector}")
                
                # Wait for element to be available
                element = page.wait_for_selector(selector, timeout=10000)
                if not element:
                    continue
                
                # Try to upload file
                element.set_input_files(file_path)
                self.log("info", "File upload initiated")
                
                # Wait a moment to see if upload starts
                page.wait_for_timeout(2000)
                
                # Check if upload was accepted (look for processing indicators)
                if self._check_upload_started(page):
                    self.log("info", "File upload accepted")
                    return
                
            except Exception as e:
                upload_errors.append(f"Selector {selector}: {str(e)}")
                self.log("warning", f"Upload selector {selector} failed: {e}")
                continue
        
        # If all selectors failed
        error_msg = f"All upload selectors failed. Errors: {'; '.join(upload_errors[:3])}"
        raise TikTokUploadError(error_msg, UploadResult.UI_ERROR, {"selector_errors": upload_errors})
    
    def _check_upload_started(self, page: Page) -> bool:
        """Check if file upload has started processing"""
        # Look for processing indicators
        processing_indicators = [
            '.upload-progress',
            '.processing-indicator',
            '[data-testid="upload-progress"]',
            'text=Processing',
            'text=Uploading',
            '.progress-bar'
        ]
        
        for indicator in processing_indicators:
            try:
                if page.wait_for_selector(indicator, timeout=3000):
                    return True
            except:
                continue
        
        # Also check if caption field appears (usually appears after upload starts)
        for selector in self.CAPTION_SELECTORS[:3]:
            try:
                if page.wait_for_selector(selector, timeout=3000):
                    return True
            except:
                continue
        
        return False
    
    def _wait_for_upload_processing(self, page: Page, timeout: int = 180):
        """Wait for upload processing to complete"""
        self.log("info", "Waiting for upload processing to complete...")
        
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                # Check for caption field (usually appears when upload is ready)
                for selector in self.CAPTION_SELECTORS:
                    try:
                        element = page.wait_for_selector(selector, timeout=5000)
                        if element and element.is_visible():
                            self.log("info", "Upload processing completed")
                            return
                    except:
                        continue
                
                # Check for completion indicators
                completion_indicators = [
                    'text=Ready to post',
                    'text=Add details',
                    '.upload-complete',
                    '[data-testid="upload-complete"]'
                ]
                
                for indicator in completion_indicators:
                    try:
                        if page.wait_for_selector(indicator, timeout=2000):
                            self.log("info", "Upload processing completed")
                            return
                    except:
                        continue
                
                # Wait before next check
                page.wait_for_timeout(2000)
                
            except Exception as e:
                self.log("warning", f"Error while checking upload progress: {e}")
                page.wait_for_timeout(2000)
                continue
        
        raise TikTokUploadError(
            "Upload processing timed out",
            UploadResult.NETWORK_ERROR,
            {"timeout": timeout}
        )
    
    def _fill_caption(self, page: Page, caption: str):
        """Fill caption using multiple selector fallbacks"""
        self.log("info", "Filling caption...")
        
        caption_errors = []
        
        for i, selector in enumerate(self.CAPTION_SELECTORS):
            try:
                self.log("info", f"Trying caption selector {i+1}/{len(self.CAPTION_SELECTORS)}: {selector}")
                
                element = page.wait_for_selector(selector, timeout=10000)
                if not element:
                    continue
                
                # Clear existing content and fill new caption
                element.fill("")
                element.fill(caption)
                
                # Verify caption was filled
                page.wait_for_timeout(1000)
                if element.input_value() or element.text_content():
                    self.log("info", "Caption filled successfully")
                    return
                
            except Exception as e:
                caption_errors.append(f"Selector {selector}: {str(e)}")
                self.log("warning", f"Caption selector {selector} failed: {e}")
                continue
        
        # If all selectors failed, try to proceed anyway (caption might be optional)
        self.log("warning", f"Could not fill caption. Errors: {'; '.join(caption_errors[:2])}")
    
    def _handle_scheduling(self, page: Page, date: str, time: str):
        """Handle video scheduling"""
        self.log("info", "Setting up scheduling...")
        
        # Find and click schedule toggle
        for selector in self.SCHEDULE_TOGGLE_SELECTORS:
            try:
                element = page.wait_for_selector(selector, timeout=10000)
                if element:
                    element.click()
                    self.log("info", "Schedule toggle activated")
                    break
            except:
                continue
        
        # Wait for schedule fields to appear
        page.wait_for_timeout(2000)
        
        # Fill date
        if date:
            for selector in self.DATE_INPUT_SELECTORS:
                try:
                    element = page.wait_for_selector(selector, timeout=5000)
                    if element:
                        element.fill(date)
                        self.log("info", f"Schedule date set: {date}")
                        break
                except:
                    continue
        
        # Fill time
        if time:
            for selector in self.TIME_INPUT_SELECTORS:
                try:
                    element = page.wait_for_selector(selector, timeout=5000)
                    if element:
                        element.fill(time)
                        self.log("info", f"Schedule time set: {time}")
                        break
                except:
                    continue
    
    def _set_visibility(self, page: Page, visibility: str):
        """Set video visibility"""
        if visibility == "public":
            return  # Default is usually public
        
        self.log("info", f"Setting visibility to: {visibility}")
        
        try:
            # Click visibility selector
            for selector in self.VISIBILITY_BUTTON_SELECTORS:
                try:
                    element = page.wait_for_selector(selector, timeout=10000)
                    if element:
                        element.click()
                        page.wait_for_timeout(1000)
                        break
                except:
                    continue
            
            # Select visibility option
            visibility_text = {
                "friends": "Friends",
                "private": "Private",
                "public": "Public"
            }.get(visibility, "Public")
            
            page.click(f'text={visibility_text}', timeout=5000)
            self.log("info", f"Visibility set to: {visibility_text}")
            
        except Exception as e:
            self.log("warning", f"Failed to set visibility: {e}")
    
    def _post_video(self, page: Page):
        """Post the video immediately"""
        self.log("info", "Posting video...")
        
        post_errors = []
        
        for selector in self.POST_BUTTON_SELECTORS:
            try:
                self.log("info", f"Trying post selector: {selector}")
                
                element = page.wait_for_selector(selector, timeout=15000)
                if element and element.is_enabled():
                    element.click()
                    
                    # Wait for posting to complete
                    self._wait_for_post_completion(page)
                    self.log("info", "Video posted successfully")
                    return
                
            except Exception as e:
                post_errors.append(f"Selector {selector}: {str(e)}")
                self.log("warning", f"Post selector {selector} failed: {e}")
                continue
        
        raise TikTokUploadError(
            f"Failed to post video. Errors: {'; '.join(post_errors[:3])}",
            UploadResult.UI_ERROR,
            {"selector_errors": post_errors}
        )
    
    def _schedule_video(self, page: Page):
        """Schedule the video for later posting"""
        self.log("info", "Scheduling video...")
        
        schedule_errors = []
        
        for selector in self.SCHEDULE_BUTTON_SELECTORS:
            try:
                self.log("info", f"Trying schedule selector: {selector}")
                
                element = page.wait_for_selector(selector, timeout=15000)
                if element and element.is_enabled():
                    element.click()
                    
                    # Wait for scheduling to complete
                    self._wait_for_post_completion(page)
                    self.log("info", "Video scheduled successfully")
                    return
                
            except Exception as e:
                schedule_errors.append(f"Selector {selector}: {str(e)}")
                self.log("warning", f"Schedule selector {selector} failed: {e}")
                continue
        
        raise TikTokUploadError(
            f"Failed to schedule video. Errors: {'; '.join(schedule_errors[:3])}",
            UploadResult.UI_ERROR,
            {"selector_errors": schedule_errors}
        )
    
    def _wait_for_post_completion(self, page: Page, timeout: int = 30):
        """Wait for post/schedule completion with success verification"""
        self.log("info", "Waiting for post completion...")
        
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                # Check for success indicators
                for selector in self.SUCCESS_INDICATORS:
                    try:
                        if page.wait_for_selector(selector, timeout=3000):
                            self.log("info", "Success indicator found")
                            return
                    except:
                        continue
                
                # Check URL changes that might indicate success
                current_url = page.url.lower()
                if any(indicator in current_url for indicator in ["success", "complete", "posted"]):
                    self.log("info", "Success URL detected")
                    return
                
                # Wait before next check
                page.wait_for_timeout(2000)
                
            except Exception as e:
                self.log("warning", f"Error while checking post completion: {e}")
                page.wait_for_timeout(2000)
                continue
        
        # If no explicit success found, check for common success patterns
        self.log("info", "No explicit success indicator found, checking for implicit success...")
        
        # Look for any positive indicators
        positive_patterns = [
            "text=Your video",
            "text=has been",
            "text=successfully",
            "text=completed",
            ".success",
            ".complete"
        ]
        
        for pattern in positive_patterns:
            try:
                if page.wait_for_selector(pattern, timeout=2000):
                    self.log("info", "Positive completion indicator found")
                    return
            except:
                continue
        
        # If still no confirmation, assume success but log warning
        self.log("warning", "No explicit completion confirmation, but proceeding with success assumption")