#!/usr/bin/env python3
"""
Benchmark module for Reddit Video Maker Bot
Provides timing and performance measurement capabilities
"""

import json
import time
import os
import sys
import platform
import psutil
import datetime
from pathlib import Path
from typing import Dict, Any, Optional, Callable
from functools import wraps
from contextlib import contextmanager

# Import project modules
from utils import settings
from utils.console import print_step, print_substep


class BenchmarkTimer:
    """Context manager for timing operations"""
    
    def __init__(self, operation_name: str):
        self.operation_name = operation_name
        self.start_time = None
        self.end_time = None
        self.duration = None
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.time()
        self.duration = self.end_time - self.start_time
        return False


class BenchmarkResults:
    """Container for benchmark results"""
    
    def __init__(self):
        self.results = {
            "metadata": self._get_system_info(),
            "timing": {},
            "config": {},
            "success": True,
            "error": None
        }
    
    def add_timing(self, operation: str, duration: float):
        """Add a timing measurement"""
        self.results["timing"][operation] = {
            "duration_seconds": round(duration, 3),
            "duration_ms": round(duration * 1000, 1)
        }
    
    def set_config(self, config_data: Dict[str, Any]):
        """Set configuration data for this benchmark"""
        self.results["config"] = config_data
    
    def set_error(self, error: str):
        """Mark benchmark as failed with error"""
        self.results["success"] = False
        self.results["error"] = error
    
    def calculate_total_time(self) -> float:
        """Calculate total execution time"""
        return sum(timing["duration_seconds"] for timing in self.results["timing"].values())
    
    def _get_system_info(self) -> Dict[str, Any]:
        """Collect system information"""
        try:
            return {
                "timestamp": datetime.datetime.now().isoformat(),
                "python_version": sys.version,
                "platform": platform.platform(),
                "processor": platform.processor(),
                "architecture": platform.architecture(),
                "cpu_count": psutil.cpu_count(),
                "memory_total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
                "memory_available_gb": round(psutil.virtual_memory().available / (1024**3), 2),
            }
        except Exception as e:
            return {"error": f"Failed to get system info: {e}"}
    
    def to_dict(self) -> Dict[str, Any]:
        """Return results as dictionary"""
        return self.results.copy()
    
    def save_to_file(self, filepath: str):
        """Save results to JSON file"""
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'w') as f:
            json.dump(self.results, f, indent=2, default=str)


class BenchmarkManager:
    """Main benchmark management class"""
    
    def __init__(self, benchmark_mode: bool = False):
        self.benchmark_mode = benchmark_mode
        self.current_results = None
        self.cached_post_data = None
        
        if benchmark_mode:
            self.current_results = BenchmarkResults()
            self._load_cached_post()
    
    def _load_cached_post(self):
        """Load cached Reddit post data for benchmarking"""
        cache_file = Path(__file__).parent / "benchmarks" / "cached_post.json"
        
        if cache_file.exists():
            try:
                with open(cache_file, 'r') as f:
                    self.cached_post_data = json.load(f)
                print_step("Using cached Reddit post for benchmark")
            except Exception as e:
                print_substep(f"Failed to load cached post: {e}", style="red")
                self.cached_post_data = None
        else:
            print_substep("No cached post found - will create one on first run", style="yellow")
    
    def save_cached_post(self, reddit_obj):
        """Save Reddit post data for future benchmarks"""
        if not self.benchmark_mode:
            return
            
        cache_file = Path(__file__).parent / "benchmarks" / "cached_post.json"
        
        try:
            # Convert Reddit object to serializable format
            post_data = {
                "thread_id": getattr(reddit_obj, 'thread_id', None),
                "title": getattr(reddit_obj, 'title', ''),
                "post_url": getattr(reddit_obj, 'post_url', ''),
                "post_text": getattr(reddit_obj, 'post_text', ''),
                "comments": []
            }
            
            # Add comments if available
            if hasattr(reddit_obj, 'comments'):
                for comment in reddit_obj.comments:
                    comment_data = {
                        "comment_body": getattr(comment, 'comment_body', ''),
                        "comment_url": getattr(comment, 'comment_url', ''),
                    }
                    post_data["comments"].append(comment_data)
            
            os.makedirs(os.path.dirname(cache_file), exist_ok=True)
            with open(cache_file, 'w') as f:
                json.dump(post_data, f, indent=2)
            
            print_substep("Cached Reddit post saved for future benchmarks", style="green")
            
        except Exception as e:
            print_substep(f"Failed to cache post: {e}", style="red")
    
    def get_cached_post(self):
        """Get cached post data"""
        return self.cached_post_data
    
    @contextmanager
    def time_operation(self, operation_name: str):
        """Context manager for timing operations"""
        if not self.benchmark_mode:
            yield
            return
            
        timer = BenchmarkTimer(operation_name)
        with timer:
            yield timer
        
        if timer.duration is not None:
            self.current_results.add_timing(operation_name, timer.duration)
            print_substep(f"{operation_name}: {timer.duration:.3f}s", style="blue")
    
    def set_config(self, config_data: Dict[str, Any]):
        """Set configuration for current benchmark"""
        if self.benchmark_mode and self.current_results:
            self.current_results.set_config(config_data)
    
    def set_error(self, error: str):
        """Mark current benchmark as failed"""
        if self.benchmark_mode and self.current_results:
            self.current_results.set_error(error)
    
    def save_results(self) -> Optional[str]:
        """Save benchmark results to file"""
        if not self.benchmark_mode or not self.current_results:
            return None
            
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"benchmark_{timestamp}.json"
        filepath = Path(__file__).parent / "benchmarks" / filename
        
        try:
            self.current_results.save_to_file(str(filepath))
            
            # Print summary
            total_time = self.current_results.calculate_total_time()
            print_step(f"Benchmark completed in {total_time:.3f}s")
            print_substep(f"Results saved to: {filepath}", style="green")
            
            return str(filepath)
            
        except Exception as e:
            print_substep(f"Failed to save benchmark results: {e}", style="red")
            return None


