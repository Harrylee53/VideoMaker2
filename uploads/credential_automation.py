"""
Credential Automation Engine

Provides centralized orchestration for browser-driven credential retrieval
across multiple platforms with consistent persistence and error handling.
"""

from __future__ import annotations

import queue
import tempfile
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Union

from playwright.sync_api import BrowserContext, Page, sync_playwright

from config.manager import ConfigManager
from uploads.exceptions import UploadException
from utils.playwright_session_manager import PlaywrightSessionManager


class CredentialFlowStatus(Enum):
    """Status of a credential flow execution."""
    PENDING = "pending"
    PREPARING = "preparing"
    RUNNING = "running"
    PERSISTING = "persisting"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class CredentialFlowResult:
    """Result of a credential flow execution."""
    platform: str
    status: CredentialFlowStatus
    success: bool
    credentials: Dict[str, Any] = field(default_factory=dict)
    config_updates: Dict[str, Any] = field(default_factory=dict)
    secret_files: Dict[str, str] = field(default_factory=dict)  # path -> content
    error_message: Optional[str] = None
    error_category: Optional[str] = None
    started_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary."""
        return {
            "platform": self.platform,
            "status": self.status.value,
            "success": self.success,
            "credentials": self.credentials,
            "config_updates": self.config_updates,
            "secret_files": list(self.secret_files.keys()),
            "error_message": self.error_message,
            "error_category": self.error_category,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


@dataclass
class CredentialFlowEvent:
    """Event emitted during credential flow execution."""
    event_type: str
    platform: str
    flow_id: str
    timestamp: datetime = field(default_factory=datetime.now)
    data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert event to dictionary."""
        return {
            "event_type": self.event_type,
            "platform": self.platform,
            "flow_id": self.flow_id,
            "timestamp": self.timestamp.isoformat(),
            "data": self.data,
        }


