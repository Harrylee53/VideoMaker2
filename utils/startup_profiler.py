"""
Startup profiler for measuring and optimizing video generation initialization time.
"""

import time
import functools
from contextlib import contextmanager
from typing import Dict, List, Tuple


class StartupProfiler:
    """Track and report startup timing metrics."""
    
    def __init__(self):
        self.timings: List[Tuple[str, float]] = []
        self.start_time = time.time()
        
    @contextmanager
    def measure(self, label: str):
        """Context manager to measure execution time of a block."""
        start = time.time()
        try:
            yield
        finally:
            elapsed = time.time() - start
            self.timings.append((label, elapsed))
            
    def report(self) -> str:
        """Generate a formatted timing report."""
        total = time.time() - self.start_time
        lines = ["=== Startup Performance Report ==="]
        lines.append(f"Total time: {total:.3f}s")
        lines.append("\nBreakdown:")
        for label, elapsed in self.timings:
            percent = (elapsed / total * 100) if total > 0 else 0
            lines.append(f"  {label:40s} {elapsed:6.3f}s ({percent:5.1f}%)")
        return "\n".join(lines)
        
    def get_total_time(self) -> float:
        """Get total elapsed time since initialization."""
        return time.time() - self.start_time


# Global profiler instance
_profiler = None


def get_profiler() -> StartupProfiler:
    """Get or create the global profiler instance."""
    global _profiler
    if _profiler is None:
        _profiler = StartupProfiler()
    return _profiler


def profile_startup(func):
    """Decorator to profile function execution time."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        profiler = get_profiler()
        with profiler.measure(func.__name__):
            return func(*args, **kwargs)
    return wrapper