# Global benchmark manager instance
_benchmark_manager = None


def initialize_benchmark(benchmark_mode: bool = False) -> BenchmarkManager:
    """Initialize the global benchmark manager"""
    global _benchmark_manager
    _benchmark_manager = BenchmarkManager(benchmark_mode)
    return _benchmark_manager


def get_benchmark_manager() -> Optional[BenchmarkManager]:
    """Get the current benchmark manager"""
    return _benchmark_manager


def benchmark_timing(operation_name: str):
    """Decorator for timing functions"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            manager = get_benchmark_manager()
            if not manager or not manager.benchmark_mode:
                return func(*args, **kwargs)
            
            with manager.time_operation(operation_name):
                return func(*args, **kwargs)
        
        return wrapper
    return decorator


def compare_benchmarks(benchmark_files: list) -> Dict[str, Any]:
    """Compare multiple benchmark results"""
    if not benchmark_files:
        return {"error": "No benchmark files provided"}
    
    try:
        results = []
        for file_path in benchmark_files:
            with open(file_path, 'r') as f:
                data = json.load(f)
                results.append(data)
        
        if len(results) < 2:
            return {"error": "Need at least 2 benchmark files to compare"}
        
        # Calculate comparisons
        comparison = {
            "files_compared": benchmark_files,
            "timestamps": [r["metadata"]["timestamp"] for r in results],
            "comparisons": {}
        }
        
        # Compare each operation
        operations = set()
        for result in results:
            operations.update(result.get("timing", {}).keys())
        
        for operation in operations:
            comparison["comparisons"][operation] = {
                "values": [],
                "deltas": [],
                "improvement": None
            }
            
            for result in results:
                timing = result.get("timing", {}).get(operation, {})
                duration = timing.get("duration_seconds", 0)
                comparison["comparisons"][operation]["values"].append(duration)
            
            # Calculate deltas
            values = comparison["comparisons"][operation]["values"]
            if len(values) >= 2:
                baseline = values[0]
                for i in range(1, len(values)):
                    delta = values[i] - baseline
                    percent_change = (delta / baseline) * 100 if baseline != 0 else 0
                    comparison["comparisons"][operation]["deltas"].append({
                        "vs_baseline": delta,
                        "percent_change": percent_change
                    })
                
                # Determine if overall improvement
                latest = values[-1]
                improvement = (baseline - latest) / baseline * 100 if baseline != 0 else 0
                comparison["comparisons"][operation]["improvement"] = improvement
        
        return comparison
        
    except Exception as e:
        return {"error": f"Failed to compare benchmarks: {e}"}


def list_benchmark_files() -> list:
    """List all benchmark result files"""
    benchmark_dir = Path(__file__).parent / "benchmarks"
    if not benchmark_dir.exists():
        return []
    
    files = []
    for file_path in benchmark_dir.glob("benchmark_*.json"):
        files.append(str(file_path))
    
    return sorted(files, key=os.path.getmtime, reverse=True)