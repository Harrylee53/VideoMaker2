#!/usr/bin/env python3
"""
Benchmark comparison script for Reddit Video Maker Bot
Compare multiple benchmark runs and show performance deltas
"""

import json
import argparse
import sys
from pathlib import Path
from typing import Dict, Any, List

# Import benchmark functions
try:
    from benchmark import compare_benchmarks, list_benchmark_files
except ImportError:
    print("Error: benchmark module not found. Please ensure benchmark.py is in the project directory.")
    sys.exit(1)


def print_benchmark_summary(benchmark_data: Dict[str, Any]):
    """Print a summary of a single benchmark"""
    print(f"\n{'='*60}")
    print(f"Benchmark: {benchmark_data.get('metadata', {}).get('timestamp', 'Unknown')}")
    print(f"Platform: {benchmark_data.get('metadata', {}).get('platform', 'Unknown')}")
    print(f"Python: {benchmark_data.get('metadata', {}).get('python_version', 'Unknown')}")
    print(f"CPU Cores: {benchmark_data.get('metadata', {}).get('cpu_count', 'Unknown')}")
    print(f"Memory: {benchmark_data.get('metadata', {}).get('memory_total_gb', 'Unknown')} GB")
    
    print(f"\nTiming Results:")
    timing = benchmark_data.get('timing', {})
    total_time = 0
    for operation, data in timing.items():
        duration = data.get('duration_seconds', 0)
        total_time += duration
        print(f"  {operation:20s}: {duration:8.3f}s ({data.get('duration_ms', 0):8.1f}ms)")
    
    print(f"  {'Total':20s}: {total_time:8.3f}s")
    
    # Show config summary
    config = benchmark_data.get('config', {})
    tts_voice = config.get('tts', {}).get('voice_choice', 'Unknown')
    print(f"\nConfiguration:")
    print(f"  TTS Voice: {tts_voice}")
    print(f"  Success: {'Yes' if benchmark_data.get('success', True) else 'No'}")
    if not benchmark_data.get('success', True):
        print(f"  Error: {benchmark_data.get('error', 'Unknown')}")


def print_comparison_results(comparison: Dict[str, Any]):
    """Print comparison results in a readable format"""
    print(f"\n{'='*60}")
    print("BENCHMARK COMPARISON RESULTS")
    print(f"{'='*60}")
    
    if 'error' in comparison:
        print(f"Error: {comparison['error']}")
        return
    
    print(f"Comparing {len(comparison['files_compared'])} files:")
    for i, (file_path, timestamp) in enumerate(zip(comparison['files_compared'], comparison['timestamps'])):
        print(f"  {i+1}. {Path(file_path).name} ({timestamp})")
    
    print(f"\nOperation Comparisons:")
    comparisons = comparison.get('comparisons', {})
    
    for operation, data in comparisons.items():
        print(f"\n{operation}:")
        values = data.get('values', [])
        
        for i, value in enumerate(values):
            print(f"  Run {i+1}: {value:.3f}s")
        
        deltas = data.get('deltas', [])
        if deltas:
            print(f"  Deltas vs baseline:")
            for i, delta in enumerate(deltas):
                vs_baseline = delta.get('vs_baseline', 0)
                percent_change = delta.get('percent_change', 0)
                arrow = "↑" if percent_change > 0 else "↓" if percent_change < 0 else "→"
                print(f"    Run {i+2}: {vs_baseline:+.3f}s ({percent_change:+.1f}% {arrow})")
        
        improvement = data.get('improvement')
        if improvement is not None:
            if improvement > 0:
                print(f"  Overall Improvement: {improvement:.1f}% faster ⚡")
            elif improvement < 0:
                print(f"  Overall Change: {abs(improvement):.1f}% slower 🐌")
            else:
                print(f"  Overall Change: No change")


def export_comparison_to_csv(comparison: Dict[str, Any], output_file: str):
    """Export comparison results to CSV"""
    try:
        import csv
        
        with open(output_file, 'w', newline='') as csvfile:
            writer = csv.writer(csvfile)
            
            # Write header
            writer.writerow(['Operation', 'Run 1 (s)', 'Run 2 (s)', 'Delta (s)', 'Percent Change (%)', 'Improvement (%)'])
            
            # Write data
            comparisons = comparison.get('comparisons', {})
            for operation, data in comparisons.items():
                values = data.get('values', [])
                deltas = data.get('deltas', [])
                improvement = data.get('improvement', 0)
                
                if len(values) >= 2:
                    delta = deltas[0].get('vs_baseline', 0) if deltas else 0
                    percent_change = deltas[0].get('percent_change', 0) if deltas else 0
                    
                    writer.writerow([
                        operation,
                        f"{values[0]:.3f}",
                        f"{values[1]:.3f}",
                        f"{delta:+.3f}",
                        f"{percent_change:+.1f}",
                        f"{improvement:+.1f}"
                    ])
        
        print(f"Comparison exported to: {output_file}")
        
    except ImportError:
        print("Error: csv module not available")
    except Exception as e:
        print(f"Error exporting CSV: {e}")


def main():
    parser = argparse.ArgumentParser(description="Compare Reddit Video Maker Bot benchmarks")
    parser.add_argument("files", nargs="*", help="Benchmark files to compare")
    parser.add_argument("--list", action="store_true", help="List all available benchmark files")
    parser.add_argument("--latest", type=int, default=2, help="Compare latest N benchmarks (default: 2)")
    parser.add_argument("--summary", action="store_true", help="Show detailed summary for each benchmark")
    parser.add_argument("--export-csv", help="Export comparison results to CSV file")
    
    args = parser.parse_args()
    
    if args.list:
        files = list_benchmark_files()
        if not files:
            print("No benchmark files found.")
            return
        
        print(f"Found {len(files)} benchmark files:")
        for i, file_path in enumerate(files):
            print(f"  {i+1:2d}. {Path(file_path).name}")
        return
    
    # Determine which files to compare
    if args.files:
        benchmark_files = args.files
    else:
        # Use latest N files
        all_files = list_benchmark_files()
        if len(all_files) < args.latest:
            print(f"Error: Only {len(all_files)} benchmark files found, but {args.latest} requested.")
            return
        
        benchmark_files = all_files[:args.latest]
        print(f"Comparing latest {args.latest} benchmarks...")
    
    # Validate files exist
    for file_path in benchmark_files:
        if not Path(file_path).exists():
            print(f"Error: File not found: {file_path}")
            return
    
    # Load and optionally show summaries
    if args.summary:
        for file_path in benchmark_files:
            try:
                with open(file_path, 'r') as f:
                    data = json.load(f)
                print_benchmark_summary(data)
            except Exception as e:
                print(f"Error loading {file_path}: {e}")
    
    # Perform comparison
    comparison = compare_benchmarks(benchmark_files)
    print_comparison_results(comparison)
    
    # Export to CSV if requested
    if args.export_csv:
        export_comparison_to_csv(comparison, args.export_csv)


if __name__ == "__main__":
    main()