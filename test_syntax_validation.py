#!/usr/bin/env python3
"""
Syntax validation test for uploads tab redesign.
Tests that the code is syntactically correct without requiring tkinter.
"""

import ast
import sys
from pathlib import Path

def test_syntax():
    """Test that the GUI file has valid Python syntax."""
    try:
        gui_file = Path(__file__).parent / "GUInew_optimized.py"
        
        # Read and parse the file
        with open(gui_file, 'r', encoding='utf-8') as f:
            source_code = f.read()
            
        # Parse the AST
        ast.parse(source_code)
        
        print("✓ GUI file has valid Python syntax")
        return True
    except SyntaxError as e:
        print(f"✗ Syntax error in GUI file: {e}")
        print(f"  Line {e.lineno}: {e.text}")
        return False
    except Exception as e:
        print(f"✗ Failed to parse GUI file: {e}")
        return False

def test_class_definition():
    """Test that the main class is properly defined."""
    try:
        gui_file = Path(__file__).parent / "GUInew_optimized.py"
        
        with open(gui_file, 'r', encoding='utf-8') as f:
            source_code = f.read()
            
        tree = ast.parse(source_code)
        
        # Find the main class
        gui_class_found = False
        methods_found = []
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == "OptimizedRedditVideoMakerGUI":
                gui_class_found = True
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        methods_found.append(item.name)
                        
        if not gui_class_found:
            print("✗ OptimizedRedditVideoMakerGUI class not found")
            return False
            
        # Check for required methods
        required_methods = [
            '_setup_compact_platform_section',
            '_setup_available_videos_table',
            '_setup_upload_queue_section',
            '_scan_all_sources',
            '_sort_videos_column',
            '_enqueue_selected_videos',
            '_format_file_size',
            '_format_age'
        ]
        
        missing_methods = []
        for method in required_methods:
            if method not in methods_found:
                missing_methods.append(method)
                
        if missing_methods:
            print(f"✗ Missing required methods: {', '.join(missing_methods)}")
            return False
            
        print("✓ Main class and required methods found")
        return True
        
    except Exception as e:
        print(f"✗ Failed to analyze class definition: {e}")
        return False

def test_constants():
    """Test that required constants are defined."""
    try:
        gui_file = Path(__file__).parent / "GUInew_optimized.py"
        
        with open(gui_file, 'r', encoding='utf-8') as f:
            source_code = f.read()
            
        tree = ast.parse(source_code)
        
        constants_found = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        if target.id in ['UPLOAD_PLATFORM_ORDER', 'UPLOAD_PLATFORM_DISPLAY']:
                            constants_found.append(target.id)
                            
        required_constants = ['UPLOAD_PLATFORM_ORDER', 'UPLOAD_PLATFORM_DISPLAY']
        missing_constants = [c for c in required_constants if c not in constants_found]
        
        if missing_constants:
            print(f"✗ Missing constants: {', '.join(missing_constants)}")
            return False
            
        print("✓ Required constants found")
        return True
        
    except Exception as e:
        print(f"✗ Failed to check constants: {e}")
        return False

def test_window_size():
    """Test that window size is set to 1920x1080."""
    try:
        gui_file = Path(__file__).parent / "GUInew_optimized.py"
        
        with open(gui_file, 'r', encoding='utf-8') as f:
            source_code = f.read()
            
        # Check if 1920x1080 is mentioned in the geometry call
        if '1920x1080' in source_code:
            print("✓ Window size set to 1920x1080")
            return True
        else:
            print("✗ Window size not set to 1920x1080")
            return False
            
    except Exception as e:
        print(f"✗ Failed to check window size: {e}")
        return False

def test_new_layout_methods():
    """Test that the new layout methods are properly structured."""
    try:
        gui_file = Path(__file__).parent / "GUInew_optimized.py"
        
        with open(gui_file, 'r', encoding='utf-8') as f:
            source_code = f.read()
            
        tree = ast.parse(source_code)
        
        # Check that the new _setup_uploads_tab method exists and is substantial
        uploads_tab_found = False
        compact_platform_found = False
        videos_table_found = False
        
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                if node.name == "_setup_uploads_tab":
                    uploads_tab_found = True
                    # Check it has a reasonable number of lines
                    if hasattr(node, 'lineno') and hasattr(node, 'end_lineno'):
                        lines = node.end_lineno - node.lineno
                        if lines < 50:  # Should be substantial
                            print(f"✗ _setup_uploads_tab seems too short ({lines} lines)")
                            return False
                            
                elif node.name == "_setup_compact_platform_section":
                    compact_platform_found = True
                elif node.name == "_setup_available_videos_table":
                    videos_table_found = True
                    
        if not uploads_tab_found:
            print("✗ _setup_uploads_tab method not found")
            return False
            
        if not compact_platform_found:
            print("✗ _setup_compact_platform_section method not found")
            return False
            
        if not videos_table_found:
            print("✗ _setup_available_videos_table method not found")
            return False
            
        print("✓ New layout methods found and properly structured")
        return True
        
    except Exception as e:
        print(f"✗ Failed to check layout methods: {e}")
        return False

def main():
    """Run all tests."""
    print("Testing Uploads Tab Redesign Syntax...")
    print("=" * 50)
    
    tests = [
        test_syntax,
        test_window_size,
        test_class_definition,
        test_constants,
        test_new_layout_methods
    ]
    
    results = []
    for test in tests:
        results.append(test())
        print()
    
    passed = sum(results)
    total = len(results)
    
    print("=" * 50)
    print(f"Tests passed: {passed}/{total}")
    
    if passed == total:
        print("✓ All syntax tests passed! The uploads tab redesign is valid.")
        return True
    else:
        print("✗ Some tests failed. Please check the errors above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)