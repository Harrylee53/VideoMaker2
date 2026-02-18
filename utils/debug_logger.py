"""Debug logging module for capturing video generation failure details."""

import os
import sys
import platform
import datetime
import random
import string
import threading
import traceback
from pathlib import Path
from typing import Optional, List


class DebugLogger:
    """Handles creating debug logs when video generation fails.
    
    This class captures detailed information about video generation failures
    including timestamps, error messages, system information, process output,
    configuration details (sanitized), and stack traces.
    
    Thread-safe for use with GUI applications.
    
    Attributes:
        log_dir: Directory where debug logs are saved.
        log_path: Path to the current log file.
        _captured_output: List of captured output lines.
        _lock: Thread lock for thread-safe operations.
    """
    
    def __init__(self, log_dir: Optional[str] = None):
        """Initialize the DebugLogger.
        
        Args:
            log_dir: Directory to save debug logs. Defaults to /Debuglogs in root.
        """
        if log_dir is None:
            root_dir = Path(__file__).parent.parent
            log_dir = root_dir / "Debuglogs"
        
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        self.log_path: Optional[Path] = None
        self._captured_output: List[str] = []
        self._lock = threading.Lock()
    
    def start_capture(self) -> None:
        """Start capturing output lines.
        
        This method initializes the capture of output lines for the current
        video generation attempt. Call this before starting video generation.
        """
        with self._lock:
            self._captured_output = []
            self.log_path = None
    
    def add_output(self, line: str) -> None:
        """Add a line to the captured output.
        
        Args:
            line: The output line to capture.
        """
        with self._lock:
            self._captured_output.append(line)
    
    def save_failure_log(
        self,
        error_msg: str,
        exception_obj: Optional[BaseException] = None,
        config_info: Optional[dict] = None
    ) -> Path:
        """Save the full log on failure.
        
        Args:
            error_msg: The error message describing the failure.
            exception_obj: Optional exception object for stack trace.
            config_info: Optional configuration dictionary (will be sanitized).
        
        Returns:
            Path to the saved log file.
        """
        timestamp = datetime.datetime.now()
        filename = self._generate_filename(timestamp)
        self.log_path = self.log_dir / filename
        
        system_info = self._get_system_info()
        stack_trace = self._get_stack_trace(exception_obj)
        sanitized_config = self._sanitize_config(config_info)
        
        with self._lock:
            captured_output = self._captured_output.copy()
        
        log_content = self._build_log_content(
            timestamp=timestamp,
            error_msg=error_msg,
            system_info=system_info,
            captured_output=captured_output,
            sanitized_config=sanitized_config,
            stack_trace=stack_trace
        )
        
        with open(self.log_path, "w", encoding="utf-8") as f:
            f.write(log_content)
        
        return self.log_path
    
    def get_log_path(self) -> Optional[Path]:
        """Return the path to the saved log file.
        
        Returns:
            Path to the log file, or None if no log has been saved yet.
        """
        return self.log_path
    
    def _generate_filename(self, timestamp: datetime.datetime) -> str:
        """Generate a unique log filename with timestamp and random component.
        
        Args:
            timestamp: The timestamp for the filename.
        
        Returns:
            Generated filename string.
        """
        random_suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
        return f"video_fail_{timestamp.strftime('%Y%m%d_%H%M%S')}_{random_suffix}.log"
    
    def _get_system_info(self) -> dict:
        """Gather system information.
        
        Returns:
            Dictionary containing system information.
        """
        return {
            "os": platform.system(),
            "os_version": platform.version(),
            "os_release": platform.release(),
            "architecture": platform.machine(),
            "processor": platform.processor(),
            "python_version": platform.python_version(),
            "python_executable": sys.executable,
        }
    
    def _get_stack_trace(self, exception_obj: Optional[BaseException]) -> str:
        """Get the stack trace from an exception.
        
        Args:
            exception_obj: Optional exception object.
        
        Returns:
            Formatted stack trace string.
        """
        if exception_obj is not None:
            return "".join(traceback.format_exception(type(exception_obj), exception_obj, exception_obj.__traceback__))
        
        return "".join(traceback.format_stack())
    
    def _sanitize_config(self, config_info: Optional[dict]) -> dict:
        """Sanitize configuration by removing sensitive information.
        
        Args:
            config_info: Configuration dictionary to sanitize.
        
        Returns:
            Sanitized configuration dictionary.
        """
        if config_info is None:
            return {}
        
        sensitive_keys = {
            "password", "passwd", "secret", "token", "api_key", "apikey",
            "client_secret", "access_token", "refresh_token", "auth",
            "credential", "private_key", "authorization", "bearer",
            "session_id", "cookies", "cookie"
        }
        
        sanitized = {}
        for key, value in config_info.items():
            key_lower = key.lower()
            if any(sens in key_lower for sens in sensitive_keys):
                sanitized[key] = "***REDACTED***"
            elif isinstance(value, dict):
                sanitized[key] = self._sanitize_config(value)
            elif isinstance(value, str) and len(value) > 100:
                sanitized[key] = value[:50] + "***TRUNCATED***"
            else:
                sanitized[key] = value
        
        return sanitized
    
    def _build_log_content(
        self,
        timestamp: datetime.datetime,
        error_msg: str,
        system_info: dict,
        captured_output: List[str],
        sanitized_config: dict,
        stack_trace: str
    ) -> str:
        """Build the formatted log content.
        
        Args:
            timestamp: Failure timestamp.
            error_msg: Error message.
            system_info: System information dictionary.
            captured_output: List of captured output lines.
            sanitized_config: Sanitized configuration dictionary.
            stack_trace: Formatted stack trace.
        
        Returns:
            Complete formatted log content as string.
        """
        lines = []
        lines.append("=" * 60)
        lines.append("VIDEO GENERATION FAILURE DEBUG LOG")
        lines.append("=" * 60)
        lines.append(f"Timestamp: {timestamp.isoformat()}")
        lines.append("")
        
        lines.append("-" * 60)
        lines.append("ERROR MESSAGE")
        lines.append("-" * 60)
        lines.append(error_msg)
        lines.append("")
        
        lines.append("-" * 60)
        lines.append("SYSTEM INFORMATION")
        lines.append("-" * 60)
        for key, value in system_info.items():
            lines.append(f"{key}: {value}")
        lines.append("")
        
        if sanitized_config:
            lines.append("-" * 60)
            lines.append("CONFIGURATION (SANITIZED)")
            lines.append("-" * 60)
            for key, value in sanitized_config.items():
                lines.append(f"{key}: {value}")
            lines.append("")
        
        lines.append("-" * 60)
        lines.append("CAPTURED PROCESS OUTPUT")
        lines.append("-" * 60)
        if captured_output:
            for line in captured_output:
                lines.append(line)
        else:
            lines.append("(No output captured)")
        lines.append("")
        
        lines.append("-" * 60)
        lines.append("STACK TRACE")
        lines.append("-" * 60)
        lines.append(stack_trace)
        lines.append("")
        
        lines.append("=" * 60)
        lines.append("END OF DEBUG LOG")
        lines.append("=" * 60)
        
        return "\n".join(lines)
