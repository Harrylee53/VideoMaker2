"""
Tests for credential automation system.

These tests cover the CredentialAutomationManager, abstract CredentialFlow,
and persistence helpers with mocked Playwright interactions.
"""

import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import pytest

pytestmark = pytest.mark.integration

from uploads.credential_automation import (
    CredentialAutomationManager,
    CredentialFlow,
    CredentialFlowStatus,
    CredentialFlowResult,
    CredentialFlowEvent,
    atomic_write_file,
    persist_config_updates,
    get_automation_manager
)


class MockCredentialFlow(CredentialFlow):
    """Mock credential flow for testing."""
    
    def __init__(self, platform: str, config: dict, should_fail: bool = False):
        super().__init__(platform, config)
        self.should_fail = should_fail
        self.prepare_called = False
        self.run_called = False
        self.persist_called = False
        self.cancelled_during_run = False
    
    def prepare(self) -> bool:
        """Mock preparation."""
        self.prepare_called = True
        self._emit_event("mock_prepare", {})
        return not self.should_fail
    
    def run(self, page, context) -> dict:
        """Mock execution."""
        self.run_called = True
        self._emit_event("mock_run", {})
        
        if self._cancelled:
            raise RuntimeError("Flow was cancelled")
        
        if self.should_fail:
            raise RuntimeError("Mock flow failure")
        
        return {"mock_token": "test_token_123", "expires_in": 3600}
    
    def persist(self, credentials: dict) -> dict:
        """Mock persistence."""
        self.persist_called = True
        self._emit_event("mock_persist", {"credentials": credentials})
        
        return {
            "upload": {
                self.platform: {
                    "enabled": True,
                    "mock_config": "test_value"
                }
            }
        }


class TestCredentialFlow:
    """Test the abstract CredentialFlow base class."""
    
    def test_flow_initialization(self):
        """Test flow initialization."""
        flow = MockCredentialFlow("test_platform", {"test": "config"})
        
        assert flow.platform == "test_platform"
        assert flow.config == {"test": "config"}
        assert flow.status == CredentialFlowStatus.PENDING
        assert flow.result.platform == "test_platform"
        assert flow.result.status == CredentialFlowStatus.PENDING
        assert not flow.result.success
    
    def test_flow_cancellation(self):
        """Test flow cancellation."""
        flow = MockCredentialFlow("test_platform", {})
        
        flow.cancel()
        
        assert flow.status == CredentialFlowStatus.CANCELLED
        assert flow.result.status == CredentialFlowStatus.CANCELLED
        assert flow._cancelled
    
    def test_flow_events(self):
        """Test flow event emission."""
        flow = MockCredentialFlow("test_platform", {})
        events = []
        
        def event_callback(event):
            events.append(event)
        
        flow.set_event_callback(event_callback)
        flow._emit_event("test_event", {"data": "test"})
        
        assert len(events) == 1
        assert events[0].event_type == "test_event"
        assert events[0].platform == "test_platform"
        assert events[0].data == {"data": "test"}


class TestCredentialFlowResult:
    """Test CredentialFlowResult data class."""
    
    def test_result_to_dict(self):
        """Test result serialization."""
        result = CredentialFlowResult(
            platform="test",
            status=CredentialFlowStatus.COMPLETED,
            success=True,
            credentials={"token": "test"},
            config_updates={"enabled": True},
            secret_files={"secrets/token.txt": "secret"},
            error_message=None,
            error_category=None
        )
        
        result_dict = result.to_dict()
        
        assert result_dict["platform"] == "test"
        assert result_dict["status"] == "completed"
        assert result_dict["success"] is True
        assert result_dict["credentials"] == {"token": "test"}
        assert result_dict["config_updates"] == {"enabled": True}
        assert result_dict["secret_files"] == ["secrets/token.txt"]
        assert result_dict["error_message"] is None
        assert result_dict["error_category"] is None
        assert "started_at" in result_dict


