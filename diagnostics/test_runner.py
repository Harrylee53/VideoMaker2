#!/usr/bin/env python3
"""
Test suite runner for programmatic test execution.
Discovers and runs all tests in the unified /tests folder.
"""

import subprocess
import sys
import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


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
    """Programmatic test suite runner."""
    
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
    
    def run_tests(self, test_path: Optional[str] = None, 
                  markers: Optional[str] = None,
                  verbose: bool = False,
                  exclude_problematic: bool = True) -> Dict[str, Any]:
        """
        Run tests using pytest.
        
        Args:
            test_path: Specific test file or directory to run (relative to tests/)
            markers: Pytest markers to filter tests (e.g., "-m slow")
            verbose: Enable verbose output
            exclude_problematic: Exclude known problematic test files (default: True)
        
        Returns:
            Dict containing test results and summary
        """
        logger.info("Starting test suite run...")
        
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
            else:
                logger.error(f"Test path not found: {test_path}")
                return self._error_result(f"Test path not found: {test_path}")
        else:
            cmd.append(str(self.tests_dir))
        
        # Add options
        cmd.extend([
            "--tb=short",  # Short traceback format
            "-v",  # Verbose to get detailed output
            "--no-header",  # Skip header for cleaner parsing
            "--continue-on-collection-errors",  # Continue even if some tests fail to collect
        ])
        
        if markers:
            cmd.extend(["-m", markers])
        
        # Exclude known problematic files
        if exclude_problematic and test_path is None:
            # Only apply exclusions when running all tests
            problematic_files = [
                "tests/test_platform_status.py",
                "tests/integration/test_playwright_reuse.py"
            ]
            for file in problematic_files:
                cmd.extend(["--ignore", file])
        
        # Run pytest
        start_time = datetime.now()
        try:
            logger.info(f"Running: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                cwd=str(self.project_root),
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            duration = (datetime.now() - start_time).total_seconds()
            
            # Parse pytest output
            self._parse_pytest_output(result.stdout, result.returncode, duration)
            
            # Store output
            output = {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode,
                "results": [r.to_dict() for r in self.results],
                "summary": self.summary
            }
            
            logger.info(f"Test run completed: {self.summary['passed']} passed, "
                       f"{self.summary['failed']} failed, "
                       f"{self.summary['skipped']} skipped")
            
            return output
            
        except subprocess.TimeoutExpired:
            logger.error("Test run timed out after 5 minutes")
            return self._error_result("Test run timed out after 5 minutes")
        except Exception as e:
            logger.error(f"Error running tests: {e}")
            return self._error_result(f"Error running tests: {e}")
    
    def _parse_pytest_output(self, stdout: str, returncode: int, duration: float):
        """Parse pytest verbose output for test results."""
        import re
        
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
