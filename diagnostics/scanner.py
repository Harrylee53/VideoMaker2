#!/usr/bin/env python3
"""
Comprehensive diagnostics scanner for Reddit Video Maker Bot.
Performs extensive health checks across all project components.
"""

import os
import sys
import subprocess
import importlib
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional
import logging

# =============================================================================
# PIL Compatibility Patch for Pillow 10.0.0+
# moviepy 1.0.3 uses PIL.Image.ANTIALIAS which was removed in Pillow 10.0.0
# This patch adds ANTIALIAS as an alias for Resampling.LANCZOS
# =============================================================================
try:
    from PIL import Image
    if not hasattr(Image, 'ANTIALIAS'):
        Image.ANTIALIAS = Image.Resampling.LANCZOS
except ImportError:
    pass

logger = logging.getLogger(__name__)


class DiagnosticsResult:
    """Result from a single diagnostic check."""
    
    def __init__(self, category: str, check_name: str, status: str, 
                 message: str, details: Optional[Dict] = None):
        self.category = category
        self.check_name = check_name
        self.status = status  # PASS, WARNING, FAIL
        self.message = message
        self.details = details or {}
        self.timestamp = datetime.now().isoformat()
    
    def to_dict(self) -> Dict:
        return {
            "category": self.category,
            "check_name": self.check_name,
            "status": self.status,
            "message": self.message,
            "details": self.details,
            "timestamp": self.timestamp
        }