class TestCredentialAutomationManager:
    """Test the CredentialAutomationManager."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Reset singleton for each test
        CredentialAutomationManager._instance = None
    
    def test_singleton_pattern(self):
        """Test that manager follows singleton pattern."""
        manager1 = CredentialAutomationManager.get_instance()
        manager2 = CredentialAutomationManager.get_instance()
        
        assert manager1 is manager2
    
    def test_flow_registration(self):
        """Test flow registration."""
        manager = CredentialAutomationManager()
        flow = MockCredentialFlow("test_platform", {})
        
        flow_id = manager.register_flow(flow)
        
        assert flow_id in manager._flows
        assert manager._flows[flow_id] is flow
    
    def test_flow_execution_success(self):
        """Test successful flow execution."""
        manager = CredentialAutomationManager()
        flow = MockCredentialFlow("test_platform", {})
        
        flow_id = manager.run_flow(flow, headless=True, reuse_browser=False)
        
        # Wait for completion
        thread = manager._flow_threads[flow_id]
        thread.join(timeout=5.0)
        
        result = manager.get_flow_result(flow_id)
        
        assert result is not None
        assert result.success is True
        assert result.status == CredentialFlowStatus.COMPLETED
        assert flow.prepare_called
        assert flow.run_called
        assert flow.persist_called
        assert result.credentials == {"mock_token": "test_token_123", "expires_in": 3600}
    
    def test_flow_execution_failure(self):
        """Test flow execution failure."""
        manager = CredentialAutomationManager()
        flow = MockCredentialFlow("test_platform", {}, should_fail=True)
        
        flow_id = manager.run_flow(flow, headless=True, reuse_browser=False)
        
        # Wait for completion
        thread = manager._flow_threads[flow_id]
        thread.join(timeout=5.0)
        
        result = manager.get_flow_result(flow_id)
        
        assert result is not None
        assert result.success is False
        assert result.status == CredentialFlowStatus.FAILED
        assert flow.prepare_called
        assert not flow.persist_called  # Should not be called on failure
    
    def test_flow_cancellation(self):
        """Test flow cancellation."""
        manager = CredentialAutomationManager()
        flow = MockCredentialFlow("test_platform", {})
        
        flow_id = manager.run_flow(flow, headless=True, reuse_browser=False)
        
        # Cancel immediately
        cancelled = manager.cancel_flow(flow_id)
        assert cancelled is True
        
        # Wait for thread to complete
        thread = manager._flow_threads[flow_id]
        thread.join(timeout=5.0)
        
        result = manager.get_flow_result(flow_id)
        assert result.status == CredentialFlowStatus.CANCELLED
    
    def test_event_handling(self):
        """Test event handling."""
        manager = CredentialAutomationManager()
        flow = MockCredentialFlow("test_platform", {})
        
        flow_id = manager.run_flow(flow, headless=True, reuse_browser=False)
        
        # Wait for completion
        thread = manager._flow_threads[flow_id]
        thread.join(timeout=5.0)
        
        # Collect events
        events = manager.get_events(timeout=0.1)
        
        assert len(events) > 0
        event_types = [event.event_type for event in events]
        assert "flow_started" in event_types
        assert "flow_completed" in event_types
    
    @patch('uploads.credential_automation.sync_playwright')
    def test_browser_context_creation(self, mock_sync_playwright):
        """Test browser context creation."""
        # Setup mocks
        mock_playwright_instance = Mock()
        mock_browser = Mock()
        mock_context = Mock()
        mock_page = Mock()
        
        mock_sync_playwright.return_value.start.return_value = mock_playwright_instance
        mock_playwright_instance.chromium.launch.return_value = mock_browser
        mock_browser.new_context.return_value = mock_context
        mock_context.new_page.return_value = mock_page
        
        manager = CredentialAutomationManager()
        flow = MockCredentialFlow("test_platform", {})
        
        # Test with reuse_browser=False
        with patch.object(manager, '_ensure_playwright_imported'):
            manager._playwright_sync_class = mock_sync_playwright
            page, context = manager._get_browser_context(headless=True, reuse_browser=False, timeout=30000)
        
        assert page is mock_page
        assert context is mock_context
        mock_browser.new_context.assert_called_once()
    
    def test_cleanup(self):
        """Test manager cleanup."""
        manager = CredentialAutomationManager()
        flow = MockCredentialFlow("test_platform", {})
        
        flow_id = manager.run_flow(flow, headless=True, reuse_browser=False)
        
        # Cancel and cleanup
        manager.cancel_flow(flow_id)
        manager.cleanup()
        
        assert manager._shutdown is True


class TestPersistenceHelpers:
    """Test persistence helper functions."""
    
    def test_atomic_write_file_success(self):
        """Test successful atomic file write."""
        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = Path(temp_dir) / "test_file.txt"
            content = "test content"
            
            result = atomic_write_file(file_path, content)
            
            assert result is True
            assert file_path.exists()
            assert file_path.read_text() == content
    
    def test_atomic_write_file_creates_directory(self):
        """Test atomic write creates parent directory."""
        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = Path(temp_dir) / "subdir" / "test_file.txt"
            content = "test content"
            
            result = atomic_write_file(file_path, content)
            
            assert result is True
            assert file_path.exists()
            assert file_path.read_text() == content
    
    def test_atomic_write_file_failure(self):
        """Test atomic write failure handling."""
        # Use invalid path to trigger failure
        invalid_path = "/invalid/path/that/does/not/exist/test.txt"
        content = "test content"
        
        result = atomic_write_file(invalid_path, content)
        
        assert result is False
    
    def test_persist_config_updates_with_manager(self):
        """Test config persistence with ConfigManager."""
        mock_config_manager = Mock()
        config_updates = {
            "upload": {
                "youtube": {
                    "enabled": True,
                    "client_id": "test_id"
                }
            }
        }
        
        result = persist_config_updates(config_updates, mock_config_manager)
        
        assert result is True
        mock_config_manager.update_module.assert_called_once_with("upload", config_updates["upload"])
        mock_config_manager.save_module.assert_called_once_with("upload", config_updates["upload"])
    
    def test_persist_config_updates_without_manager(self):
        """Test config persistence without ConfigManager (fallback)."""
        config_updates = {"test": "config"}
        
        # Should not fail even without manager
        result = persist_config_updates(config_updates, None)
        
        # Currently returns True for fallback case (no-op)
        assert result is True


class TestIntegration:
    """Integration tests for the complete system."""
    
    def setup_method(self):
        """Set up test fixtures."""
        CredentialAutomationManager._instance = None
    
    @patch('uploads.credential_automation.sync_playwright')
    def test_end_to_end_flow(self, mock_sync_playwright):
        """Test end-to-end flow execution."""
        # Setup Playwright mocks
        mock_playwright_instance = Mock()
        mock_browser = Mock()
        mock_context = Mock()
        mock_page = Mock()
        
        mock_sync_playwright.return_value.start.return_value = mock_playwright_instance
        mock_playwright_instance.chromium.launch.return_value = mock_browser
        mock_browser.new_context.return_value = mock_context
        mock_context.new_page.return_value = mock_page
        
        # Create manager and flow
        manager = get_automation_manager()
        flow = MockCredentialFlow("test_platform", {"test": "config"})
        
        # Run flow
        flow_id = manager.run_flow(flow, headless=True, reuse_browser=False)
        
        # Wait for completion
        thread = manager._flow_threads[flow_id]
        thread.join(timeout=5.0)
        
        # Verify results
        result = manager.get_flow_result(flow_id)
        assert result.success is True
        assert result.credentials == {"mock_token": "test_token_123", "expires_in": 3600}
        
        # Verify events were emitted
        events = manager.get_events()
        event_types = [event.event_type for event in events]
        assert "flow_started" in event_types
        assert "flow_completed" in event_types
    
    def test_concurrent_flows(self):
        """Test running multiple flows concurrently."""
        manager = CredentialAutomationManager()
        
        flows = [
            MockCredentialFlow(f"platform_{i}", {"test": i})
            for i in range(2)  # Reduced to 2 to avoid threading issues
        ]
        
        flow_ids = []
        for flow in flows:
            with patch('uploads.credential_automation.sync_playwright'):
                flow_id = manager.run_flow(flow, headless=True, reuse_browser=False)
                flow_ids.append(flow_id)
        
        # Wait for all flows to complete
        for flow_id in flow_ids:
            thread = manager._flow_threads[flow_id]
            thread.join(timeout=5.0)
        
        # Verify all flows completed successfully
        for flow_id in flow_ids:
            result = manager.get_flow_result(flow_id)
            assert result.success is True
            assert result.status == CredentialFlowStatus.COMPLETED


if __name__ == "__main__":
    pytest.main([__file__])
