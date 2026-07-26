"""Diagnostics service - wrapper around existing diagnostics module."""

import asyncio
import logging
import platform
import shutil
import subprocess
import sys
import time
import re
from typing import Any, Dict, Optional, Callable, List
from pathlib import Path
from datetime import datetime

from backend.utils.runtime import app_root

project_root = app_root()
sys.path.insert(0, str(project_root))

logger = logging.getLogger("backend.diagnostics_service")

# Heartbeat interval for long-running tests (seconds)
HEARTBEAT_INTERVAL = 10

# Diagnostic test execution timeout (seconds)
DIAGNOSTIC_TIMEOUT = 600.0

# Test execution timeouts (seconds)
TEST_COLLECTION_TIMEOUT = 60
TEST_PROCESS_WAIT_TIMEOUT = 60
TEST_EXECUTION_TIMEOUT = 600


class DiagnosticsService:
    """Service for system diagnostics and test execution."""

    def __init__(self):
        self._test_logs: list = []
        self._progress_callback: Optional[Callable] = None
        self._total_tests: int = 0
        self._completed_tests: int = 0
        self._system_info_cache: Optional[Dict[str, Any]] = None
        self._system_info_cached_at = 0.0
        self._system_info_lock = asyncio.Lock()

    def set_progress_callback(self, callback: Optional[Callable]):
        """Set callback for progress updates during test execution."""
        self._progress_callback = callback

    @staticmethod
    def _format_progress_bar(completed: int, total: int, width: int = 30) -> str:
        """Format a visual progress bar."""
        if total > 0:
            filled = int(width * completed / total)
        else:
            filled = 0
        bar = '=' * filled + ' ' * (width - filled)
        percentage = (100 * completed / total) if total > 0 else 0
        return f"[{bar}] {completed}/{total} tests ({percentage:.0f}%)"

    def _report_progress(self, message: str, completed: int = None, total: int = None):
        """Report progress via callback if available."""
        if self._progress_callback:
            comp = completed if completed is not None else self._completed_tests
            tot = total if total is not None else self._total_tests
            try:
                self._progress_callback(message, comp, tot)
            except Exception as e:
                logger.warning(f"Progress callback error: {e}")

    def _get_progress_percentage(self) -> float:
        """Calculate current progress percentage."""
        if self._total_tests > 0:
            return (self._completed_tests / self._total_tests) * 100
        return 0.0

    async def run_diagnostics(self, include_tests: bool = False) -> Dict[str, Any]:
        """Run full diagnostics, optionally including test suite."""
        results: Dict[str, Any] = {
            "python": {
                "version": sys.version,
                "executable": sys.executable,
            },
            "system": {
                "platform": platform.platform(),
                "machine": platform.machine(),
                "processor": platform.processor(),
            },
            "dependencies": {
                "ffmpeg": shutil.which("ffmpeg") is not None,
            },
        }

        try:
            from diagnostics.orchestrator import run_diagnostics_workflow as run_existing_diagnostics

            existing = run_existing_diagnostics(include_tests=False)
            results["app_diagnostics"] = existing
        except Exception as e:
            import traceback
            logger.info(f"Existing diagnostics module not available: {e}")
            logger.info(f"Traceback: {traceback.format_exc()}")
            results["app_diagnostics"] = None

        # Run tests if requested
        if include_tests:
            test_results = await self.run_tests_with_logs()
            results["test_results"] = test_results

        return results

    async def run_tests_with_logs(
        self, 
        test_path: Optional[str] = None,
        markers: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Run tests and capture detailed logs.
        
        Args:
            test_path: Specific test file or directory to run (relative to tests/)
            markers: Pytest markers to filter tests
            
        Returns:
            Dict containing test results, summary, and detailed logs
        """
        self._test_logs = []
        
        # Run tests in thread pool to avoid blocking
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError as e:
            raise RuntimeError("No running event loop in run_tests_with_logs") from e
        
        def log_callback(message: str, level: str = "info"):
            """Add log entry and stream to diagnostics tab (thread-safe)."""
            entry = {
                "timestamp": datetime.now().isoformat(),
                "level": level,
                "message": message
            }
            self._test_logs.append(entry)
            
            # Stream to diagnostics tab via progress WebSocket (thread-safe)
            def _publish():
                try:
                    from backend.utils.websocket_manager import manager
                    if "[DEBUG]" in message:
                        logger.info(f"[WS DEBUG] About to publish: {message[:100]}")
                    manager.publish_progress(
                        task_id="test_execution",
                        operation="test_log",
                        percentage=self._get_progress_percentage(),
                        message=message,
                        results={"log_entry": entry}
                    )
                except Exception as ws_error:
                    logger.warning(f"WebSocket publish error: {ws_error}")
            
            try:
                loop.call_soon_threadsafe(_publish)
            except Exception as e:
                logger.warning(f"Failed to schedule thread-safe publish: {e}")
        
        try:
            result = await loop.run_in_executor(
                None,
                self._run_pytest_sync,
                test_path,
                markers,
                log_callback
            )
            return result
        except Exception as e:
            logger.error(f"Error running tests: {e}")
            return {
                "success": False,
                "error": str(e),
                "logs": self._test_logs,
                "summary": {
                    "passed": 0,
                    "failed": 0,
                    "skipped": 0,
                    "error": 1,
                    "total": 0,
                    "duration": 0.0
                }
            }

    def _run_pytest_sync(
        self,
        test_path: Optional[str],
        markers: Optional[str],
        log_callback: Callable
    ) -> Dict[str, Any]:
        """Run pytest synchronously with real-time streaming output and progress tracking."""
        
        tests_dir = project_root / "tests"
        
        # Reset progress tracking
        self._total_tests = 0
        self._completed_tests = 0
        
        log_callback("Starting test execution...", "info")
        log_callback(f"Tests directory: {tests_dir}", "info")
        
        # Build pytest command
        cmd = [sys.executable, "-m", "pytest"]
        
        if test_path:
            full_path = tests_dir / test_path
            if full_path.exists():
                cmd.append(str(full_path))
                log_callback(f"Running specific tests: {test_path}", "info")
            else:
                log_callback(f"Test path not found: {test_path}", "error")
                return {
                    "success": False,
                    "error": f"Test path not found: {test_path}",
                    "logs": self._test_logs,
                    "summary": {"passed": 0, "failed": 0, "skipped": 0, "error": 1, "total": 0, "duration": 0.0}
                }
        else:
            cmd.append(str(tests_dir))
            log_callback("Running all tests", "info")
        
        # Add pytest options for detailed output
        cmd.extend([
            "-v",  # Verbose output
            "--tb=long",  # Long traceback format for error details
            "--no-header",
            "-W", "ignore::DeprecationWarning",  # Ignore deprecation warnings
            "--continue-on-collection-errors",
        ])
        
        # Exclude known problematic files
        problematic_files = [
            "tests/test_platform_status.py",
            "tests/integration/test_playwright_reuse.py",
            "tests/gui/test_layout_fix.py",  # Calls mainloop() which blocks indefinitely
        ]
        for file in problematic_files:
            cmd.extend(["--ignore", file])
        
        if markers:
            cmd.extend(["-m", markers])
            log_callback(f"Using markers: {markers}", "info")
        
        log_callback(f"Command: {' '.join(cmd)}", "debug")
        
        # First, collect tests to get count for progress tracking
        self._collect_tests(cmd, log_callback)
        
        start_time = datetime.now()
        output_lines: List[str] = []
        
        try:
            # Use Popen for real-time streaming output
            process = subprocess.Popen(
                cmd,
                cwd=str(project_root),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,  # Merge stderr into stdout
                text=True,
                bufsize=1  # Line buffered
            )
            
            last_heartbeat_time = time.time()
            line_count = 0
            timeout_occurred = False
            
            log_callback("[DEBUG] Starting to read pytest output stream...", "info")
            
            # Read and stream output in real-time
            for line in process.stdout:
                line = line.rstrip('\n\r')
                output_lines.append(line)
                line_count += 1
                
                # Log every 50 lines for debugging
                if line_count % 50 == 0:
                    log_callback(f"[DEBUG] Read {line_count} lines, process poll: {process.poll()}", "info")
                
                # Stream ALL output lines (not just PASSED/FAILED/ERROR)
                if line.strip():
                    # Determine log level based on content
                    if 'PASSED' in line:
                        log_callback(line, "info")
                        self._completed_tests += 1
                        # Show progress bar after each test
                        progress_bar = self._format_progress_bar(
                            self._completed_tests, self._total_tests
                        )
                        log_callback(progress_bar, "info")
                        self._report_progress(line[:80], self._completed_tests, self._total_tests)
                    elif 'FAILED' in line or 'ERROR' in line:
                        log_callback(line, "error")
                        # Use regex to detect test completion - match patterns like ::test_name, ::test_name[param], or ::Class::test_name
                        if re.search(r'::([\w:]+)(?:\[.*\])?\b', line):
                            self._completed_tests += 1
                            progress_bar = self._format_progress_bar(
                                self._completed_tests, self._total_tests
                            )
                            log_callback(progress_bar, "error")
                            self._report_progress(line[:80], self._completed_tests, self._total_tests)
                    elif 'SKIPPED' in line:
                        log_callback(line, "warning")
                        self._completed_tests += 1
                        progress_bar = self._format_progress_bar(
                            self._completed_tests, self._total_tests
                        )
                        log_callback(progress_bar, "warning")
                        self._report_progress(line[:80], self._completed_tests, self._total_tests)
                    elif 'test' in line.lower() and ('collected' in line.lower() or 'selected' in line.lower()):
                        # Test collection info
                        log_callback(line, "info")
                        # Try to extract test count
                        match = re.search(r'(\d+)\s+test', line)
                        if match and self._total_tests == 0:
                            self._total_tests = int(match.group(1))
                            log_callback(f"Total tests to run: {self._total_tests}", "info")
                    else:
                        # Log all other output (collection progress, imports, etc.)
                        log_callback(line, "debug")
                
                # Heartbeat for long-running tests
                current_time = time.time()
                elapsed_time = current_time - start_time
                
                # Check for overall execution timeout
                if elapsed_time > TEST_EXECUTION_TIMEOUT:
                    log_callback(f"[TIMEOUT] Test execution exceeded {TEST_EXECUTION_TIMEOUT}s, terminating...", "error")
                    timeout_occurred = True
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    break
                
                if current_time - last_heartbeat_time > HEARTBEAT_INTERVAL:
                    elapsed = (datetime.now() - start_time).total_seconds()
                    log_callback(f"[HEARTBEAT] Still running tests... ({elapsed:.0f}s elapsed)", "info")
                    log_callback(f"[DEBUG] Process poll: {process.poll()}, lines read: {line_count}", "info")
                    last_heartbeat_time = current_time
            
            # Loop exited - log why
            log_callback(f"[DEBUG] Output stream ended. Total lines: {line_count}, process poll: {process.poll()}", "info")
            
            # Handle timeout occurred
            if timeout_occurred:
                return {
                    "success": False,
                    "returncode": -1,
                    "logs": self._test_logs,
                    "summary": {"passed": 0, "failed": 0, "skipped": 0, "error": 1, "total": 0, "duration": (datetime.now() - start_time).total_seconds()},
                    "tests": [],
                    "error": f"Test execution timed out after {TEST_EXECUTION_TIMEOUT} seconds"
                }
            
            # Check if process is still running (can happen if pytest-timeout killed a test)
            if process.poll() is None:
                log_callback("[DEBUG] Process still running after stream ended, waiting for completion...", "warning")
                try:
                    # Wait with shorter timeout since output stream already ended
                    returncode = process.wait(timeout=TEST_PROCESS_WAIT_TIMEOUT)
                    log_callback(f"[DEBUG] Process exited with code {returncode}", "info")
                except subprocess.TimeoutExpired:
                    log_callback("[DEBUG] Process didn't exit cleanly, terminating...", "error")
                    process.terminate()
                    try:
                        returncode = process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                        returncode = -1
            else:
                returncode = process.poll()
            
            duration = (datetime.now() - start_time).total_seconds()
            log_callback(f"Test execution completed in {duration:.2f}s", "info")
            
            # Combine all output
            full_output = '\n'.join(output_lines)
            
            # Parse test results
            test_results = self._parse_pytest_output(full_output, log_callback)
            
            # Extract failure details
            failures = self._extract_failures(full_output)
            
            return {
                "success": returncode == 0,
                "returncode": returncode,
                "logs": self._test_logs,
                "summary": test_results["summary"],
                "tests": test_results["tests"],
                "failures": failures,
                "raw_output": {
                    "stdout": full_output,
                    "stderr": ""
                }
            }
            
        except Exception as e:
            log_callback(f"Error executing tests: {e}", "error")
            import traceback
            log_callback(f"[DEBUG] Exception traceback: {traceback.format_exc()}", "error")
            return {
                "success": False,
                "error": str(e),
                "logs": self._test_logs,
                "summary": {"passed": 0, "failed": 0, "skipped": 0, "error": 1, "total": 0, "duration": 0.0}
            }

    def _collect_tests(self, cmd: List[str], log_callback: Callable) -> None:
        """Collect tests to get total count for progress tracking."""
        collect_cmd = cmd + ["--collect-only", "-q"]
        try:
            collect_result = subprocess.run(
                collect_cmd,
                cwd=str(project_root),
                capture_output=True,
                text=True,
                timeout=TEST_COLLECTION_TIMEOUT
            )
            
            # Parse test count from collection output
            match = re.search(r'(\d+)\s+test', collect_result.stdout)
            if match:
                self._total_tests = int(match.group(1))
                log_callback(f"Collected {self._total_tests} tests to run", "info")
                self._report_progress(f"Collected {self._total_tests} tests", 0, self._total_tests)
        except subprocess.TimeoutExpired:
            log_callback("Test collection timed out, proceeding without count", "warning")
        except Exception as e:
            log_callback(f"Could not collect tests: {e}", "warning")
            self._total_tests = 0

    def _handle_timeout(
        self, 
        output_lines: List[str], 
        start_time: datetime, 
        log_callback: Callable
    ) -> Dict[str, Any]:
        """Handle timeout gracefully by parsing partial output."""
        log_callback("Test execution timed out after 10 minutes", "error")
        
        # Parse partial results from collected output
        full_output = '\n'.join(output_lines)
        partial_results = self._parse_pytest_output(full_output, log_callback)
        
        # Mark as timeout
        partial_results["summary"]["error"] = 1
        partial_results["summary"]["timeout"] = True
        partial_results["summary"]["duration"] = DIAGNOSTIC_TIMEOUT
        
        # Log partial results
        log_callback(
            f"Partial results: {partial_results['summary']['passed']} passed, "
            f"{partial_results['summary']['failed']} failed, "
            f"{partial_results['summary']['skipped']} skipped",
            "warning"
        )
        
        return {
            "success": False,
            "error": "Test execution timed out after 10 minutes",
            "logs": self._test_logs,
            "summary": partial_results["summary"],
            "tests": partial_results["tests"],
            "failures": self._extract_failures(full_output),
            "raw_output": {
                "stdout": full_output,
                "stderr": ""
            },
            "timeout": True
        }

    def _parse_pytest_output(self, stdout: str, log_callback: Callable) -> Dict[str, Any]:
        """Parse pytest output for test results."""
        
        tests = []
        summary = {
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "error": 0,
            "total": 0,
            "duration": 0.0
        }
        
        lines = stdout.split('\n')
        
        # Parse individual test results
        # Format: "tests/test_file.py::test_name PASSED" or "FAILED" or "SKIPPED"
        test_pattern = re.compile(r'^(PASSED|FAILED|SKIPPED|ERROR)\s+([\w/\.\-:]+)')
        alt_pattern = re.compile(r'^([\w/\.\-:]+)\s+(PASSED|FAILED|SKIPPED|ERROR)')
        
        for line in lines:
            line = line.strip()
            
            # Try both patterns
            match = test_pattern.match(line) or alt_pattern.match(line)
            if match:
                if match.group(1) in ['PASSED', 'FAILED', 'SKIPPED', 'ERROR']:
                    status = match.group(1).lower()
                    test_name = match.group(2)
                else:
                    test_name = match.group(1)
                    status = match.group(2).lower()
                
                tests.append({
                    "name": test_name,
                    "status": status
                })
                
                if status == 'passed':
                    summary['passed'] += 1
                elif status == 'failed':
                    summary['failed'] += 1
                elif status == 'skipped':
                    summary['skipped'] += 1
                elif status == 'error':
                    summary['error'] += 1
        
        # Parse summary line as fallback
        # Format: "==== 5 passed, 2 failed, 1 skipped in 10.23s ===="
        summary_pattern = re.compile(r'(\d+)\s+(passed|failed|skipped|error|warnings?)')
        for line in lines:
            if 'passed' in line or 'failed' in line:
                matches = summary_pattern.findall(line)
                for count, status in matches:
                    # Normalize status
                    status = status.rstrip('s')  # Remove plural 's'
                    if status in summary:
                        if summary[status] == 0:  # Only update if not already set
                            summary[status] = int(count)
            
            # Extract duration
            duration_match = re.search(r'in\s+([\d.]+)s', line)
            if duration_match:
                summary['duration'] = float(duration_match.group(1))
        
        # Calculate total
        summary['total'] = summary['passed'] + summary['failed'] + summary['skipped'] + summary['error']
        
        log_callback(f"Test summary: {summary['passed']} passed, {summary['failed']} failed, {summary['skipped']} skipped", "info")
        
        return {"tests": tests, "summary": summary}

    def _extract_failures(self, stdout: str) -> list:
        """Extract detailed failure information from pytest output."""
        
        failures = []
        lines = stdout.split('\n')
        
        current_failure = None
        in_failure = False
        
        for i, line in enumerate(lines):
            # Detect start of failure section
            if '= FAILURES =' in line or 'FAILED' in line:
                in_failure = True
            
            # Detect test name in failure
            test_match = re.match(r'_{5,}\s*([\w/\.\-:]+)\s*_{5,}', line)
            if test_match:
                if current_failure:
                    failures.append(current_failure)
                current_failure = {
                    "test_name": test_match.group(1),
                    "error_type": None,
                    "error_message": None,
                    "traceback": []
                }
            
            # Capture traceback and error details (only when in failure section)
            if in_failure and current_failure is not None:
                current_failure["traceback"].append(line)
                
                # Look for error type (e.g., AssertionError, ValueError)
                error_match = re.match(r'(\w+Error|\w+Exception):\s*(.+)', line)
                if error_match:
                    current_failure["error_type"] = error_match.group(1)
                    current_failure["error_message"] = error_match.group(2)
        
        if current_failure:
            failures.append(current_failure)
        
        return failures

    async def get_system_info(self) -> Dict[str, Any]:
        """Get concurrently-probed system information with a 45-second cache."""
        if self._system_info_cache and time.monotonic() - self._system_info_cached_at < 45:
            return self._system_info_cache

        async with self._system_info_lock:
            if self._system_info_cache and time.monotonic() - self._system_info_cached_at < 45:
                return self._system_info_cache
            ram_info, cpu_info, gpu_info = await asyncio.gather(
                asyncio.to_thread(self._probe_ram),
                asyncio.to_thread(self._probe_cpu),
                asyncio.to_thread(self._probe_gpu),
            )
            result = {
                "python_version": sys.version,
                "os": platform.system(),
                "os_version": platform.version(),
                "architecture": platform.architecture(),
                "hostname": platform.node(),
                "ram": ram_info,
                "cpu": cpu_info,
                "gpu": gpu_info,
            }
            self._system_info_cache = result
            self._system_info_cached_at = time.monotonic()
            return result

    @staticmethod
    def _probe_ram() -> Dict[str, Any]:
        """Probe RAM without blocking the event loop."""
        try:
            import psutil
            memory = psutil.virtual_memory()
            return {
                "total_gb": round(memory.total / (1024**3), 2),
                "available_gb": round(memory.available / (1024**3), 2),
                "used_gb": round(memory.used / (1024**3), 2),
                "percentage": memory.percent,
            }
        except ImportError:
            return {"error": "psutil not available"}

    @staticmethod
    def _probe_cpu() -> Dict[str, Any]:
        """Probe CPU without blocking the event loop."""
        try:
            import psutil
            frequency = psutil.cpu_freq()
            return {
                "physical_cores": psutil.cpu_count(logical=False),
                "total_cores": psutil.cpu_count(logical=True),
                "max_frequency_mhz": frequency.max if frequency else None,
                "current_frequency_mhz": frequency.current if frequency else None,
                "usage_percentage": psutil.cpu_percent(interval=0.1),
            }
        except ImportError:
            return {"error": "psutil not available"}

    @staticmethod
    def _probe_gpu() -> Dict[str, Any]:
        """Probe GPUs without blocking the event loop."""
        try:
            import GPUtil
            gpus = GPUtil.getGPUs()
            if gpus:
                return {
                    "count": len(gpus),
                    "gpus": [
                        {
                            "id": gpu.id,
                            "name": gpu.name,
                            "memory_total_mb": gpu.memoryTotal,
                            "memory_free_mb": gpu.memoryFree,
                            "memory_used_mb": gpu.memoryUsed,
                            "utilization_percentage": gpu.load * 100,
                            "temperature_celsius": gpu.temperature
                        }
                        for gpu in gpus
                    ]
                }
            else:
                return {"count": 0, "gpus": []}
        except ImportError:
            return {"error": "GPUtil not available"}
        except Exception:
            return {"error": "GPU detection failed"}