class CredentialFlow(ABC):
    """
    Abstract base class for platform-specific credential flows.
    
    Each platform implementation should inherit from this class and implement
    the required lifecycle hooks. The base class provides common functionality
    for progress reporting, error handling, and persistence.
    """
    
    def __init__(self, platform: str, config: Dict[str, Any]):
        """
        Initialize the credential flow.
        
        Args:
            platform: Platform identifier (e.g., 'youtube', 'tiktok')
            config: Platform-specific configuration
        """
        self.platform = platform
        self.config = config
        self.status = CredentialFlowStatus.PENDING
        self.result = CredentialFlowResult(platform=platform, status=CredentialFlowStatus.PENDING, success=False)
        self._cancelled = False
        self._event_callback: Optional[Callable] = None
        
    def set_event_callback(self, callback: Callable[[CredentialFlowEvent], None]) -> None:
        """Set callback for receiving flow events."""
        self._event_callback = callback
    
    def set_manual_credentials(self, credentials: Dict[str, Any]) -> None:
        """
        Set manual credentials for flows that support manual input fallback.
        
        This method is called by external callers (like the GUI) to provide
        manual credentials when the flow requests them.
        
        Args:
            credentials: Dictionary containing manual credentials
        """
        self.result.credentials = credentials.copy()
        logger.debug(f"Manual credentials set for {self.platform} flow")
    
    def _emit_event(self, event_type: str, data: Optional[Dict[str, Any]] = None) -> None:
        """Emit a flow event."""
        if self._event_callback:
            event = CredentialFlowEvent(
                event_type=event_type,
                platform=self.platform,
                flow_id=id(self),
                data=data or {}
            )
            self._event_callback(event)
    
    def cancel(self) -> None:
        """Cancel the flow execution."""
        self._cancelled = True
        self.status = CredentialFlowStatus.CANCELLED
        self.result.status = CredentialFlowStatus.CANCELLED
        self._emit_event("flow_cancelled", {"platform": self.platform})
    
    def cleanup(self) -> None:
        """
        Clean up flow-specific resources.
        
        This method should be called when the flow is cancelled, fails,
        or completes to ensure proper resource cleanup.
        Default implementation does nothing - override in subclasses.
        """
        pass
    
    @abstractmethod
    def prepare(self) -> bool:
        """
        Prepare for the credential flow.
        
        This method should perform any necessary setup before launching the browser,
        such as validating configuration, checking prerequisites, etc.
        
        Returns:
            True if preparation succeeded, False otherwise
        """
        pass
    
    @abstractmethod
    def run(self, page: Page, context: BrowserContext) -> Dict[str, Any]:
        """
        Execute the credential flow in the browser.
        
        This method should implement the actual browser automation logic for
        retrieving credentials from the platform.
        
        Args:
            page: Playwright Page object
            context: Playwright BrowserContext object
            
        Returns:
            Dictionary containing retrieved credentials
            
        Raises:
            Exception: If credential retrieval fails
        """
        pass
    
    @abstractmethod
    def persist(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """
        Persist the retrieved credentials.
        
        This method should handle saving credentials to appropriate storage
        (config files, secret files, etc.) and return any configuration updates.
        
        Args:
            credentials: Retrieved credentials from the run() method
            
        Returns:
            Dictionary of configuration updates to be applied
        """
        pass


class CredentialAutomationManager:
    """
    Manager for orchestrating browser-driven credential retrieval flows.
    
    Provides a thread-safe API for launching credential flows, managing browser
    sessions, and persisting results with atomic operations.
    """
    
    _instance: Optional[CredentialAutomationManager] = None
    _lock = threading.Lock()
    
    def __init__(self):
        """Initialize the credential automation manager."""
        self._flows: Dict[str, CredentialFlow] = {}
        self._flow_threads: Dict[str, threading.Thread] = {}
        self._event_queue = queue.Queue()
        self._playwright = None
        self._browser = None
        self._context = None
        self._config_manager: Optional[ConfigManager] = None
        self._session_manager: Optional[PlaywrightSessionManager] = None
        self._shutdown = False
        
        # Lazy loading - don't import Playwright until needed
        self._playwright_imported = False
    
    @classmethod
    def get_instance(cls) -> CredentialAutomationManager:
        """Get the singleton instance of the manager."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance
    
    def set_config_manager(self, config_manager: ConfigManager) -> None:
        """Set the ConfigManager instance for persistence operations."""
        self._config_manager = config_manager
    
    def set_session_manager(self, session_manager: PlaywrightSessionManager) -> None:
        """Set the PlaywrightSessionManager for browser session reuse."""
        self._session_manager = session_manager
    
    def register_flow(self, flow: CredentialFlow) -> str:
        """
        Register a credential flow.
        
        Args:
            flow: CredentialFlow instance to register
            
        Returns:
            Flow ID for tracking
        """
        flow_id = f"{flow.platform}_{int(time.time())}_{id(flow)}"
        self._flows[flow_id] = flow
        flow.set_event_callback(self._on_flow_event)
        return flow_id
    
    def run_flow(
        self,
        flow: CredentialFlow,
        headless: bool = True,
        reuse_browser: bool = True,
        timeout: int = 300000  # 5 minutes default
    ) -> str:
        """
        Run a credential flow in a separate thread.
        
        Args:
            flow: CredentialFlow to execute
            headless: Whether to run browser in headless mode
            reuse_browser: Whether to reuse existing browser session
            timeout: Flow execution timeout in milliseconds
            
        Returns:
            Flow ID for tracking
        """
        flow_id = self.register_flow(flow)
        
        def run_flow_thread():
            try:
                self._execute_flow(flow, headless, reuse_browser, timeout)
            except Exception as e:
                flow.result.error_message = str(e)
                flow.result.error_category = "execution"
                flow.result.status = CredentialFlowStatus.FAILED
                flow.result.success = False
                flow._emit_event("flow_failed", {"error": str(e)})
        
        thread = threading.Thread(target=run_flow_thread, daemon=True)
        self._flow_threads[flow_id] = thread
        thread.start()
        
        return flow_id
    
    def cancel_flow(self, flow_id: str) -> bool:
        """
        Cancel a running flow.
        
        Args:
            flow_id: ID of the flow to cancel
            
        Returns:
            True if flow was cancelled, False if not found or already completed
        """
        if flow_id in self._flows:
            flow = self._flows[flow_id]
            flow.cancel()
            return True
        return False
    
    def get_flow_result(self, flow_id: str) -> Optional[CredentialFlowResult]:
        """
        Get the result of a flow.
        
        Args:
            flow_id: ID of the flow
            
        Returns:
            Flow result or None if not found
        """
        if flow_id in self._flows:
            return self._flows[flow_id].result
        return None
    
    def get_events(self, timeout: float = 0.1) -> list[CredentialFlowEvent]:
        """
        Get available events from the queue.
        
        Args:
            timeout: Timeout for waiting for events
            
        Returns:
            List of available events
        """
        events = []
        try:
            while True:
                event = self._event_queue.get_nowait()
                events.append(event)
        except queue.Empty:
            pass
        return events
    
    def _on_flow_event(self, event: CredentialFlowEvent) -> None:
        """Handle flow events by putting them on the queue."""
        try:
            self._event_queue.put_nowait(event)
        except queue.Full:
            pass  # Skip events if queue is full
    
    def _ensure_playwright_imported(self) -> None:
        """Lazy import of Playwright modules."""
        if not self._playwright_imported:
            # Import here to avoid startup performance impact
            from playwright.sync_api import sync_playwright
            self._playwright_sync_class = sync_playwright
            self._playwright_imported = True
    
    def _execute_flow(
        self,
        flow: CredentialFlow,
        headless: bool,
        reuse_browser: bool,
        timeout: int
    ) -> None:
        """Execute a credential flow."""
        flow.status = CredentialFlowStatus.RUNNING
        flow.result.status = CredentialFlowStatus.RUNNING
        flow.result.started_at = datetime.now()
        flow._emit_event("flow_started", {"headless": headless, "reuse_browser": reuse_browser})
        
        try:
            # Preparation phase
            flow._emit_event("flow_preparing", {})
            flow.status = CredentialFlowStatus.PREPARING
            flow.result.status = CredentialFlowStatus.PREPARING
            
            if not flow.prepare():
                raise RuntimeError("Flow preparation failed")
            
            # Browser setup phase
            flow._emit_event("flow_browser_setup", {})
            self._ensure_playwright_imported()
            
            page, context = self._get_browser_context(headless, reuse_browser, timeout)
            
            # Execution phase
            flow._emit_event("flow_executing", {})
            flow.status = CredentialFlowStatus.RUNNING
            flow.result.status = CredentialFlowStatus.RUNNING
            
            credentials = flow.run(page, context)
            
            # Persistence phase
            flow._emit_event("flow_persisting", {"credentials_count": len(credentials)})
            flow.status = CredentialFlowStatus.PERSISTING
            flow.result.status = CredentialFlowStatus.PERSISTING
            
            config_updates = flow.persist(credentials)
            
            # Success
            flow.result.credentials = credentials
            flow.result.config_updates = config_updates
            flow.result.status = CredentialFlowStatus.COMPLETED
            flow.result.success = True
            flow.result.completed_at = datetime.now()
            flow.status = CredentialFlowStatus.COMPLETED
            
            flow._emit_event("flow_completed", {
                "success": True,
                "credentials_count": len(credentials),
                "config_updates_count": len(config_updates)
            })
            
        except Exception as e:
            # Check for cancellation first
            if flow._cancelled:
                flow.result.status = CredentialFlowStatus.CANCELLED
                flow.result.success = False
                flow.result.completed_at = datetime.now()
                flow.status = CredentialFlowStatus.CANCELLED
                flow._emit_event("flow_cancelled", {"platform": flow.platform})
            else:
                # Error handling
                flow.result.error_message = str(e)
                flow.result.error_category = "execution"
                flow.result.status = CredentialFlowStatus.FAILED
                flow.result.success = False
                flow.result.completed_at = datetime.now()
                flow.status = CredentialFlowStatus.FAILED
                
                flow._emit_event("flow_failed", {"error": str(e)})
            
        finally:
            # Flow-specific cleanup
            try:
                flow.cleanup()
            except Exception:
                pass  # Don't let cleanup errors mask original errors
            
            # Browser cleanup
            if not reuse_browser:
                try:
                    if 'page' in locals() and page:
                        page.close()
                except Exception:
                    pass
    
    def _get_browser_context(
        self,
        headless: bool,
        reuse_browser: bool,
        timeout: int
    ) -> tuple[Page, BrowserContext]:
        """Get browser context for flow execution."""
        if reuse_browser and self._session_manager:
            # Try to reuse existing session
            context = self._session_manager.get_context()
            if context:
                page = context.new_page()
                return page, context
        
        # Create new browser instance
        if not self._playwright:
            self._ensure_playwright_imported()
            self._playwright = self._playwright_sync_class().start()
        
        if not self._browser or not self._browser.is_connected():
            self._browser = self._playwright.chromium.launch(
                headless=headless,
                timeout=timeout
            )
        
        if not self._context:
            self._context = self._browser.new_context(
                viewport={"width": 1280, "height": 720},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
        
        page = self._context.new_page()
        return page, self._context
    
    def cleanup(self) -> None:
        """Clean up resources."""
        self._shutdown = True
        
        # Cancel all running flows
        for flow in self._flows.values():
            flow.cancel()
        
        # Wait for threads to complete
        for thread in self._flow_threads.values():
            if thread.is_alive():
                thread.join(timeout=5.0)
        
        # Clean up browser resources
        if self._context:
            try:
                self._context.close()
            except Exception:
                pass
            self._context = None
        
        if self._browser and self._browser.is_connected():
            try:
                self._browser.close()
            except Exception:
                pass
            self._browser = None
        
        if self._playwright:
            try:
                self._playwright.stop()
            except Exception:
                pass
            self._playwright = None


# Persistence helpers
def atomic_write_file(file_path: Union[str, Path], content: str) -> bool:
    """
    Atomically write content to a file.
    
    Uses temp file + rename pattern to ensure atomic writes.
    
    Args:
        file_path: Path to write to
        content: Content to write
        
    Returns:
        True if successful, False otherwise
    """
    try:
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write to temp file first
        with tempfile.NamedTemporaryFile(
            mode='w',
            dir=file_path.parent,
            prefix=f'.{file_path.name}.tmp.',
            delete=False
        ) as tmp_file:
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        # Atomic rename
        Path(tmp_path).replace(file_path)
        return True
        
    except Exception as e:
        print(f"Failed to atomically write file {file_path}: {e}")
        return False


def persist_config_updates(
    config_updates: Dict[str, Any],
    config_manager: Optional[ConfigManager] = None
) -> bool:
    """
    Persist configuration updates using ConfigManager.
    
    Args:
        config_updates: Configuration updates to apply
        config_manager: ConfigManager instance (optional)
        
    Returns:
        True if successful, False otherwise
    """
    try:
        if config_manager:
            def deep_merge(base: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
                merged = dict(base)
                for key, value in updates.items():
                    if isinstance(value, dict) and isinstance(merged.get(key), dict):
                        merged[key] = deep_merge(merged[key], value)
                    else:
                        merged[key] = value
                return merged

            for module_key, module_data in config_updates.items():
                existing = config_manager.get_module(module_key) or {}
                merged_data = deep_merge(existing, module_data)
                config_manager.update_module(module_key, merged_data)
                config_manager.save_module(module_key, merged_data)
        else:
            # Fallback to legacy system - would need to be implemented
            # based on specific requirements
            pass
        
        return True
        
    except Exception as e:
        print(f"Failed to persist config updates: {e}")
        return False


def get_automation_manager() -> CredentialAutomationManager:
    """Get the global credential automation manager instance."""
    return CredentialAutomationManager.get_instance()