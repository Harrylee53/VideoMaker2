#!/usr/bin/env python3
"""
Diagnostic utility for Reddit Video Maker Bot
Checks system components and validates configuration
"""

import os
import sys
import subprocess
import json
from pathlib import Path
import logging
import importlib


class Diagnostics:
    """Main diagnostics class for the Reddit Video Maker Bot"""

    def __init__(self, gui_logger=None):
        self.logger = gui_logger or logging.getLogger(__name__)
        self.results = {
            "ffmpeg": {"status": "unknown", "version": None, "error": None},
            "python_version": {"status": "unknown", "version": None},
            "required_modules": {},
            "background_videos": {"total": 0, "valid": 0, "invalid": 0, "errors": []},
            "configuration": {"status": "unknown", "errors": []},
            "temp_directories": {"status": "unknown", "paths": []},
            "disk_space": {"status": "unknown", "available": None}
        }

    def run_all_checks(self):
        """Run all diagnostic checks"""
        self.logger.info("Starting comprehensive system diagnostics...")

        # Core system checks
        self.check_python_version()
        self.check_ffmpeg()
        self.check_required_modules()
        self.check_disk_space()

        # Application specific checks
        self.check_configuration()
        self.check_directories()
        self.check_background_videos()

        # Generate summary
        self.print_summary()

    def check_python_version(self):
        """Check Python version compatibility"""
        try:
            version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
            self.logger.info(f"✓ Python {version}")

            if sys.version_info.major == 3 and sys.version_info.minor in [10, 11]:
                self.results["python_version"]["status"] = "ok"
            else:
                self.results["python_version"]["status"] = "warning"
                self.logger.warning(f"⚠️ Python {version} - Recommended: Python 3.10 or 3.11")

            self.results["python_version"]["version"] = version

        except Exception as e:
            self.results["python_version"]["status"] = "error"
            self.results["python_version"]["error"] = str(e)
            self.logger.error(f"❌ Python version check failed: {e}")

    def check_ffmpeg(self):
        """Check FFmpeg installation and version"""
        try:
            result = subprocess.run(["ffmpeg", "-version"],
                                  capture_output=True, text=True, timeout=10)

            if result.returncode == 0:
                lines = result.stdout.split('\n')
                version_line = next((line for line in lines if 'ffmpeg version' in line), "")
                version = version_line.split('version')[1].split()[0] if 'version' in version_line else "unknown"

                self.results["ffmpeg"]["status"] = "ok"
                self.results["ffmpeg"]["version"] = version
                self.logger.info(f"✓ FFmpeg {version} installed")
            else:
                self.results["ffmpeg"]["status"] = "error"
                self.results["ffmpeg"]["error"] = "FFmpeg not found or not working"
                self.logger.error("❌ FFmpeg not found - Required for video processing")

        except subprocess.TimeoutExpired:
            self.results["ffmpeg"]["status"] = "error"
            self.results["ffmpeg"]["error"] = "FFmpeg check timed out"
            self.logger.error("❌ FFmpeg check timed out")
        except FileNotFoundError:
            self.results["ffmpeg"]["status"] = "error"
            self.results["ffmpeg"]["error"] = "FFmpeg executable not found in PATH"
            self.logger.error("❌ FFmpeg not found - Install FFmpeg for video processing")
        except Exception as e:
            self.results["ffmpeg"]["status"] = "error"
            self.results["ffmpeg"]["error"] = str(e)
            self.logger.error(f"❌ FFmpeg check failed: {e}")

    def check_required_modules(self):
        """Check if required Python modules are installed"""
        required_modules = [
            "moviepy", "PIL", "ffmpeg", "pytube", "tqdm", "rich", "toml",
            "requests", "numpy", "scipy", "imageio", "decorator", "imageio_ffmpeg"
        ]

        tts_modules = [
            ("TTS", ["TTS"]),
            ("pytube", ["pytube"]),
            ("streamlink", ["streamlink"]),
            ("elevenlabs", ["elevenlabs"]),
            ("awspolly", ["boto3", "pydub"]),
            ("tiktoktts", ["TikTokApi"]),
        ]

        self.logger.info("Checking required modules...")

        for module in required_modules:
            try:
                importlib.import_module(module)
                self.results["required_modules"][module] = {"status": "ok"}
                self.logger.info(f"✓ {module}")
            except ImportError as e:
                self.results["required_modules"][module] = {"status": "missing", "error": str(e)}
                self.logger.error(f"❌ {module} - Missing or broken")

        # Check TTS modules
        self.logger.info("Checking TTS modules...")
        for display_name, modules in tts_modules:
            try:
                for module in modules:
                    importlib.import_module(module.replace("-", "_"))
                self.results["required_modules"][display_name] = {"status": "ok"}
                self.logger.info(f"✓ {display_name}")
            except ImportError:
                self.results["required_modules"][display_name] = {"status": "missing"}
                self.logger.info(f"⚠️ {display_name} - Not available")

    def check_configuration(self):
        """Check configuration file"""
        config_paths = ["config.toml", "utils/.config.template.toml"]

        for config_path in config_paths:
            if os.path.exists(config_path):
                try:
                    import toml
                    with open(config_path, 'r') as f:
                        config = toml.load(f)

                    self.results["configuration"]["status"] = "ok"
                    self.logger.info(f"✓ Configuration file found: {config_path}")

                    # Check critical sections
                    critical_sections = ["settings", "reddit"]
                    for section in critical_sections:
                        if section in config:
                            self.logger.info(f"✓ Section '{section}' found")
                        else:
                            self.results["configuration"]["errors"].append(f"Missing section: {section}")
                            self.logger.error(f"❌ Missing section: {section}")

                    break  # Found one config file

                except Exception as e:
                    self.results["configuration"]["status"] = "error"
                    self.results["configuration"]["errors"].append(str(e))
                    self.logger.error(f"❌ Configuration error: {e}")
            else:
                self.logger.info(f"⚠️ Configuration file not found: {config_path}")

    def check_directories(self):
        """Check required directories"""
        required_dirs = [
            "assets",
            "assets/temp",
            "assets/backgrounds",
            "assets/backgrounds/video",
            "assets/backgrounds/audio",
            "results",
            "utils"
        ]

        self.logger.info("Checking directories...")

        for dir_path in required_dirs:
            if os.path.exists(dir_path):
                if os.access(dir_path, os.W_OK):
                    self.logger.info(f"✓ {dir_path}")
                    self.results["temp_directories"]["paths"].append({"path": dir_path, "status": "ok"})
                else:
                    self.logger.error(f"❌ {dir_path} - No write permission")
                    self.results["temp_directories"]["paths"].append({"path": dir_path, "status": "no_write"})
            else:
                try:
                    os.makedirs(dir_path, exist_ok=True)
                    self.logger.info(f"✓ {dir_path} - Created")
                    self.results["temp_directories"]["paths"].append({"path": dir_path, "status": "created"})
                except Exception as e:
                    self.logger.error(f"❌ {dir_path} - Failed to create: {e}")
                    self.results["temp_directories"]["paths"].append({"path": dir_path, "status": "error", "error": str(e)})

        if self.results["temp_directories"]["paths"]:
            self.results["temp_directories"]["status"] = "ok"

    def check_background_videos(self):
        """Check background video files"""
        video_dir = Path("assets/backgrounds/video")

        if not video_dir.exists():
            self.logger.error("❌ Backgrounds video directory not found")
            self.results["background_videos"]["errors"].append("Directory not found")
            return

        video_files = list(video_dir.glob("*.mp4"))
        self.results["background_videos"]["total"] = len(video_files)

        if not video_files:
            self.logger.warning("⚠️ No background video files found")
            return

        try:
            # Try to import video validator
            sys.path.insert(0, str(Path(__file__).parent))
            from video_validator import validate_background_video_set

            valid_count, total_count = validate_background_video_set(str(video_dir))

            self.results["background_videos"]["valid"] = valid_count
            self.results["background_videos"]["invalid"] = total_count - valid_count

            if valid_count == total_count:
                self.logger.info(f"✓ All {total_count} background videos are valid")
            elif valid_count == 0:
                self.logger.error(f"❌ All {total_count} background videos are invalid")
            else:
                self.logger.warning(f"⚠️ {valid_count}/{total_count} background videos are valid")

        except ImportError:
            self.logger.error("❌ Video validator module not found")
            self.results["background_videos"]["errors"].append("Validator module missing")
        except Exception as e:
            self.logger.error(f"❌ Error checking background videos: {e}")
            self.results["background_videos"]["errors"].append(str(e))

    def check_disk_space(self):
        """Check available disk space"""
        try:
            if sys.platform == "win32":
                import shutil
                total, used, free = shutil.disk_usage(".")
            else:
                stat = os.statvfs(".")
                free = stat.f_blocks * stat.f_frsize
                total = (stat.f_blocks + stat.f_bavail - stat.f_bfree) * stat.f_frsize

            # Convert to GB
            free_gb = free / (1024**3)
            total_gb = total / (1024**3)

            self.results["disk_space"]["available"] = free_gb
            self.results["disk_space"]["total"] = total_gb

            if free_gb > 2:  # At least 2GB free
                self.results["disk_space"]["status"] = "ok"
                self.logger.info(f"✓ Disk space: {free_gb:.1f}GB available")
            elif free_gb > 0.5:
                self.results["disk_space"]["status"] = "warning"
                self.logger.warning(f"⚠️ Disk space: {free_gb:.1f}GB available - Consider freeing up space")
            else:
                self.results["disk_space"]["status"] = "error"
                self.logger.error(f"❌ Low disk space: {free_gb:.1f}GB available - Free up disk space")

        except Exception as e:
            self.results["disk_space"]["status"] = "error"
            self.results["disk_space"]["error"] = str(e)
            self.logger.error(f"❌ Disk space check failed: {e}")

    def print_summary(self):
        """Print diagnostic summary"""
        self.logger.info("\n=== DIAGNOSTICS SUMMARY ===\n")

        # Overall status
        errors = []
        warnings = []

        for category, data in self.results.items():
            if isinstance(data, dict) and data.get("status") == "error":
                errors.append(category)
            elif isinstance(data, dict) and data.get("status") == "warning":
                warnings.append(category)

        if not errors:
            self.logger.info("✅ ALL CHECKS PASSED - System ready!")
        elif len(errors) <= 2:
            self.logger.warning("⚠️ MINOR ISSUES FOUND - Some features may not work correctly")
        else:
            self.logger.error("❌ MULTIPLE ISSUES FOUND - Fix critical problems before continuing")

        if errors:
            self.logger.info("Critical issues found:")
            for error in errors:
                self.logger.info(f"  - {error}")

        if warnings:
            self.logger.info("Warnings:")
            for warning in warnings:
                self.logger.info(f"  - {warning}")

        self.logger.info("\n=== END DIAGNOSTICS ===")

    def get_results_json(self):
        """Return results as JSON string"""
        return json.dumps(self.results, indent=2)

    def save_results(self, filepath):
        """Save results to file"""
        try:
            with open(filepath, 'w') as f:
                json.dump(self.results, f, indent=2)
            self.logger.info(f"✅ Diagnostics results saved to {filepath}")
        except Exception as e:
            self.logger.error(f"❌ Failed to save results: {e}")


def set_gui_logger(logger_func):
    """Set logger function for GUI mode"""
    global gui_logger
    gui_logger = logger_func


def run_diagnostics():
    """Main entry point for diagnostics"""
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    formatter = logging.Formatter('%(message)s')
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Create diagnostics instance
    diagnostics = Diagnostics(logger)
    diagnostics.run_all_checks()

    return diagnostics.results


if __name__ == "__main__":
    run_diagnostics()
