#!/usr/bin/env python
"""VideoMaker2 Build Tool.

This script builds both the backend and frontend, making the application
ready to launch. It handles:
- Installing backend Python dependencies
- Installing frontend npm dependencies
- Building the React frontend
- Optionally creating a standalone executable with PyInstaller

Usage:
    python build.py              # Build frontend and prepare for launch
    python build.py --exe        # Also create standalone executable
    python build.py --backend    # Only build backend
    python build.py --frontend   # Only build frontend
    python build.py --clean      # Clean build artifacts first
"""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import List, Optional


# ANSI color codes for pretty output
# Using ASCII-safe symbols for Windows compatibility
class Colors:
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BLUE = "\033[94m"
    RESET = "\033[0m"
    BOLD = "\033[1m"

# ASCII-safe symbols for cross-platform compatibility
CHECK_MARK = "[OK]"
WARNING_MARK = "[!]"
ERROR_MARK = "[X]"
INFO_MARK = "[-]"


def print_step(message: str) -> None:
    print(f"\n{Colors.BLUE}{Colors.BOLD}=== {message} ==={Colors.RESET}\n")


def print_success(message: str) -> None:
    print(f"{Colors.GREEN}{CHECK_MARK} {message}{Colors.RESET}")


def print_warning(message: str) -> None:
    print(f"{Colors.YELLOW}{WARNING_MARK} {message}{Colors.RESET}")


def print_error(message: str) -> None:
    print(f"{Colors.RED}{ERROR_MARK} {message}{Colors.RESET}")


def _run_command(
    cmd: List[str],
    cwd: Optional[Path] = None,
    env: Optional[dict] = None,
    check: bool = True,
    shell: bool = False,
) -> subprocess.CompletedProcess:
    """Run a command and return the result."""
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    
    # On Windows, use shell=True for npm commands if not already using shell
    if sys.platform == "win32" and not shell and cmd and cmd[0] in ("npm", "npx"):
        shell = True
        # Convert list to string when shell is True to avoid incorrect argument handling
        cmd = ' '.join(cmd) if isinstance(cmd, list) else cmd
    
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=merged_env,
        check=check,
        capture_output=True,
        text=True,
        shell=shell,
    )


def check_command_exists(command: str) -> bool:
    """Check if a command exists in the system."""
    return shutil.which(command) is not None


