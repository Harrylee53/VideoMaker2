#!/usr/bin/env python3
"""
Test script to simulate the exact issue described in the ticket.
User selects piper.exe from correct path: C:/Users/harry/AppData/Local/Packages/...
"""

import logging
import sys
import os
from pathlib import Path

# Add current directory to path so we can import modules
sys.path.insert(0, str(Path(__file__).parent))

from piper_voice_manager import PiperVoiceManager

def test_piper_windows_path():
    """Test Piper executable validation with a Windows-style path."""
    
    # Set up logging to show all levels
    logging.basicConfig(
        level=logging.INFO,
        format='%(levelname)s:%(name)s:%(message)s',
        stream=sys.stdout
    )
    
    print("=" * 80)
    print("PIPER WINDOWS PATH VALIDATION TEST")
    print("=" * 80)
    
    # Create voice manager
    print("\n1. Creating Piper Voice Manager...")
    vm = PiperVoiceManager()
    
    # Simulate the exact path mentioned in the ticket
    test_paths = [
        # Simulate a Windows path (won't exist on this Linux system but will show the logic)
        "C:/Users/harry/AppData/Local/Packages/PythonSoftwareFoundation.Python.3.10_qbz5n2kfra8p0/LocalCache/local-packages/Python310/Scripts/piper.exe",
        
        # Test with an actual valid executable path
        "/usr/bin/echo",
        
        # Test with 'piper' (should show the PATH resolution logic)
        "piper"
    ]
    
    for i, test_path in enumerate(test_paths, 2):
        print(f"\n{i}. Testing executable path: '{test_path}'")
        print("-" * 40)
        
        try:
            result = vm.check_piper_executable(test_path)
            print(f"FINAL RESULT: {result}")
        except Exception as e:
            print(f"EXCEPTION: {e}")
    
    print("\n" + "=" * 80)
    print("TEST COMPLETE - Check logs above for detailed validation steps")
    print("=" * 80)

if __name__ == "__main__":
    test_piper_windows_path()