#!/usr/bin/env python3
"""
Backend Build Script Wrapper
=============================
This script redirects to the main build.py in the project root.

The main build.py script should be run from the project root directory:
    python build.py [options]

Run 'python build.py --help' from the project root for available options.
"""
import sys
import os
import subprocess
from pathlib import Path

# Get the project root (parent of backend directory)
PROJECT_ROOT = Path(__file__).parent.parent.resolve()

def main():
    """Run the main build.py script from project root."""
    build_script = PROJECT_ROOT / "build.py"
    
    if not build_script.exists():
        print(f"Error: Could not find build.py at {build_script}")
        return 1
    
    # Run the main build.py with any arguments passed to this script
    result = subprocess.run(
        [sys.executable, str(build_script)] + sys.argv[1:],
        cwd=str(PROJECT_ROOT)
    )
    return result.returncode

if __name__ == "__main__":
    raise SystemExit(main())
