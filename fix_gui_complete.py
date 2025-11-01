#!/usr/bin/env python3
"""
Complete fix for GUInew_optimized.py - properly closes BenchmarkConfigDialog class
"""

def fix_gui_structure():
    """Fix the GUI file structure by properly organizing the classes."""
    
    with open('/home/engine/project/GUInew_optimized.py', 'r') as f:
        lines = f.readlines()
    
    # Find where BenchmarkConfigDialog starts and ends
    benchmark_start = -1
    for i, line in enumerate(lines):
        if line.strip() == 'class BenchmarkConfigDialog:':
            benchmark_start = i
            break
    
    if benchmark_start == -1:
        print("Could not find BenchmarkConfigDialog class")
        return
    
    # Find the end of BenchmarkConfigDialog (before the main methods)
    benchmark_end = -1
    for i in range(benchmark_start + 1, len(lines)):
        if lines[i].strip() == '# ==================== MAIN APPLICATION METHODS ====================':
            benchmark_end = i
            break
    
    if benchmark_end == -1:
        print("Could not find end of BenchmarkConfigDialog")
        return
    
    # Create the corrected content
    new_lines = []
    
    # Copy everything up to BenchmarkConfigDialog
    new_lines.extend(lines[:benchmark_start])
    
    # Add BenchmarkConfigDialog class properly
    new_lines.append('class BenchmarkConfigDialog:\n')
    # Copy BenchmarkConfigDialog methods with proper indentation
    for i in range(benchmark_start + 1, benchmark_end):
        line = lines[i]
        if line.startswith('    '):  # Already indented
            new_lines.append(line)
        else:
            new_lines.append('    ' + line)  # Add indentation
    
    # Close BenchmarkConfigDialog class
    new_lines.append('\n\n')
    
    # Add the main class methods (unindent them by 4 spaces)
    new_lines.append('    # ==================== MAIN APPLICATION METHODS ====================\n\n')
    
    for i in range(benchmark_end + 1, len(lines)):
        line = lines[i]
        if line.startswith('    def ') or line.startswith('        ') or line.startswith('    #'):
            # These are the main class methods, keep them as is
            new_lines.append(line)
        elif line.strip().startswith('if __name__'):
            # End of class
            new_lines.append('\n\n')
            new_lines.append(line)
        else:
            new_lines.append(line)
    
    # Write the corrected file
    with open('/home/engine/project/GUInew_optimized.py', 'w') as f:
        f.writelines(new_lines)
    
    print("GUI structure fixed successfully!")

if __name__ == "__main__":
    fix_gui_structure()