def build_backend(
    root: Path,
    *,
    verbose: bool = False,
) -> bool:
    """Install and verify backend Python dependencies."""
    print_step("Building Backend")
    
    # Check Python version
    python_version = sys.version_info
    if python_version.major < 3 or (python_version.major == 3 and python_version.minor < 8):
        print_error(f"Python 3.8+ required, but found {python_version.major}.{python_version.minor}")
        return False
    
    print_success(f"Python version: {python_version.major}.{python_version.minor}.{python_version.micro}")
    
    # Install backend requirements
    requirements_file = root / "requirements.txt"
    if not requirements_file.exists():
        print_error(f"Requirements file not found: {requirements_file}")
        return False
    
    print_step("Installing Backend Dependencies")
    print("This may take a few minutes...")
    
    try:
        # Upgrade pip first
        result = _run_command(
            [sys.executable, "-m", "pip", "install", "--upgrade", "pip"],
            cwd=root,
            check=False,
        )
        if verbose and result.stdout:
            print(result.stdout)
        
        # Install requirements
        result = _run_command(
            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
            cwd=root,
            check=False,
        )
        if result.returncode != 0:
            print_error("Failed to install backend dependencies")
            if result.stderr:
                print_error(result.stderr)
            return False
        
        print_success("Backend dependencies installed successfully")
        
    except Exception as e:
        print_error(f"Error installing backend dependencies: {e}")
        return False
    
    # Verify FastAPI can be imported using subprocess
    try:
        result = subprocess.run(
            [sys.executable, "-c", "import fastapi; print(fastapi.__version__)"],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode != 0:
            print_error(f"FastAPI installation failed: {result.stderr}")
            return False
        version = result.stdout.strip()
        print_success(f"FastAPI {version} installed")
    except subprocess.TimeoutExpired:
        print_error("FastAPI verification timed out")
        return False
    except Exception as e:
        print_error(f"Error verifying FastAPI: {e}")
        return False
    
    return True


def build_frontend(
    root: Path,
    *,
    verbose: bool = False,
) -> bool:
    """Build the React frontend."""
    print_step("Building Frontend")
    
    frontend_dir = root / "frontend"
    
    # Check if npm is available
    if not check_command_exists("npm"):
        print_error("npm not found. Install Node.js (includes npm) to build the frontend.")
        return False
    
    # Check if package.json exists
    package_json = frontend_dir / "package.json"
    if not package_json.exists():
        print_error(f"Frontend package.json not found: {package_json}")
        return False
    
    print_success("Node.js and npm found")
    
    # Install npm dependencies
    print_step("Installing Frontend Dependencies")
    print("This may take a few minutes...")
    
    # Check for package-lock.json to use npm ci (faster, deterministic)
    lockfile = frontend_dir / "package-lock.json"
    npm_cmd = ["npm", "ci"] if lockfile.exists() else ["npm", "install"]
    
    try:
        result = _run_command(npm_cmd, cwd=frontend_dir, check=False)
        if result.returncode != 0:
            print_error("Failed to install frontend dependencies")
            if result.stderr:
                print_error(result.stderr)
            return False
        
        print_success("Frontend dependencies installed")
        
    except Exception as e:
        print_error(f"Error installing frontend dependencies: {e}")
        return False
    
    # Build the frontend
    print_step("Building React Application")
    
    try:
        result = _run_command(
            ["npm", "run", "build"],
            cwd=frontend_dir,
            check=False,
        )
        if result.returncode != 0:
            print_error("Failed to build frontend")
            if result.stderr:
                print_error(result.stderr)
            if result.stdout:
                print(result.stdout)
            return False
        
        # Check if build output exists
        build_dir = frontend_dir / "build"
        if not build_dir.exists():
            print_error(f"Build output directory not found: {build_dir}")
            return False
        
        index_html = build_dir / "index.html"
        if not index_html.exists():
            print_error(f"index.html not found in build output: {index_html}")
            return False
        
        print_success(f"Frontend built successfully at: {build_dir}")
        
        # List key output files
        static_dir = build_dir / "static"
        if static_dir.exists():
            js_files = list(static_dir.glob("**/*.js"))
            css_files = list(static_dir.glob("**/*.css"))
            print_success(f"Output: {len(js_files)} JS files, {len(css_files)} CSS files")
        
    except Exception as e:
        print_error(f"Error building frontend: {e}")
        return False
    
    return True


def build_executable(
    root: Path,
    *,
    clean: bool = False,
    verbose: bool = False,
) -> bool:
    """Create a standalone executable with PyInstaller."""
    print_step("Building Standalone Executable")
    
    # Check if PyInstaller is available
    try:
        import PyInstaller
        print_success(f"PyInstaller {PyInstaller.__version__} found")
    except ImportError:
        print_warning("PyInstaller not installed. Installing...")
        try:
            result = _run_command(
                [sys.executable, "-m", "pip", "install", "pyinstaller"],
                cwd=root,
                check=False,
            )
            if result.returncode != 0:
                print_error("Failed to install PyInstaller")
                return False
            print_success("PyInstaller installed")
        except Exception as e:
            print_error(f"Error installing PyInstaller: {e}")
            return False
    
    # Check if spec file exists
    spec_file = root / "pyinstaller_config.spec"
    if not spec_file.exists():
        print_error(f"PyInstaller spec file not found: {spec_file}")
        return False
    
    # Build command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        str(spec_file),
        "--noconfirm",
    ]
    
    if clean:
        cmd.append("--clean")
    
    print("Building executable (this may take 10-15 minutes)...")
    
    try:
        result = _run_command(cmd, cwd=root, check=False)
        if result.returncode != 0:
            print_error("Failed to build executable")
            if result.stderr:
                print_error(result.stderr)
            return False
        
        # Find the built executable
        dist_dir = root / "dist"
        if not dist_dir.exists():
            print_error("dist directory not found after build")
            return False
        
        # Check for .exe files
        exe_files = list(dist_dir.glob("**/*.exe"))
        if exe_files:
            print_success(f"Executable created: {exe_files[0]}")
        else:
            # Check for extensionless executables (Unix-style)
            for path in dist_dir.rglob("*"):
                if path.is_file():
                    # Use os.access for cross-platform executable detection
                    if os.access(str(path), os.X_OK) and not path.suffix:
                        print_success(f"Executable created: {path}")
                        break
            else:
                print_warning("No executable files found in dist directory")
        
    except Exception as e:
        print_error(f"Error building executable: {e}")
        return False
    
    return True


