import os
import subprocess
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Global logger variable for GUI integration
_gui_logger = None

def set_gui_logger(logger_function):
    """
    Set the GUI logger function for integration with GUI logging system.
    Logger function should accept (message, level) parameters.
    """
    global _gui_logger
    _gui_logger = logger_function

def log_message(message, level="info"):
    """
    Log a message either to console or to the GUI logger if available.
    """
    global _gui_logger
    if _gui_logger:
        _gui_logger(message, level)
    else:
        logger.log(getattr(logging, level.upper(), logging.INFO), message)


class VideoValidator:
    """Class to validate video files for both background videos and generated compilations"""

    def __init__(self, ffmpeg_path: str = "ffmpeg"):
        self.ffmpeg_path = ffmpeg_path

    def validate_video_file(self, video_path: str, quick_check: bool = False) -> Dict:
        """
        Validate a video file for use in video generation

        Args:
            video_path: Path to the video file
            quick_check: Perform quick validation (skip detailed metadata)

        Returns:
            Dictionary with validation results
        """
        result = {
            "valid": False,
            "errors": [],
            "warnings": [],
            "duration": None,
            "codec": None,
            "resolution": None,
            "file_size": None,
            "bitrate": None
        }

        try:
            # Check if file exists and get basic info
            if not Path(video_path).exists():
                result["errors"].append(f"File does not exist: {video_path}")
                return result

            file_size = os.path.getsize(video_path)
            result["file_size"] = file_size

            if file_size == 0:
                result["errors"].append("File is empty (0 bytes)")
                return result

            # Quick check for file size validation (background videos are typically 50MB+)
            if file_size < 10 * 1024 * 1024 and not quick_check:  # 10MB minimum
                result["warnings"].append(f"File seems unusually small: {file_size / (1024*1024):.2f} MB")

            # FFmpeg validation
            validation_result = self._validate_with_ffmpeg(video_path)
            result.update(validation_result)

            # Get detailed metadata if not quick check
            if not quick_check and validation_result["valid"]:
                metadata = self._get_video_metadata(video_path)
                result.update(metadata)

        except Exception as e:
            result["errors"].append(f"Unexpected error during validation: {str(e)}")

        return result

    def _validate_with_ffmpeg(self, video_path: str, timeout_seconds: int = 60) -> Dict:
        """Validate video using FFmpeg processing"""
        result = {"valid": False, "errors": []}

        try:
            # Test video decoding with FFmpeg (copy streams to null)
            cmd = [
                self.ffmpeg_path, "-i", video_path,
                "-f", "null", "-c:v", "copy", "-c:a", "copy", "-",
                "-hide_banner", "-v", "error", "-stats"
            ]

            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_seconds
            )

            if process.returncode == 0:
                result["valid"] = True
            else:
                stderr = process.stderr.strip()
                result["errors"] = self._parse_ffmpeg_errors(stderr)

        except subprocess.TimeoutExpired:
            result["errors"].append("Video validation timed out - file may be corrupted or too large")
        except FileNotFoundError:
            result["errors"].append("FFmpeg not found - install FFmpeg to validate videos")

        return result

    def _parse_ffmpeg_errors(self, stderr: str) -> List[str]:
        """Parse FFmpeg error output to identify common issues"""
        errors = []

        if stderr:
            # Check for known error patterns
            if "dts" in stderr.lower():
                errors.append("DTS timestamp issues detected - common with some video formats")
            if "corrupt" in stderr.lower() or "invalid" in stderr.lower():
                errors.append("Video corruption detected")
            if "not found" in stderr.lower():
                errors.append("Missing codec or format support")
            if "permissions" in stderr.lower():
                errors.append("File access permission issue")

            # Add the raw error if no specific pattern matched
            if not errors:
                errors.append(f"FFmpeg error: {stderr[:200]}...")

        return errors

    def _get_video_metadata(self, video_path: str) -> Dict:
        """Get video metadata using ffprobe"""
        metadata = {}

        try:
            cmd = [
                "ffprobe", "-v", "quiet", "-print_format", "json",
                "-show_format", "-show_streams", video_path
            ]

            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )

            if process.returncode == 0:
                probe_data = json.loads(process.stdout)

                # Extract video stream information
                if "streams" in probe_data:
                    for stream in probe_data["streams"]:
                        if stream.get("codec_type") == "video":
                            metadata["codec"] = stream.get("codec_name")
                            metadata["resolution"] = f"{stream.get('width', '?')}x{stream.get('height', '?')}"
                            metadata["framerate"] = stream.get("r_frame_rate", "?")
                            break

                # Extract format information
                if "format" in probe_data:
                    metadata["duration"] = float(probe_data["format"].get("duration", 0))
                    metadata["bitrate"] = probe_data["format"].get("bit_rate")
                    metadata["format"] = probe_data["format"].get("format_name")

        except Exception as e:
            logger.warning(f"Failed to get video metadata: {e}")

        return metadata

    def validate_background_videos(self, videos_dir: str = "assets/backgrounds/video/") -> Dict[str, Dict]:
        """Validate all background videos in the specified directory"""
        results = {}

        if not Path(videos_dir).exists():
            return {"error": f"Directory does not exist: {videos_dir}"}

        video_files = list(Path(videos_dir).glob("*.mp4"))
        logger.info(f"Validating {len(video_files)} background videos")

        for video_file in video_files:
            logger.info(f"Validating background video: {video_file.name}")
            results[video_file.name] = self.validate_video_file(str(video_file))

        return results

    def validate_compilation_videos(self, compilations_dir: str = "compilations/") -> Dict[str, Dict]:
        """Validate generated compilation videos"""
        results = {}

        if not Path(compilations_dir).exists():
            return {"error": f"Compilations directory does not exist: {compilations_dir}"}

        # Look for common video formats
        video_files = []
        for ext in ["*.mp4", "*.mov", "*.avi", "*.mkv", "*.flv", "*.webm"]:
            video_files.extend(list(Path(compilations_dir).glob(ext)))

        logger.info(f"Validating {len(video_files)} compilation videos")

        for video_file in video_files:
            logger.info(f"Validating compilation: {video_file.name}")
            results[video_file.name] = self.validate_video_file(str(video_file), quick_check=True)

        return results

    def repair_video_file(self, video_path: str, backup: bool = True) -> Dict:
        """Attempt to repair a corrupted video by re-encoding"""
        result = {
            "success": False,
            "error": None,
            "backup_created": False,
            "method_used": None
        }

        try:
            # Create backup if requested
            if backup:
                backup_path = f"{video_path}.backup"
                with open(video_path, 'rb') as src, open(backup_path, 'wb') as dst:
                    dst.write(src.read())
                result["backup_created"] = True
                logger.info(f"Backup created: {backup_path}")

            # Method 1: Try direct re-encoding with error resilience options
            output_path = f"{video_path}.temp_repair"

            cmd = [
                self.ffmpeg_path, "-err_detect", "ignore_err",  # Ignore errors if possible
                "-i", video_path,
                "-c:v", "libx264", "-c:a", "aac",
                "-avoid_negative_ts", "make_zero",  # Fix DTS timestamp issues
                "-fflags", "+discardcorrupt",  # Discard corrupted frames
                "-v", "error",
                output_path
            ]

            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600  # 10 minute timeout for large files
            )

            if process.returncode == 0:
                os.replace(output_path, video_path)
                result["success"] = True
                result["method_used"] = "re_encoding"
                logger.info(f"Successfully repaired video: {video_path}")
                return result

            # Method 2: If re-encoding fails, try stream copying (copy valid parts)
            logger.info("Re-encoding failed, trying stream copying...")
            cmd_copy = [
                self.ffmpeg_path, "-fflags", "+discardcorrupt+genpts",
                "-i", video_path,
                "-c", "copy",
                "-avoid_negative_ts", "make_zero",
                "-v", "error",
                output_path
            ]

            process_copy = subprocess.run(
                cmd_copy,
                capture_output=True,
                text=True,
                timeout=300
            )

            if process_copy.returncode == 0:
                os.replace(output_path, video_path)
                result["success"] = True
                result["method_used"] = "stream_copy"
                logger.info(f"Successfully repaired video with stream copying: {video_path}")
                return result

            # If both methods fail
            stderr_combined = process.stderr + process_copy.stderr
            result["error"] = f"All repair methods failed: {stderr_combined[:200]}..."

            # Clean up temp file
            if Path(output_path).exists():
                Path(output_path).unlink()

        except subprocess.TimeoutExpired:
            result["error"] = "Video repair timed out"
        except Exception as e:
            result["error"] = f"Repair failed with exception: {str(e)}"

        return result

    def get_corrupted_videos(self, videos_dir: str, video_type: str = "background") -> List[Tuple[str, List[str]]]:
        """Get list of corrupted videos and their issues"""
        if video_type == "background":
            results = self.validate_background_videos(videos_dir)
        elif video_type == "compilation":
            results = self.validate_compilation_videos(videos_dir)
        else:
            raise ValueError("video_type must be 'background' or 'compilation'")

        corrupted = []

        for video_name, validation in results.items():
            if not validation.get("valid", False) and validation.get("errors"):
                corrupted.append((video_name, validation["errors"]))

        return corrupted