class ComprehensiveDiagnosticsScanner:
    """Comprehensive diagnostics scanner for the entire project."""
    
    def __init__(self):
        self.results: List[DiagnosticsResult] = []
        self.project_root = Path(__file__).parent.parent
    
    def run_all_checks(self) -> List[DiagnosticsResult]:
        """Run all diagnostic checks."""
        logger.info("Starting comprehensive diagnostics scan...")
        
        # System checks
        self.check_python_version()
        self.check_ffmpeg()
        self.check_moviepy()
        
        # Dependency checks
        self.check_core_dependencies()
        self.check_tts_dependencies()
        
        # Configuration checks
        self.check_config_files()
        self.check_config_schema()
        
        # Directory checks
        self.check_required_directories()
        self.check_directory_permissions()
        
        # Asset checks
        self.check_background_assets()
        self.check_font_files()
        
        # Secrets checks
        self.check_secrets_directory()
        
        # TTS engine checks
        self.check_tts_engines()
        
        # Upload adapter checks
        self.check_upload_adapters()
        
        # Module import checks
        self.check_module_imports()
        
        # Reddit API checks
        self.check_reddit_api()
        
        # Disk space checks
        self.check_disk_space()
        
        logger.info(f"Diagnostics scan completed: {len(self.results)} checks performed")
        return self.results
    
    def add_result(self, category: str, check_name: str, status: str, 
                   message: str, details: Optional[Dict] = None):
        """Add a diagnostic result."""
        result = DiagnosticsResult(category, check_name, status, message, details)
        self.results.append(result)
        
        # Log based on status
        log_msg = f"[{category}] {check_name}: {status} - {message}"
        if status == "PASS":
            logger.info(log_msg)
        elif status == "WARNING":
            logger.warning(log_msg)
        else:  # FAIL
            logger.error(log_msg)
    
    def check_python_version(self):
        """Check Python version compatibility."""
        try:
            version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
            
            if sys.version_info.major == 3 and sys.version_info.minor in [10, 11]:
                self.add_result("System", "Python Version", "PASS",
                              f"Python {version} (recommended version)", 
                              {"version": version})
            elif sys.version_info.major == 3 and sys.version_info.minor >= 8:
                self.add_result("System", "Python Version", "WARNING",
                              f"Python {version} (recommended: 3.10 or 3.11)", 
                              {"version": version})
            else:
                self.add_result("System", "Python Version", "FAIL",
                              f"Python {version} (incompatible)", 
                              {"version": version})
        except Exception as e:
            self.add_result("System", "Python Version", "FAIL",
                          f"Could not determine Python version: {e}")
    
    def check_ffmpeg(self):
        """Check FFmpeg installation and version."""
        try:
            result = subprocess.run(["ffmpeg", "-version"],
                                  capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                version_line = next((line for line in lines if 'ffmpeg version' in line), "")
                version = version_line.split('version')[1].split()[0] if 'version' in version_line else "unknown"
                
                self.add_result("Dependencies", "FFmpeg", "PASS",
                              f"FFmpeg {version} installed", 
                              {"version": version})
            else:
                self.add_result("Dependencies", "FFmpeg", "FAIL",
                              "FFmpeg not working properly")
        except subprocess.TimeoutExpired:
            self.add_result("Dependencies", "FFmpeg", "FAIL",
                          "FFmpeg check timed out")
        except FileNotFoundError:
            self.add_result("Dependencies", "FFmpeg", "FAIL",
                          "FFmpeg not found in PATH - required for video processing")
        except Exception as e:
            self.add_result("Dependencies", "FFmpeg", "FAIL",
                          f"FFmpeg check error: {e}")
    
    def check_moviepy(self):
        """Check MoviePy availability."""
        try:
            import moviepy
            version = getattr(moviepy, '__version__', 'unknown')
            self.add_result("Dependencies", "MoviePy", "PASS",
                          f"MoviePy {version} available", 
                          {"version": version})
        except ImportError:
            self.add_result("Dependencies", "MoviePy", "FAIL",
                          "MoviePy not installed - required for video composition")
    
    def check_core_dependencies(self):
        """Check core Python dependencies."""
        core_deps = [
            "toml", "tomlkit", "PIL", "requests", "numpy", 
            "praw", "playwright", "rich", "tqdm"
        ]
        
        for dep in core_deps:
            try:
                module = importlib.import_module(dep)
                version = getattr(module, '__version__', 'unknown')
                self.add_result("Dependencies", f"Module: {dep}", "PASS",
                              f"{dep} available (version: {version})", 
                              {"version": version})
            except ImportError:
                self.add_result("Dependencies", f"Module: {dep}", "FAIL",
                              f"{dep} not installed")
    
    def check_tts_dependencies(self):
        """Check TTS engine dependencies."""
        tts_deps = {
            "GoogleTranslate": ["gtts"],
            "AWSPolly": ["boto3", "pydub"],
            "TikTok": ["TikTokTTS"],
            "ElevenLabs": ["elevenlabs"],
            "Piper": []  # Piper uses subprocess, not a Python module
        }
        
        for engine, modules in tts_deps.items():
            if not modules:  # Piper case
                # Check if piper executable exists
                piper_path = self.project_root / "piper" / "piper"
                if piper_path.exists():
                    self.add_result("TTS Engines", f"{engine} TTS", "PASS",
                                  "Piper executable found")
                else:
                    self.add_result("TTS Engines", f"{engine} TTS", "WARNING",
                                  "Piper executable not found")
                continue
            
            all_available = True
            for module in modules:
                try:
                    importlib.import_module(module)
                except ImportError:
                    all_available = False
                    break
            
            if all_available:
                self.add_result("TTS Engines", f"{engine} TTS", "PASS",
                              f"{engine} dependencies available")
            else:
                self.add_result("TTS Engines", f"{engine} TTS", "WARNING",
                              f"{engine} dependencies not fully installed")
    
    def check_config_files(self):
        """Check configuration file validity."""
        # Check for modular config
        modular_config_dir = self.project_root / "config"
        legacy_config = self.project_root / "config.toml"
        
        if modular_config_dir.exists():
            module_files = [
                "App.toml", "TTSConfig.toml", "RedditConfig.toml",
                "BackgroundConfig.toml", "VideoGeneratorConfig.toml",
                "CompilationsConfig.toml", "UploadConfig.toml"
            ]
            
            found_modules = []
            for module_file in module_files:
                module_path = modular_config_dir / module_file
                if module_path.exists():
                    try:
                        import toml
                        with open(module_path, 'r') as f:
                            toml.load(f)
                        found_modules.append(module_file)
                    except Exception as e:
                        self.add_result("Config", f"Config File: {module_file}", "FAIL",
                                      f"Failed to parse {module_file}: {e}")
                        continue
            
            if found_modules:
                self.add_result("Config", "Config Files", "PASS",
                              f"Modular config found ({len(found_modules)} modules)", 
                              {"modules": found_modules})
            else:
                self.add_result("Config", "Config Files", "WARNING",
                              "Modular config directory exists but no valid modules found")
        
        # Check legacy config
        if legacy_config.exists():
            try:
                import toml
                with open(legacy_config, 'r') as f:
                    toml.load(f)
                self.add_result("Config", "Legacy Config", "PASS",
                              "Legacy config.toml is valid")
            except Exception as e:
                self.add_result("Config", "Legacy Config", "FAIL",
                              f"Legacy config.toml is invalid: {e}")
        else:
            if not modular_config_dir.exists() or not found_modules:
                self.add_result("Config", "Config Files", "FAIL",
                              "No configuration files found")
    
    def check_config_schema(self):
        """Check configuration schema compliance."""
        try:
            # Try to load config using ConfigManager
            sys.path.insert(0, str(self.project_root))
            from config.manager import ConfigManager
            
            manager = ConfigManager()
            config = manager.load()
            
            # Check for required sections
            required_sections = ["settings", "reddit", "tts"]
            missing = []
            
            for section in required_sections:
                if section not in config:
                    missing.append(section)
            
            if missing:
                self.add_result("Config", "Config Schema", "WARNING",
                              f"Missing sections: {', '.join(missing)}", 
                              {"missing_sections": missing})
            else:
                self.add_result("Config", "Config Schema", "PASS",
                              "All required config sections present")
        except Exception as e:
            self.add_result("Config", "Config Schema", "FAIL",
                          f"Could not validate config schema: {e}")
    
    def check_required_directories(self):
        """Check required directories exist."""
        required_dirs = [
            "assets",
            "assets/temp",
            "assets/backgrounds",
            "assets/backgrounds/video",
            "assets/backgrounds/audio",
            "results",
            "utils",
            "video_creation",
            "config",
            "tests"
        ]
        
        missing = []
        for dir_path in required_dirs:
            full_path = self.project_root / dir_path
            if not full_path.exists():
                missing.append(dir_path)
        
        if missing:
            self.add_result("File System", "Required Directories", "WARNING",
                          f"Missing directories: {', '.join(missing)}", 
                          {"missing": missing})
        else:
            self.add_result("File System", "Required Directories", "PASS",
                          "All required directories exist")
    
    def check_directory_permissions(self):
        """Check directory permissions."""
        critical_dirs = [
            "assets/temp",
            "results",
            "assets/backgrounds"
        ]
        
        permission_issues = []
        for dir_path in critical_dirs:
            full_path = self.project_root / dir_path
            if full_path.exists():
                if not os.access(full_path, os.W_OK):
                    permission_issues.append(dir_path)
        
        if permission_issues:
            self.add_result("File System", "Directory Permissions", "FAIL",
                          f"No write permission: {', '.join(permission_issues)}", 
                          {"no_write": permission_issues})
        else:
            self.add_result("File System", "Directory Permissions", "PASS",
                          "All critical directories are writable")
    
    def check_background_assets(self):
        """Check background asset integrity."""
        video_dir = self.project_root / "assets" / "backgrounds" / "video"
        audio_dir = self.project_root / "assets" / "backgrounds" / "audio"
        
        # Check video backgrounds
        if video_dir.exists():
            video_files = list(video_dir.glob("*.mp4"))
            if video_files:
                total_size = sum(f.stat().st_size for f in video_files)
                self.add_result("Assets", "Background Videos", "PASS",
                              f"Found {len(video_files)} video files ({total_size / (1024**2):.1f} MB)", 
                              {"count": len(video_files), "size_mb": total_size / (1024**2)})
            else:
                self.add_result("Assets", "Background Videos", "WARNING",
                              "No background video files found")
        else:
            self.add_result("Assets", "Background Videos", "FAIL",
                          "Background video directory does not exist")
        
        # Check audio backgrounds
        if audio_dir.exists():
            audio_files = list(audio_dir.glob("*.mp3")) + list(audio_dir.glob("*.wav"))
            if audio_files:
                self.add_result("Assets", "Background Audio", "PASS",
                              f"Found {len(audio_files)} audio files", 
                              {"count": len(audio_files)})
            else:
                self.add_result("Assets", "Background Audio", "WARNING",
                              "No background audio files found")
        else:
            self.add_result("Assets", "Background Audio", "WARNING",
                          "Background audio directory does not exist")
    
    def check_font_files(self):
        """Check font files."""
        fonts_dir = self.project_root / "fonts"
        
        if fonts_dir.exists():
            font_files = list(fonts_dir.glob("*.ttf")) + list(fonts_dir.glob("*.otf"))
            if font_files:
                self.add_result("Assets", "Fonts", "PASS",
                              f"Found {len(font_files)} font files", 
                              {"count": len(font_files)})
            else:
                self.add_result("Assets", "Fonts", "WARNING",
                              "No font files found")
        else:
            self.add_result("Assets", "Fonts", "WARNING",
                          "Fonts directory does not exist")
    
    def check_secrets_directory(self):
        """Check secrets directory and validate paths."""
        secrets_dir = self.project_root / "secrets"
        
        if not secrets_dir.exists():
            self.add_result("Secrets", "Secrets Directory", "WARNING",
                          "Secrets directory does not exist")
            return
        
        # Check permissions
        if not os.access(secrets_dir, os.R_OK):
            self.add_result("Secrets", "Secrets Directory", "FAIL",
                          "No read permission on secrets directory")
            return
        
        # Count secret files
        secret_files = list(secrets_dir.glob("*.txt")) + list(secrets_dir.glob("*.json"))
        self.add_result("Secrets", "Secrets Directory", "PASS",
                      f"Secrets directory exists with {len(secret_files)} credential files", 
                      {"count": len(secret_files)})
    
    def check_tts_engines(self):
        """Check configured TTS engines."""
        try:
            sys.path.insert(0, str(self.project_root))
            from config.manager import ConfigManager
            
            manager = ConfigManager()
            config = manager.load()
            
            tts_config = config.get("tts", {})
            provider = tts_config.get("provider", "GoogleTranslate")
            
            self.add_result("TTS Engines", "Configured TTS", "PASS",
                          f"TTS provider configured: {provider}", 
                          {"provider": provider})
        except Exception as e:
            self.add_result("TTS Engines", "Configured TTS", "WARNING",
                          f"Could not determine TTS configuration: {e}")
    
    def check_upload_adapters(self):
        """Check upload adapter functionality."""
        try:
            sys.path.insert(0, str(self.project_root))
            from uploads.manager import UploadManager
            from uploads.youtube import YouTubeAdapter
            from uploads.tiktok import TikTokAdapter
            from uploads.instagram import InstagramAdapter
            from uploads.facebook import FacebookAdapter
            
            self.add_result("Upload Adapters", "Upload Modules", "PASS",
                          "All upload adapter modules are importable")
        except Exception as e:
            self.add_result("Upload Adapters", "Upload Modules", "FAIL",
                          f"Could not import upload adapters: {e}")
    
    def check_module_imports(self):
        """Check that key modules can be imported."""
        key_modules = [
            "video_creation.background",
            "video_creation.final_video",
            "video_creation.screenshot_downloader",
            "video_creation.voices",
            "reddit.subreddit",
            "utils.settings"
        ]
        
        failed_imports = []
        for module_name in key_modules:
            try:
                sys.path.insert(0, str(self.project_root))
                importlib.import_module(module_name)
            except Exception as e:
                failed_imports.append(f"{module_name}: {e}")
        
        if failed_imports:
            self.add_result("Module Imports", "Project Modules", "FAIL",
                          f"Failed to import {len(failed_imports)} modules", 
                          {"failures": failed_imports})
        else:
            self.add_result("Module Imports", "Project Modules", "PASS",
                          "All key project modules importable")
    
    def check_reddit_api(self):
        """Check Reddit API connectivity (if credentials present)."""
        try:
            sys.path.insert(0, str(self.project_root))
            from config.manager import ConfigManager
            
            manager = ConfigManager()
            config = manager.load()
            
            reddit_config = config.get("reddit", {}).get("creds", {})
            
            if reddit_config.get("client_id") and reddit_config.get("client_secret"):
                # Credentials are configured
                self.add_result("External APIs", "Reddit API", "PASS",
                              "Reddit API credentials configured")
            else:
                self.add_result("External APIs", "Reddit API", "WARNING",
                              "Reddit API credentials not configured")
        except Exception as e:
            self.add_result("External APIs", "Reddit API", "WARNING",
                          f"Could not check Reddit API: {e}")
    
    def check_disk_space(self):
        """Check available disk space."""
        try:
            if sys.platform == "win32":
                import shutil
                total, used, free = shutil.disk_usage(".")
            else:
                stat = os.statvfs(".")
                free = stat.f_bavail * stat.f_frsize
                total = stat.f_blocks * stat.f_frsize
            
            free_gb = free / (1024**3)
            total_gb = total / (1024**3)
            
            if free_gb > 5:
                status = "PASS"
                message = f"{free_gb:.1f} GB available (sufficient)"
            elif free_gb > 2:
                status = "WARNING"
                message = f"{free_gb:.1f} GB available (low)"
            else:
                status = "FAIL"
                message = f"{free_gb:.1f} GB available (critically low)"
            
            self.add_result("System", "Disk Space", status, message,
                          {"free_gb": free_gb, "total_gb": total_gb})
        except Exception as e:
            self.add_result("System", "Disk Space", "WARNING",
                          f"Could not check disk space: {e}")
    
    def get_summary(self) -> Dict[str, int]:
        """Get summary statistics of diagnostics results."""
        summary = {"PASS": 0, "WARNING": 0, "FAIL": 0, "TOTAL": len(self.results)}
        
        for result in self.results:
            summary[result.status] = summary.get(result.status, 0) + 1
        
        return summary


def run_comprehensive_diagnostics() -> List[DiagnosticsResult]:
    """Run comprehensive diagnostics and return results."""
    scanner = ComprehensiveDiagnosticsScanner()
    results = scanner.run_all_checks()
    return results


if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    
    # Run diagnostics
    results = run_comprehensive_diagnostics()
    
    # Print summary
    scanner = ComprehensiveDiagnosticsScanner()
    scanner.results = results
    summary = scanner.get_summary()
    
    print(f"\n=== DIAGNOSTICS SUMMARY ===")
    print(f"Total Checks: {summary['TOTAL']}")
    print(f"Passed: {summary.get('PASS', 0)}")
    print(f"Warnings: {summary.get('WARNING', 0)}")
    print(f"Failed: {summary.get('FAIL', 0)}")
