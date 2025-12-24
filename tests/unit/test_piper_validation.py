#!/usr/bin/env python3
"""
Test script to verify Piper executable validation logging.
This script will help debug the validation issue with detailed logging.
"""

import logging
import sys
import os
from pathlib import Path

# Add current directory to path so we can import modules
sys.path.insert(0, str(Path(__file__).parent))

from piper_voice_manager import PiperVoiceManager

def test_piper_validation():
    """Test Piper executable validation with comprehensive logging."""
    
    # Set up logging to show all levels
    logging.basicConfig(
        level=logging.INFO,
        format='%(levelname)s:%(name)s:%(message)s',
        stream=sys.stdout
    )
    
    print("=" * 80)
    print("PIPER EXECUTABLE VALIDATION TEST")
    print("=" * 80)
    
    # Create voice manager
    print("\n1. Creating Piper Voice Manager...")
    vm = PiperVoiceManager()
    
    # Test different executable paths
    test_paths = [
        "/usr/bin/echo",        # Should pass (valid executable)
        "nonexistent_exe",      # Should fail (doesn't exist)
        "echo --help",         # Should fail (has args)
        "",                    # Should fail (empty)
    ]
    
    for i, test_path in enumerate(test_paths, 2):
        print(f"\n{i}. Testing executable path: '{test_path}'")
        print("-" * 40)
        
        try:
            result = vm.check_piper_executable(test_path)
            print(f"FINAL RESULT: {result}")
        except Exception as e:
            print(f"EXCEPTION: {e}")
    
    # Test with None (should use config or default)
    print(f"\n{len(test_paths) + 2}. Testing with None (auto-detect from config)...")
    print("-" * 40)
    
    try:
        result = vm.check_piper_executable(None)
        print(f"FINAL RESULT: {result}")
    except Exception as e:
        print(f"EXCEPTION: {e}")
    
    print("\n" + "=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    test_piper_validation()