def validate_video_integrity(video_path: str) -> bool:
    """Simple function to check if a video is valid"""
    validator = VideoValidator()
    result = validator.validate_video_file(video_path, quick_check=True)
    return result.get("valid", False)


def validate_background_video_set(videos_dir: str = "assets/backgrounds/video/") -> Tuple[int, int]:
    """Validate all background videos and return (valid_count, total_count)"""
    validator = VideoValidator()
    results = validator.validate_background_videos(videos_dir)

    valid_count = sum(1 for r in results.values() if r.get("valid", False))
    total_count = len(results)

    return valid_count, total_count


def repair_corrupted_backgrounds(videos_dir: str = "assets/backgrounds/video/",
                                auto_repair: bool = False) -> Dict:
    """Check and optionally repair corrupted background videos"""
    validator = VideoValidator()
    corrupted = validator.get_corrupted_videos(videos_dir, "background")

    result = {
        "total_videos": len(list(Path(videos_dir).glob("*.mp4"))),
        "corrupted_videos": corrupted,
        "repaired_videos": [],
        "failed_repairs": []
    }

    if corrupted and auto_repair:
        logger.info(f"Attempting to repair {len(corrupted)} corrupted background videos")
        for video_name, errors in corrupted:
            video_path = Path(videos_dir) / video_name
            repair_result = validator.repair_video_file(str(video_path))

            if repair_result["success"]:
                result["repaired_videos"].append(video_name)
            else:
                result["failed_repairs"].append({
                    "video": video_name,
                    "errors": errors,
                    "repair_error": repair_result.get("error")
                })

    return result
