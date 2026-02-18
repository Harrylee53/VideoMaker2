#!/usr/bin/env python3
"""
Test suite runner for programmatic test execution.
Discovers and runs all tests in the unified /tests folder.

Features:
- Real-time progress streaming with callbacks
- Per-test timeout support (prevents hanging tests)
- Configurable test markers (skip slow/integration tests by default)
- Live logging output
- Progress bar visualization
- Heartbeat for long-running tests
"""

import subprocess
import sys
import json
import time
import re
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# Heartbeat interval for long-running tests (seconds)
HEARTBEAT_INTERVAL = 10


class TestResult:
    """Result from a test run."""
    
    def __init__(self, test_name: str, status: str, duration: float, 
                 error: Optional[str] = None):
        self.test_name = test_name
        self.status = status  # passed, failed, skipped, error
        self.duration = duration
        self.error = error
        self.timestamp = datetime.now().isoformat()
    
    def to_dict(self) -> Dict:
        return {
            "test_name": self.test_name,
            "status": self.status,
            "duration": self.duration,
            "error": self.error,
            "timestamp": self.timestamp
        }


class TestSuiteRunner:
    """Programmatic test suite runner with real-time progress tracking."""
    
    # Default timeout per test in seconds (prevents hanging)
    DEFAULT_TEST_TIMEOUT = 30  # 30 seconds per test
    
    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = project_root or Path(__file__).parent.parent
        self.tests_dir = self.project_root / "tests"
        self.results: List[TestResult] = []
        self.summary = {
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "error": 0,
            "total": 0,
            "duration": 0.0
        }
        
        # Progress callback for real-time updates
        self.progress_callback: Optional[Callable] = None
        self.log_callback: Optional[Callable] = None
        
        # Track test count for progress
        self._total_tests = 0
        self._completed_tests = 0
        
        # Heartbeat tracking
        self._last_heartbeat_time = 0.0
        self._start_time = None
    
    def set_progress_callback(self, callback: Callable[[str, int, int], None]) -> None:
        """Set callback for progress updates: callback(message, completed, total)"""
        self.progress_callback = callback
    
    def set_log_callback(self, callback: Callable[[str], None]) -> None:
        """Set callback for log output: callback(log_message)"""
        self.log_callback = callback
    
    @staticmethod
    def _format_progress_bar(completed: int, total: int, width: int = 30) -> str:
        """Format a visual progress bar."""
        if total > 0:
            filled = int(width * completed / total)
            percentage = 100 * completed / total
        else:
            filled = 0
            percentage = 0
        bar = '=' * filled + ' ' * (width - filled)
        return f"[{bar}] {completed}/{total} tests ({percentage:.0f}%)"
    
    def _log(self, message: str) -> None:
        """Log message to callback if available, otherwise use logger."""
        if self.log_callback:
            self.log_callback(message)
        logger.info(message)
    
    def _report_progress(self, message: str) -> None:
        """Report progress with test count."""
        if self.progress_callback:
            self.progress_callback(message, self._completed_tests, self._total_tests)
    
    def _check_heartbeat(self) -> bool:
        """Check if heartbeat is needed and emit if so."""
        current_time = time.time()
        if current_time - self._last_heartbeat_time > HEARTBEAT_INTERVAL:
            if self._start_time:
                elapsed = current_time - self._start_time
                self._log(f"[HEARTBEAT] Still running tests... ({elapsed:.0f}s elapsed)")
            self._last_heartbeat_time = current_time
            return True
        return False
    
    def run_tests(self, test_path: Optional[str] = None, 
                  markers: Optional[str] = None,
                  verbose: bool = False,
                  exclude_problematic: bool = True,
                  timeout: int = 600) -> Dict[str, Any]:
        """
        Run tests using pytest with real-time progress.
        
        Args:
            test_path: Specific test file or directory to run (relative to tests/)
            markers: Pytest markers to filter tests (e.g., "-m slow")
            verbose: Enable verbose output
            exclude_problematic: Exclude known problematic test files (default: True)
            timeout: Overall timeout in seconds (default: 600 = 10 minutes)
        
        Returns:
            Dict containing test results and summary
        """
        self._log("Starting test suite run...")
        self._completed_tests = 0
        self._total_tests = 0
        self.results = []
        self.summary = {
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "error": 0,
            "total": 0,
            "duration": 0.0
        }
        
        # Prepare pytest command - check for venv pytest first
        venv_pytest = self.project_root / ".venv" / "bin" / "pytest"
        if venv_pytest.exists():
            cmd = [str(venv_pytest)]
        else:
            # Fallback to python -m pytest
            cmd = [sys.executable, "-m", "pytest"]
        
        # Add test path
        if test_path:
            full_path = self.tests_dir / test_path
            if full_path.exists():
                cmd.append(str(full_path))
                self._log(f"Running tests in: {test_path}")
            else:
                logger.error(f"Test path not found: {test_path}")
                return self._error_result(f"Test path not found: {test_path}")
        else:
            cmd.append(str(self.tests_dir))
            self._log(f"Running all tests in: {self.tests_dir}")
        
        # Add options - use long traceback for debugging
        cmd.extend([
            "--tb=short",  # Short traceback format
            "-v",  # Verbose to get detailed output
            "--no-header",  # Skip header for cleaner parsing
            "--continue-on-collection-errors",  # Continue even if some tests fail to collect
        ])
        
        # Add timeout plugin support if available
        cmd.extend([
            f"--timeout={self.DEFAULT_TEST_TIMEOUT}",  # Per-test timeout
            "-W", "ignore::DeprecationWarning",  # Suppress deprecation warnings
        ])
        
        if markers:
            cmd.extend(["-m", markers])
            self._log(f"Using markers: {markers}")
        
        # Exclude known problematic files
        if exclude_problematic and test_path is None:
            # Only apply exclusions when running all tests
            problematic_files = [
                "tests/test_platform_status.py",
                "tests/integration/test_playwright_reuse.py",
                # Also exclude uploads tests that hang (they make real network calls)
                "tests/uploads/test_tiktok_adapter.py",
                "tests/uploads/test_facebook_adapter.py",
                "tests/uploads/test_instagram_adapter.py",
                "tests/uploads/test_youtube_adapter.py",
            ]
            for file in problematic_files:
                cmd.extend(["--ignore", file])
            self._log(f"Excluding {len(problematic_files)} problematic test files")
        
        # First, collect tests to get count
        self._log("Collecting tests...")
        collect_cmd = cmd + ["--collect-only", "-q"]
        try:
            collect_result = subprocess.run(
                collect_cmd,
                cwd=str(self.project_root),
                capture_output=True,
                text=True,
                timeout=60
            )
            
            # Parse test count from collection output
            import re
            # Look for patterns like "X tests collected" or "selected Y tests"
            match = re.search(r'(\d+)\s+test', collect_result.stdout)
            if match:
                self._total_tests = int(match.group(1))
                self._log(f"Found {self._total_tests} tests to run")
                self._report_progress(f"Found {self._total_tests} tests")
        except Exception as e:
            self._log(f"Could not collect tests: {e}")
            self._total_tests = 0
        
        # Run pytest with streaming output
        start_time = datetime.now()
        self._start_time = time.time()
        self._last_heartbeat_time = self._start_time
        
        # Use Popen for streaming output - merge stderr into stdout
        process = subprocess.Popen(
            cmd,
            cwd=str(self.project_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,  # Merge stderr into stdout
            text=True,
            bufsize=1
        )
        
        # Read output in real-time - ALL lines
        output_lines = []
        
        # Read line by line in real-time
        for line in process.stdout:
            line = line.rstrip('\n\r')
            output_lines.append(line)
            
            # Stream ALL output lines
            if line.strip():
                # Check for test results
                if "PASSED" in line:
                    self._completed_tests += 1
                    self._log(f"[{self._completed_tests}/{self._total_tests}] {line}")
                    progress_bar = self._format_progress_bar(self._completed_tests, self._total_tests)
                    self._log(progress_bar)
                    self._report_progress(f"Running: {line[:80]}")
                elif "FAILED" in line or "ERROR" in line:
                    self._completed_tests += 1
                    self._log(f"[{self._completed_tests}/{self._total_tests}] {line}")
                    progress_bar = self._format_progress_bar(self._completed_tests, self._total_tests)
                    self._log(progress_bar)
                    self._report_progress(f"Running: {line[:80]}")
                elif "SKIPPED" in line:
                    self._completed_tests += 1
                    self._log(f"[{self._completed_tests}/{self._total_tests}] {line}")
                    progress_bar = self._format_progress_bar(self._completed_tests, self._total_tests)
                    self._log(progress_bar)
                    self._report_progress(f"Running: {line[:80]}")
                elif 'test' in line.lower() and ('collected' in line.lower() or 'selected' in line.lower()):
                    # Test collection info
                    self._log(line)
                    match = re.search(r'(\d+)\s+test', line)
                    if match and self._total_tests == 0:
                        self._total_tests = int(match.group(1))
                        self._log(f"Total tests to run: {self._total_tests}")
                else:
                    # Log ALL other output (collection progress, imports, setup, etc.)
                    self._log(line)
            
            # Check for heartbeat
            self._check_heartbeat()
        
        # Wait for process with timeout
        try:
            returncode = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self._log(f"Test run timed out after {timeout} seconds")
            process.kill()
            process.wait()
            returncode = -1
            output_lines.append("Test execution timed out!")
        
        duration = (datetime.now() - start_time).total_seconds()
        
        # Combine output
        full_stdout = '\n'.join(output_lines)
        
        self._log(f"Test execution completed in {duration:.2f}s")
        
        # Parse pytest output
        self._parse_pytest_output(full_stdout, returncode, duration)
        
        # Final progress report
        self._report_progress(f"Completed: {self.summary['passed']} passed, {self.summary['failed']} failed")
        
        # Store output
        output = {
            "stdout": full_stdout,
            "stderr": "",  # Already merged into stdout
            "returncode": returncode,
            "results": [r.to_dict() for r in self.results],
            "summary": self.summary
        }
        
        self._log(f"Test run completed: {self.summary['passed']} passed, "
                 f"{self.summary['failed']} failed, "
                 f"{self.summary['skipped']} skipped")
        
        return output

    def _parse_pytest_output(self, stdout: str, returncode: int, duration: float):
        """Parse pytest verbose output for test results."""
        
        lines = stdout.split('\n')
        
        # Parse individual test results from verbose output
        # Format: "tests/test_file.py::test_name PASSED" or "FAILED" or "SKIPPED"
        test_pattern = re.compile(r'^([\w/\.\-:]+)\s+(PASSED|FAILED|SKIPPED|ERROR)')
        
        for line in lines:
            match = test_pattern.match(line.strip())
            if match:
                test_name = match.group(1)
                status = match.group(2).lower()
                
                test_result = TestResult(
                    test_name=test_name,
                    status=status,
                    duration=0.0,  # Individual durations not available without plugin
                    error=None  # Error details captured separately
                )
                self.results.append(test_result)
                
                # Update summary
                if status == 'passed':
                    self.summary['passed'] += 1
                elif status == 'failed':
                    self.summary['failed'] += 1
                elif status == 'skipped':
                    self.summary['skipped'] += 1
                elif status == 'error':
                    self.summary['error'] += 1
        
        # Parse summary line as fallback
        # Format: "==== 5 passed, 2 failed, 1 skipped in 10.23s ===="
        summary_pattern = re.compile(r'(\d+)\s+(passed|failed|skipped|error)')
        for line in lines:
            if 'passed' in line or 'failed' in line or 'skipped' in line:
                matches = summary_pattern.findall(line)
                for count, status in matches:
                    if status not in self.summary:
                        continue
                    # Only update if we don't have results from parsing individual tests
                    if self.summary[status] == 0:
                        self.summary[status] = int(count)
        
        # Calculate total
        self.summary['total'] = (self.summary['passed'] + 
                                self.summary['failed'] + 
                                self.summary['skipped'] +
                                self.summary['error'])
        self.summary['duration'] = duration
    
    def _error_result(self, error_msg: str) -> Dict[str, Any]:
        """Return error result structure."""
        return {
            "stdout": "",
            "stderr": error_msg,
            "returncode": -1,
            "results": [],
            "summary": {
                "passed": 0,
                "failed": 0,
                "skipped": 0,
                "error": 1,
                "total": 0,
                "duration": 0.0
            }
        }
    
    def run_specific_test_dir(self, subdir: str) -> Dict[str, Any]:
        """Run tests in a specific subdirectory."""
        return self.run_tests(test_path=subdir)
    
    def run_unit_tests(self) -> Dict[str, Any]:
        """Run only unit tests."""
        return self.run_specific_test_dir("unit")
    
    def run_integration_tests(self) -> Dict[str, Any]:
        """Run only integration tests."""
        return self.run_specific_test_dir("integration")
    
    def run_config_tests(self) -> Dict[str, Any]:
        """Run only config tests."""
        return self.run_specific_test_dir("config")
    
    def run_upload_tests(self) -> Dict[str, Any]:
        """Run only upload tests."""
        return self.run_specific_test_dir("uploads")
    
    def run_gui_tests(self) -> Dict[str, Any]:
        """Run only GUI tests."""
        return self.run_specific_test_dir("gui")


def run_all_tests(verbose: bool = False) -> Dict[str, Any]:
    """Run all tests in the test suite."""
    runner = TestSuiteRunner()
    return runner.run_tests(verbose=verbose)


def run_quick_tests() -> Dict[str, Any]:
    """Run quick tests (unit tests only)."""
    runner = TestSuiteRunner()
    return runner.run_unit_tests()


if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    
    # Run all tests
    results = run_all_tests(verbose=True)
    
    # Print summary
    summary = results.get("summary", {})
    print(f"\n=== TEST SUMMARY ===")
    print(f"Total: {summary.get('total', 0)}")
    print(f"Passed: {summary.get('passed', 0)}")
    print(f"Failed: {summary.get('failed', 0)}")
    print(f"Skipped: {summary.get('skipped', 0)}")
    print(f"Duration: {summary.get('duration', 0):.2f}s")
    
    sys.exit(0 if summary.get('failed', 0) == 0 else 1)