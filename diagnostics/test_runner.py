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
                  verbose: bool = False) -> Dict[str, Any]:
        """
        Run tests using pytest.
        
        Args:
            test_path: Specific test file or directory to run (relative to tests/)
            markers: Pytest markers to filter tests (e.g., "-m slow")
            verbose: Enable verbose output
        
        Returns:
            Dict containing test results and summary
        """
        logger.info("Starting test suite run...")
        
        # Prepare pytest command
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
            "--json-report",  # Generate JSON report
            "--json-report-file=test_results.json",
            "-v" if verbose else "-q",  # Verbose or quiet
        ])
        
        if markers:
            cmd.extend(["-m", markers])
        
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
            
            # Parse JSON report if available
            json_report_path = self.project_root / "test_results.json"
            if json_report_path.exists():
                self._parse_json_report(json_report_path)
            else:
                # Fallback to parsing stdout
                self._parse_stdout(result.stdout, result.returncode, duration)
            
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
    
    def _parse_json_report(self, report_path: Path):
        """Parse pytest JSON report."""
        try:
            with open(report_path, 'r') as f:
                report = json.load(f)
            
            # Extract summary
            summary = report.get("summary", {})
            self.summary = {
                "passed": summary.get("passed", 0),
                "failed": summary.get("failed", 0),
                "skipped": summary.get("skipped", 0),
                "error": summary.get("error", 0),
                "total": summary.get("total", 0),
                "duration": report.get("duration", 0.0)
            }
            
            # Extract individual test results
            tests = report.get("tests", [])
            for test in tests:
                outcome = test.get("outcome", "unknown")
                test_result = TestResult(
                    test_name=test.get("nodeid", "unknown"),
                    status=outcome,
                    duration=test.get("duration", 0.0),
                    error=test.get("longrepr", None) if outcome in ["failed", "error"] else None
                )
                self.results.append(test_result)
            
        except Exception as e:
            logger.error(f"Error parsing JSON report: {e}")
    
    def _parse_stdout(self, stdout: str, returncode: int, duration: float):
        """Fallback: parse pytest stdout for basic results."""
        # This is a simple parser for the summary line
        # Example: "5 passed, 2 failed, 1 skipped in 10.23s"
        
        lines = stdout.split('\n')
        for line in lines:
            if 'passed' in line or 'failed' in line:
                # Try to extract numbers
                parts = line.split()
                for i, part in enumerate(parts):
                    if 'passed' in part and i > 0:
                        try:
                            self.summary['passed'] = int(parts[i-1])
                        except ValueError:
                            pass
                    elif 'failed' in part and i > 0:
                        try:
                            self.summary['failed'] = int(parts[i-1])
                        except ValueError:
                            pass
                    elif 'skipped' in part and i > 0:
                        try:
                            self.summary['skipped'] = int(parts[i-1])
                        except ValueError:
                            pass
        
        self.summary['total'] = (self.summary['passed'] + 
                                self.summary['failed'] + 
                                self.summary['skipped'])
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
