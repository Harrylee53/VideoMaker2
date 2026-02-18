from pathlib import Path
import sys

def app_root() -> Path:
    return Path(__file__).resolve().parents[1] # This script is at project root

print(f"App root: {app_root()}")
backend_app_file = app_root() / "backend" / "app.py"
print(f"Backend app file: {backend_app_file}")
print(f"Backend app parents[0]: {backend_app_file.parents[0]}")
print(f"Backend app parents[1]: {backend_app_file.parents[1]}")

from backend.utils.runtime import app_root as runtime_app_root
print(f"Runtime app root: {runtime_app_root()}")
