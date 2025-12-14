#!/usr/bin/env python3
import re

def check_wraplength_issues():
    """Check for wraplength issues in GUInew_optimized.py"""
    filename = "GUInew_optimized.py"
    
    try:
        with open(filename, 'r') as f:
            content = f.read()
        
        # Find all .grid( calls
        grid_calls = re.findall(r'\.grid\([^)]*\)', content)
        print(f"Found {len(grid_calls)} .grid() calls")
        
        # Check for any .grid() calls that contain wraplength
        problematic_calls = []
        for i, call in enumerate(grid_calls):
            if 'wraplength' in call:
                problematic_calls.append((i+1, call))
                print(f"PROBLEMATIC {i+1}: {call}")
        
        if not problematic_calls:
            print("✓ No .grid() calls contain wraplength")
        
        # Find all uses of wraplength
        wraplength_uses = re.findall(r'[^#]*wraplength[^#]*', content, re.MULTILINE)
        print(f"\nFound {len(wraplength_uses)} uses of wraplength:")
        
        for i, use in enumerate(wraplength_uses):
            # Clean up the line
            clean_use = use.strip()
            if '.grid(' in clean_use and 'wraplength' in clean_use:
                print(f"❌ PROBLEM {i+1}: {clean_use}")
            else:
                print(f"✓ OK {i+1}: {clean_use}")
        
        return len(problematic_calls) == 0
        
    except Exception as e:
        print(f"Error: {e}")
        return False

if __name__ == "__main__":
    check_wraplength_issues()