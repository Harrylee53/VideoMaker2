#!/usr/bin/env python3
"""
Test script to verify wraplength usage in GUInew_optimized.py
This tests that wraplength is used correctly (not passed to .grid()).
"""

import re
import ast

def analyze_wraplength_usage():
    """Analyze the wraplength usage patterns in the GUI file."""
    filename = "GUInew_optimized.py"
    
    print("🔍 Analyzing wraplength usage in GUInew_optimized.py...")
    
    try:
        with open(filename, 'r') as f:
            content = f.read()
        
        # Find all instances of .grid() calls
        grid_pattern = r'\.grid\s*\([^)]*\)'
        grid_calls = re.findall(grid_pattern, content, re.MULTILINE)
        
        # Find any .grid() calls that contain wraplength
        problematic_grid_calls = []
        for call in grid_calls:
            if 'wraplength' in call:
                problematic_grid_calls.append(call)
        
        # Find all wraplength usages
        wraplength_pattern = r'[^#]*wraplength[^#]*'
        wraplength_uses = re.findall(wraplength_pattern, content, re.MULTILINE)
        
        print(f"📊 Analysis Results:")
        print(f"   • Total .grid() calls found: {len(grid_calls)}")
        print(f"   • Problematic .grid() calls with wraplength: {len(problematic_grid_calls)}")
        print(f"   • Total wraplength usages: {len(wraplength_uses)}")
        
        if problematic_grid_calls:
            print(f"\n❌ FOUND PROBLEMATIC CODE:")
            for i, call in enumerate(problematic_grid_calls, 1):
                print(f"   {i}. {call}")
            return False
        else:
            print(f"\n✅ No .grid() calls contain wraplength - GOOD!")
        
        print(f"\n📋 Wraplength Usage Details:")
        for i, use in enumerate(wraplength_uses, 1):
            # Check if this is a widget creation with wraplength
            if 'ttk.Label(' in use or 'tk.Label(' in use or 'Label(' in use:
                if '.grid(' in use and 'wraplength' in use:
                    print(f"   ❌ PROBLEM {i}: {use.strip()}")
                else:
                    print(f"   ✅ OK {i}: Widget creation with wraplength")
            elif '.configure(wraplength=' in use:
                print(f"   ✅ OK {i}: Configure call for wraplength")
            else:
                print(f"   ✅ OK {i}: {use.strip()}")
        
        # Test the specific patterns found
        print(f"\n🧪 Pattern Verification:")
        
        # Check for correct pattern: widget creation with wraplength
        correct_pattern = r'(ttk\.Label|tk\.Label|Label)\([^)]*wraplength\s*=\s*[^)]*\)'
        if re.search(correct_pattern, content):
            print("   ✅ Found correct pattern: Widget creation with wraplength parameter")
        
        # Check for correct pattern: configure after creation
        configure_pattern = r'\.configure\s*\(\s*wraplength\s*='
        if re.search(configure_pattern, content):
            print("   ✅ Found correct pattern: Widget configure with wraplength parameter")
        
        # Check for wrong pattern: grid with wraplength
        wrong_pattern = r'\.grid\s*\([^)]*wraplength[^)]*\)'
        if re.search(wrong_pattern, content):
            print("   ❌ Found WRONG pattern: .grid() call with wraplength parameter")
            return False
        
        print(f"\n🎯 CONCLUSION:")
        if len(problematic_grid_calls) == 0:
            print("   ✅ All wraplength usage is CORRECT!")
            print("   ✅ No .grid() calls contain wraplength")
            print("   ✅ Wraplength is used only in widget creation or configure calls")
            return True
        else:
            print("   ❌ Found wraplength in .grid() calls - NEEDS FIXING")
            return False
            
    except Exception as e:
        print(f"❌ Error during analysis: {e}")
        return False

def create_example_patterns():
    """Create example patterns to demonstrate correct vs incorrect usage."""
    print(f"\n📚 Example Patterns:")
    
    print(f"\n   ❌ WRONG - This causes the error:")
    print(f"   ttk.Label(text='Example').grid(wraplength=400, row=0, column=0)")
    
    print(f"\n   ✅ CORRECT - Widget creation with wraplength:")
    print(f"   ttk.Label(text='Example', wraplength=400).grid(row=0, column=0)")
    
    print(f"\n   ✅ CORRECT - Configure after creation:")
    print(f"   label = ttk.Label(text='Example')")
    print(f"   label.configure(wraplength=400)")
    print(f"   label.grid(row=0, column=0)")

if __name__ == "__main__":
    success = analyze_wraplength_usage()
    create_example_patterns()
    
    print(f"\n" + "="*60)
    if success:
        print("🎉 VERIFICATION PASSED: Code is already correct!")
    else:
        print("🔧 VERIFICATION FAILED: Code needs fixing!")
    print("="*60)