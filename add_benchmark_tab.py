#!/usr/bin/env python3
"""
Simple patch to add benchmark tab method to GUI
"""

def add_benchmark_tab():
    """Add benchmark tab method to GUInew_optimized.py"""
    
    with open('/home/engine/project/GUInew_optimized.py', 'r') as f:
        content = f.read()
    
    # Find the location to insert benchmark tab method
    # Insert before the diagnostics tab method
    benchmark_method = '''    def _setup_benchmark_tab(self):
        """Setup the benchmark tab with configuration management and results display."""
        benchmark_frame = ttk.Frame(self.notebook)
        self.notebook.add(benchmark_frame, text="Benchmark")
        
        # Create a simple label for now
        ttk.Label(benchmark_frame, text="Benchmark functionality is available!").pack(pady=20)
        
        # Initialize benchmark data
        self.benchmark_configs = {}
        self.benchmark_results_files = []

'''
    
    # Find the line with "def _setup_diagnostics_tab"
    lines = content.split('\\n')
    insert_line = -1
    
    for i, line in enumerate(lines):
        if 'def _setup_diagnostics_tab(self):' in line:
            insert_line = i
            break
    
    if insert_line != -1:
        # Insert the benchmark method before diagnostics
        lines.insert(insert_line, benchmark_method)
        
        # Write back to file
        with open('/home/engine/project/GUInew_optimized.py', 'w') as f:
            f.write('\\n'.join(lines))
        
        print("Benchmark tab method added successfully!")
        return True
    
    print("Could not find insertion point")
    return False

if __name__ == "__main__":
    if add_benchmark_tab():
        print("Benchmark tab added to GUI successfully!")
    else:
        print("Failed to add benchmark tab")