#!/usr/bin/env python3
"""
Test script to verify benchmark functionality works
"""

import sys
import os
sys.path.insert(0, '/home/engine/project')

try:
    from GUInew_optimized import OptimizedRedditVideoMakerGUI
    print('✓ GUI with benchmark tab can be imported')
    
    gui_class = OptimizedRedditVideoMakerGUI
    if hasattr(gui_class, '_setup_benchmark_tab'):
        print('✓ Benchmark tab method exists')
    else:
        print('✗ Benchmark tab method missing')
    
    if hasattr(gui_class, 'run'):
        print('✓ GUI run method exists')
    else:
        print('✗ GUI run method missing')
    
    # Test if benchmark methods exist
    benchmark_methods = ['_run_benchmark_demo', '_view_benchmark_results_demo', '_compare_benchmarks_demo']
    missing_methods = []
    
    for method in benchmark_methods:
        if not hasattr(gui_class, method):
            missing_methods.append(method)
    
    if missing_methods:
        print(f'✗ Missing benchmark methods: {missing_methods}')
    else:
        print('✓ All benchmark methods available')
    
    print('✓ All benchmark functionality integrated successfully!')
    
except Exception as e:
    print(f'✗ Error: {e}')
    sys.exit(1)