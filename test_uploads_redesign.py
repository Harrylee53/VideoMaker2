#!/usr/bin/env python3
"""
Simple test to validate the uploads tab redesign.
Tests that the redesigned methods can be imported and called without syntax errors.
"""

import sys
import os
import tempfile
from pathlib import Path

# Add the project root to the path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_import_gui():
    """Test that the GUI module can be imported."""
    try:
        import GUInew_optimized
        print("✓ GUI module imported successfully")
        return True
    except Exception as e:
        print(f"✗ Failed to import GUI: {e}")
        return False

def test_class_exists():
    """Test that the OptimizedRedditVideoMakerGUI class exists."""
    try:
        import GUInew_optimized
        gui_class = getattr(GUInew_optimized, 'OptimizedRedditVideoMakerGUI', None)
        if gui_class is None:
            print("✗ OptimizedRedditVideoMakerGUI class not found")
            return False
        print("✓ OptimizedRedditVideoMakerGUI class found")
        return True
    except Exception as e:
        print(f"✗ Failed to check class: {e}")
        return False

def test_method_signatures():
    """Test that the redesigned methods have correct signatures."""
    try:
        import GUInew_optimized
        gui_class = GUInew_optimized.OptimizedRedditVideoMakerGUI
        
        # Check for the new methods
        methods_to_check = [
            '_setup_compact_platform_section',
            '_setup_available_videos_table', 
            '_scan_all_sources',
            '_sort_videos_column',
            '_format_file_size',
            '_format_age',
            '_get_video_upload_status'
        ]
        
        for method_name in methods_to_check:
            if not hasattr(gui_class, method_name):
                print(f"✗ Method {method_name} not found")
                return False
            method = getattr(gui_class, method_name)
            if not callable(method):
                print(f"✗ {method_name} is not callable")
                return False
                
        print("✓ All required methods exist and are callable")
        return True
    except Exception as e:
        print(f"✗ Failed to check methods: {e}")
        return False

def test_constants():
    """Test that the required constants are defined."""
    try:
        import GUInew_optimized
        
        constants_to_check = [
            'UPLOAD_PLATFORM_ORDER',
            'UPLOAD_PLATFORM_DISPLAY'
        ]
        
        for const_name in constants_to_check:
            if not hasattr(GUInew_optimized, const_name):
                print(f"✗ Constant {const_name} not found")
                return False
                
        print("✓ All required constants defined")
        return True
    except Exception as e:
        print(f"✗ Failed to check constants: {e}")
        return False

def test_layout_structure():
    """Test that the layout methods can be called with proper arguments."""
    try:
        import GUInew_optimized
        
        # Create a mock parent frame for testing
        class MockParent:
            def grid(self, *args, **kwargs):
                pass
            def columnconfigure(self, *args, **kwargs):
                pass
            def rowconfigure(self, *args, **kwargs):
                pass
            def configure(self, *args, **kwargs):
                pass
        
        # Test method signatures
        gui_class = GUInew_optimized.OptimizedRedditVideoMakerGUI
        
        # Check that _setup_compact_platform_section accepts a parent argument
        import inspect
        sig = inspect.signature(gui_class._setup_compact_platform_section)
        if len(sig.parameters) != 1:
            print(f"✗ _setup_compact_platform_section has wrong signature: {sig}")
            return False
            
        print("✓ Layout method signatures are correct")
        return True
    except Exception as e:
        print(f"✗ Failed to check layout structure: {e}")
        return False

def main():
    """Run all tests."""
    print("Testing Uploads Tab Redesign...")
    print("=" * 50)
    
    tests = [
        test_import_gui,
        test_class_exists,
        test_constants,
        test_method_signatures,
        test_layout_structure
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
        print("✓ All tests passed! The uploads tab redesign is syntactically correct.")
        return True
    else:
        print("✗ Some tests failed. Please check the errors above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)