def verify_build(root: Path) -> bool:
    """Verify that the build is complete and ready to launch."""
    print_step("Verifying Build")
    
    all_good = True
    
    # Check frontend build
    frontend_build = root / "frontend" / "build" / "index.html"
    if frontend_build.exists():
        print_success(f"Frontend build found: {frontend_build}")
    else:
        print_error(f"Frontend build NOT found: {frontend_build}")
        all_good = False
    
    # Check backend can be imported
    try:
        # Use subprocess to avoid triggering top-level side effects from direct import
        result = subprocess.run(
            [sys.executable, "-c", "import backend.main"],
            cwd=str(root / "backend") if (root / "backend").exists() else str(root),
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0:
            print_success("Backend module can be imported")
        else:
            print_error(f"Backend module import failed: {result.stderr}")
            all_good = False
    except subprocess.TimeoutExpired:
        print_error("Backend module import timed out")
        all_good = False
    except Exception as e:
        print_error(f"Backend module import failed: {e}")
        all_good = False
    
    return all_good


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="VideoMaker2 Build Tool - Build backend and frontend for launch",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python build.py                  Build frontend and prepare for launch
  python build.py --exe           Also create standalone executable
  python build.py --backend       Only build backend
  python build.py --frontend       Only build frontend
  python build.py --all --exe     Build everything including executable
  python build.py --clean         Clean build artifacts first
  python build.py --verbose       Show detailed output
        """
    )
    
    parser.add_argument(
        "--backend",
        action="store_true",
        help="Only build the backend (install Python dependencies)",
    )
    
    parser.add_argument(
        "--frontend",
        action="store_true",
        help="Only build the frontend (React application)",
    )
    
    parser.add_argument(
        "--exe",
        action="store_true",
        help="Create a standalone executable with PyInstaller (implies --all)",
    )
    
    parser.add_argument(
        "--all",
        action="store_true",
        help="Build both backend and frontend (default if no other options)",
    )
    
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Clean build artifacts before building",
    )
    
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show detailed output",
    )
    
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify the build after completion",
    )
    
    args = parser.parse_args(argv)
    
    # Determine what to build
    build_backend_only = args.backend and not args.frontend
    build_frontend_only = args.frontend and not args.backend
    build_both = not args.backend and not args.frontend
    
    root = Path(__file__).resolve().parent
    
    print(f"{Colors.BOLD}{Colors.BLUE}")
    print("=" * 60)
    print("  VideoMaker2 Build Tool")
    print("=" * 60)
    print(f"{Colors.RESET}")
    
    # Clean if requested
    if args.clean:
        print_step("Cleaning Build Artifacts")
        
        # Clean frontend build
        frontend_build = root / "frontend" / "build"
        if frontend_build.exists():
            try:
                shutil.rmtree(frontend_build)
                print_success("Removed frontend/build directory")
            except (PermissionError, OSError) as e:
                print_error(f"Failed to remove frontend/build directory: {e}")
                print("Tip: On Windows, close any programs that may have files open in this directory.")
        
        # Clean PyInstaller output
        dist_dir = root / "dist"
        build_dir = root / "build"
        
        if dist_dir.exists():
            try:
                shutil.rmtree(dist_dir)
                print_success("Removed dist directory")
            except (PermissionError, OSError) as e:
                print_error(f"Failed to remove dist directory: {e}")
                print("Tip: On Windows, close any programs that may have files open in this directory.")
        
        if build_dir.exists():
            try:
                shutil.rmtree(build_dir)
                print_success("Removed build directory")
            except (PermissionError, OSError) as e:
                print_error(f"Failed to remove build directory: {e}")
                print("Tip: On Windows, close any programs that may have files open in this directory.")
    
    # Build backend
    if build_backend_only or build_both:
        if not build_backend(root, verbose=args.verbose):
            print_error("Backend build failed")
            return 1
    
    # Build frontend
    if build_frontend_only or build_both:
        if not build_frontend(root, verbose=args.verbose):
            print_error("Frontend build failed")
            return 1
    
    # Build executable
    if args.exe:
        if not build_executable(root, clean=args.clean, verbose=args.verbose):
            print_error("Executable build failed")
            return 1
    
    # Verify build
    if args.verify or (build_both and not args.exe):
        if verify_build(root):
            print_success("Build verification passed!")
        else:
            print_warning("Build verification found issues")
    
    # Summary
    print(f"\n{Colors.BOLD}{Colors.GREEN}")
    print("=" * 60)
    print("  Build Complete!")
    print("=" * 60)
    print(f"{Colors.RESET}")
    
    # Initialize exe_name with a default value
    exe_name = None
    
    if build_backend_only or build_both:
        # Determine executable name based on platform
        if sys.platform == "win32":
            exe_name = "VideoMaker2.exe"
        elif sys.platform == "darwin":
            exe_name = "VideoMaker2"
        else:
            exe_name = "VideoMaker2"
        print_success(f"Backend is ready - run: python launcher.py --mode web")
    
    if build_frontend_only or build_both:
        print_success("Frontend is built in: frontend/build/")
    
    if args.exe:
        # Determine exe_name if not already set (when building exe without backend)
        if exe_name is None:
            if sys.platform == "win32":
                exe_name = "VideoMaker2.exe"
            elif sys.platform == "darwin":
                exe_name = "VideoMaker2"
            else:
                exe_name = "VideoMaker2"
        print_success(f"Executable is in: dist/{exe_name}")
    
    print(f"\n{Colors.BLUE}To launch the web interface:{Colors.RESET}")
    print(f"  {Colors.BOLD}python launcher.py --mode web{Colors.RESET}")
    
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
