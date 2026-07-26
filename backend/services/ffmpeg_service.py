"""
FFmpeg Optimization Service

Provides optimized FFmpeg operations for video processing with:
- Hardware acceleration (NVIDIA NVENC, AMD VCE, Intel QSV)
- Optimized encoding presets for various platforms
- Batch processing capabilities
- Progress tracking
"""

import asyncio
import json
import logging
import os
import subprocess
import tempfile
from pathlib import Path
from typing import AsyncGenerator, Callable, Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum

from backend.services.base_service import BaseService

logger = logging.getLogger("backend.ffmpeg_service")


class VideoEncoder(Enum):
    """Available video encoders."""
    H264_CPU = "libx264"
    H265_CPU = "libx265"
    NVIDIA_H264 = "h264_nvenc"
    NVIDIA_H265 = "hevc_nvenc"
    AMD_H264 = "h264_amf"
    INTEL_H264 = "h264_qsv"
    VP9_CPU = "libvpx-vp9"


class AudioEncoder(Enum):
    """Available audio encoders."""
    AAC = "aac"
    OPUS = "libopus"
    MP3 = "libmp3lame"


class PlatformPreset(Enum):
    """Optimized presets for different platforms."""
    TIKTOK = "tiktok"
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    TWITTER = "twitter"
    GENERIC = "generic"


@dataclass
class EncodingSettings:
    """Configuration for video encoding."""
    video_encoder: VideoEncoder = VideoEncoder.H264_CPU
    audio_encoder: AudioEncoder = AudioEncoder.AAC
    video_bitrate: str = "8M"
    audio_bitrate: str = "192k"
    fps: int = 30
    crf: Optional[int] = 23  # Constant Rate Factor (quality)
    preset: str = "medium"  # Encoding speed preset
    pixel_format: str = "yuv420p"
    tune: Optional[str] = None  # Film, animation, grain, etc.
    profile: Optional[str] = None  # baseline, main, high
    level: Optional[str] = None  # 3.0, 4.0, 4.1, 5.0, etc.
    gop_size: int = 60  # Group of Pictures size
    # Hardware acceleration
    hwaccel_decode: Optional[str] = None  # cuda, vaapi, qsv, etc.
    # NVENC specific
    nvenc_preset: str = "p5"  # p1 (fastest) to p7 (slowest)
    nvenc_cq: int = 23  # Quality for NVENC
    nvenc_rc_lookahead: int = 8
    nvenc_b_frames: int = 2
    # Scaling
    target_width: Optional[int] = None
    target_height: Optional[int] = None
    scale_algorithm: str = "lanczos"
    # Filters
    denoise: bool = False
    sharpen: bool = False


@dataclass
class PlatformSpecs:
    """Platform-specific video requirements."""
    name: str
    max_resolution: Tuple[int, int]
    recommended_resolution: Tuple[int, int]
    aspect_ratio: str
    max_file_size_mb: int
    max_duration_seconds: int
    recommended_fps: int
    audio_codec: str
    video_codec: str


# Platform specifications
PLATFORM_SPECS = {
    PlatformPreset.TIKTOK: PlatformSpecs(
        name="TikTok",
        max_resolution=(1080, 1920),
        recommended_resolution=(1080, 1920),
        aspect_ratio="9:16",
        max_file_size_mb=287,
        max_duration_seconds=600,
        recommended_fps=30,
        audio_codec="aac",
        video_codec="h264"
    ),
    PlatformPreset.YOUTUBE: PlatformSpecs(
        name="YouTube",
        max_resolution=(3840, 2160),
        recommended_resolution=(1920, 1080),
        aspect_ratio="16:9",
        max_file_size_mb=256000,
        max_duration_seconds=43200,
        recommended_fps=30,
        audio_codec="aac",
        video_codec="h264"
    ),
    PlatformPreset.INSTAGRAM: PlatformSpecs(
        name="Instagram Reels",
        max_resolution=(1080, 1920),
        recommended_resolution=(1080, 1920),
        aspect_ratio="9:16",
        max_file_size_mb=100,
        max_duration_seconds=90,
        recommended_fps=30,
        audio_codec="aac",
        video_codec="h264"
    ),
    PlatformPreset.TWITTER: PlatformSpecs(
        name="Twitter/X",
        max_resolution=(1280, 720),
        recommended_resolution=(1280, 720),
        aspect_ratio="16:9",
        max_file_size_mb=512,
        max_duration_seconds=140,
        recommended_fps=30,
        audio_codec="aac",
        video_codec="h264"
    ),
    PlatformPreset.GENERIC: PlatformSpecs(
        name="Generic",
        max_resolution=(1920, 1080),
        recommended_resolution=(1080, 1920),
        aspect_ratio="any",
        max_file_size_mb=0,
        max_duration_seconds=0,
        recommended_fps=30,
        audio_codec="aac",
        video_codec="h264"
    ),
}


class FFmpegService(BaseService):
    """
    Service for optimized FFmpeg video processing.
    
    Features:
    - Hardware acceleration support
    - Platform-optimized encoding
    - Batch processing
    - Progress tracking
    - Smart preset selection
    """
    
    def __init__(self, config_service: Optional[Any] = None):
        super().__init__(config_service=config_service)
        self.ffmpeg_path: str = "ffmpeg"
        self.ffprobe_path: str = "ffprobe"
        self.use_hwaccel: bool = True
        self.detected_gpu: Optional[str] = None
        self.available_encoders: set[str] = set()
        self.initialized: bool = False
        
    async def initialize(self):
        """Initialize service and detect hardware capabilities."""
        self.detected_gpu, self.available_encoders = await asyncio.gather(
            self._detect_gpu(),
            self._detect_available_encoders(),
        )
        if self.detected_gpu:
            logger.info(f"Detected GPU: {self.detected_gpu}")
        self.initialized = True

    async def _detect_available_encoders(self) -> set[str]:
        """Return encoder names provided by the effective FFmpeg binary."""
        try:
            result = await self._run_command([self.ffmpeg_path, "-hide_banner", "-encoders"], capture_output=True)
            if result.returncode != 0:
                return set()
            output = result.stdout.decode("utf-8", errors="ignore")
            return {encoder.value for encoder in VideoEncoder if encoder.value in output}
        except (FileNotFoundError, OSError):
            return set()
        
    async def _detect_gpu(self) -> Optional[str]:
        """Detect available GPU hardware acceleration."""
        try:
            # Check for NVIDIA
            result = await self._run_command(
                ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                capture_output=True
            )
            if result.returncode == 0:
                return "nvidia"
        except FileNotFoundError:
            pass
        
        try:
            # Check for AMD (Linux)
            result = await self._run_command(
                ["lspci"],
                capture_output=True
            )
            if result.returncode == 0 and b"AMD" in result.stdout:
                return "amd"
        except FileNotFoundError:
            pass
        
        try:
            # Check for Intel (Linux)
            result = await self._run_command(
                ["lspci"],
                capture_output=True
            )
            if result.returncode == 0 and b"Intel" in result.stdout and b"Graphics" in result.stdout:
                return "intel"
        except FileNotFoundError:
            pass
        
        return None
    
    async def _run_command(
        self,
        cmd: List[str],
        capture_output: bool = False
    ) -> subprocess.CompletedProcess:
        """Run an FFmpeg command."""
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE if capture_output else None,
            stderr=asyncio.subprocess.PIPE if capture_output else None
        )
        
        stdout, stderr = await process.communicate()
        
        return subprocess.CompletedProcess(
            cmd,
            returncode=process.returncode,
            stdout=stdout,
            stderr=stderr
        )
    
    async def _run_ffmpeg_with_progress(
        self,
        cmd: List[str],
        duration_seconds: float,
        progress_callback: Optional[Callable[[float], Any]] = None
    ) -> bool:
        """Run FFmpeg with progress tracking."""
        # Add progress output
        cmd = cmd + [
            "-progress", "pipe:1",
            "-nostats"
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        current_time = 0.0
        
        while True:
            line = await process.stdout.readline()
            if not line:
                break
            
            line = line.decode("utf-8").strip()
            
            if line.startswith("out_time_ms="):
                try:
                    time_ms = int(line.split("=")[1])
                    current_time = time_ms / 1000000.0
                    
                    if duration_seconds > 0:
                        progress = min(100, (current_time / duration_seconds) * 100)
                        
                        if progress_callback:
                            if asyncio.iscoroutinefunction(progress_callback):
                                await progress_callback(progress)
                            else:
                                progress_callback(progress)
                                
                except (ValueError, IndexError):
                    pass
        
        await process.wait()
        return process.returncode == 0
    
    def get_optimal_encoder(self) -> VideoEncoder:
        """Get the best available encoder based on hardware."""
        if not self.use_hwaccel:
            return VideoEncoder.H264_CPU
        
        if self.detected_gpu == "nvidia" and VideoEncoder.NVIDIA_H264.value in self.available_encoders:
            return VideoEncoder.NVIDIA_H264
        elif self.detected_gpu == "amd" and VideoEncoder.AMD_H264.value in self.available_encoders:
            return VideoEncoder.AMD_H264
        elif self.detected_gpu == "intel" and VideoEncoder.INTEL_H264.value in self.available_encoders:
            return VideoEncoder.INTEL_H264
        
        return VideoEncoder.H264_CPU
    
    def get_encoding_settings(
        self,
        platform: PlatformPreset = PlatformPreset.GENERIC,
        quality: str = "balanced"  # fast, balanced, quality
    ) -> EncodingSettings:
        """Get optimized encoding settings for a platform."""
        specs = PLATFORM_SPECS[platform]
        encoder = self.get_optimal_encoder()
        
        settings = EncodingSettings(
            video_encoder=encoder,
            target_width=specs.recommended_resolution[0],
            target_height=specs.recommended_resolution[1],
            fps=specs.recommended_fps,
        )
        
        # Apply quality preset
        if quality == "fast":
            settings.preset = "fast"
            settings.crf = 28
            settings.nvenc_preset = "p1"
            settings.video_bitrate = "5M"
        elif quality == "quality":
            settings.preset = "slow"
            settings.crf = 18
            settings.nvenc_preset = "p7"
            settings.video_bitrate = "12M"
        else:  # balanced
            settings.preset = "medium"
            settings.crf = 23
            settings.nvenc_preset = "p5"
            settings.video_bitrate = "8M"
        
        # Set hardware decode
        if encoder == VideoEncoder.NVIDIA_H264:
            settings.hwaccel_decode = "cuda"
        elif encoder == VideoEncoder.INTEL_H264:
            settings.hwaccel_decode = "qsv"
        
        return settings
    
    def build_ffmpeg_command(
        self,
        input_path: str,
        output_path: str,
        settings: EncodingSettings,
        extra_inputs: Optional[List[str]] = None
    ) -> List[str]:
        """Build an FFmpeg command with the given settings."""
        cmd = [self.ffmpeg_path, "-y"]  # Overwrite output
        
        # Hardware decode
        if settings.hwaccel_decode:
            cmd.extend(["-hwaccel", settings.hwaccel_decode])
        
        # Input
        cmd.extend(["-i", input_path])
        
        # Extra inputs (for complex filters)
        if extra_inputs:
            for extra in extra_inputs:
                cmd.extend(["-i", extra])
        
        # Video codec settings
        cmd.extend(["-c:v", settings.video_encoder.value])
        
        # Encoder-specific settings
        if settings.video_encoder in [VideoEncoder.NVIDIA_H264, VideoEncoder.NVIDIA_H265]:
            cmd.extend([
                "-preset", settings.nvenc_preset,
                "-cq", str(settings.nvenc_cq),
                "-rc-lookahead", str(settings.nvenc_rc_lookahead),
                "-b:v", settings.video_bitrate,
                "-maxrate", f"{int(settings.video_bitrate[:-1]) * 2}M",
                "-bufsize", settings.video_bitrate,
            ])
        else:
            # CPU encoding
            if settings.crf is not None:
                cmd.extend(["-crf", str(settings.crf)])
            cmd.extend([
                "-preset", settings.preset,
                "-b:v", settings.video_bitrate,
            ])
        
        # GOP size
        cmd.extend(["-g", str(settings.gop_size)])
        
        # Pixel format
        cmd.extend(["-pix_fmt", settings.pixel_format])
        
        # Profile and level
        if settings.profile:
            cmd.extend(["-profile:v", settings.profile])
        if settings.level:
            cmd.extend(["-level", settings.level])
        
        # Scaling
        if settings.target_width and settings.target_height:
            scale_filter = f"scale={settings.target_width}:{settings.target_height}:flags={settings.scale_algorithm}"
            cmd.extend(["-vf", scale_filter])
        
        # Audio codec
        cmd.extend([
            "-c:a", settings.audio_encoder.value,
            "-b:a", settings.audio_bitrate,
        ])
        
        # FPS
        cmd.extend(["-r", str(settings.fps)])
        
        # Output
        cmd.append(output_path)
        
        return cmd
    
    async def transcode_video(
        self,
        input_path: str,
        output_path: str,
        settings: Optional[EncodingSettings] = None,
        progress_callback: Optional[Callable[[float], Any]] = None
    ) -> bool:
        """
        Transcode a video with optimized settings.
        
        Args:
            input_path: Input video path
            output_path: Output video path
            settings: Encoding settings (auto if None)
            progress_callback: Progress callback (0-100)
            
        Returns:
            True if successful
        """
        if settings is None:
            settings = self.get_encoding_settings()
        
        # Get input duration for progress tracking
        duration = await self.get_video_duration(input_path)
        
        cmd = self.build_ffmpeg_command(input_path, output_path, settings)
        
        logger.info(f"Transcoding: {input_path} -> {output_path}")
        
        return await self._run_ffmpeg_with_progress(cmd, duration, progress_callback)
    
    async def optimize_for_platform(
        self,
        input_path: str,
        output_path: str,
        platform: PlatformPreset,
        quality: str = "balanced",
        progress_callback: Optional[Callable[[float], Any]] = None
    ) -> bool:
        """
        Optimize a video for a specific platform.
        
        Args:
            input_path: Input video path
            output_path: Output video path
            platform: Target platform preset
            quality: Quality preset (fast, balanced, quality)
            progress_callback: Progress callback
            
        Returns:
            True if successful
        """
        settings = self.get_encoding_settings(platform, quality)
        return await self.transcode_video(input_path, output_path, settings, progress_callback)
    
    async def batch_transcode(
        self,
        files: List[Tuple[str, str]],
        settings: Optional[EncodingSettings] = None,
        max_concurrent: int = 2
    ) -> Dict[str, bool]:
        """
        Transcode multiple videos concurrently.
        
        Args:
            files: List of (input_path, output_path) tuples
            settings: Encoding settings
            max_concurrent: Maximum concurrent transcodes
            
        Returns:
            Dictionary of output_path -> success
        """
        semaphore = asyncio.Semaphore(max_concurrent)
        results = {}
        
        async def transcode_one(input_path: str, output_path: str):
            async with semaphore:
                success = await self.transcode_video(input_path, output_path, settings)
                results[output_path] = success
        
        await asyncio.gather(*[
            transcode_one(inp, out) for inp, out in files
        ])
        
        return results
    
    async def get_video_info(self, video_path: str) -> Dict[str, Any]:
        """Get detailed video information using ffprobe."""
        cmd = [
            self.ffprobe_path,
            "-v", "error",
            "-show_format",
            "-show_streams",
            "-of", "json",
            video_path
        ]
        
        result = await self._run_command(cmd, capture_output=True)
        
        if result.returncode != 0:
            logger.error(f"ffprobe failed: {result.stderr.decode()}")
            return {}
        
        try:
            return json.loads(result.stdout.decode())
        except json.JSONDecodeError:
            return {}
    
    async def get_video_duration(self, video_path: str) -> float:
        """Get video duration in seconds."""
        info = await self.get_video_info(video_path)
        
        # Try format duration first
        duration_str = info.get("format", {}).get("duration")
        if duration_str:
            try:
                return float(duration_str)
            except ValueError:
                pass
        
        # Try video stream duration
        for stream in info.get("streams", []):
            if stream.get("codec_type") == "video":
                duration_str = stream.get("duration")
                if duration_str:
                    try:
                        return float(duration_str)
                    except ValueError:
                        pass
                
                # Try nb_frames and fps
                nb_frames = stream.get("nb_frames")
                fps_str = stream.get("r_frame_rate", "")
                if nb_frames and fps_str:
                    try:
                        num, den = map(int, fps_str.split("/"))
                        fps = num / den if den != 0 else 30
                        return int(nb_frames) / fps
                    except (ValueError, ZeroDivisionError):
                        pass
        
        return 0.0
    
    async def extract_frame(
        self,
        video_path: str,
        output_path: str,
        timestamp: float = 0.0
    ) -> bool:
        """Extract a frame at the specified timestamp."""
        cmd = [
            self.ffmpeg_path,
            "-ss", str(timestamp),
            "-i", video_path,
            "-vframes", "1",
            "-q:v", "2",
            output_path
        ]
        
        result = await self._run_command(cmd, capture_output=True)
        return result.returncode == 0
    
    async def concatenate_videos(
        self,
        video_paths: List[str],
        output_path: str,
        settings: Optional[EncodingSettings] = None
    ) -> bool:
        """Concatenate multiple videos into one."""
        if len(video_paths) == 0:
            return False
        
        if len(video_paths) == 1:
            # Just copy the single video
            import shutil
            shutil.copy(video_paths[0], output_path)
            return True
        
        # Create concat list file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            for path in video_paths:
                # Escape single quotes in path
                escaped = path.replace("'", "'\\''")
                f.write(f"file '{escaped}'\n")
            list_file = f.name
        
        try:
            if settings is None:
                settings = self.get_encoding_settings()
            
            cmd = [
                self.ffmpeg_path,
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", list_file,
                "-c:v", settings.video_encoder.value,
                "-preset", settings.preset,
                "-crf", str(settings.crf) if settings.crf else "23",
                "-c:a", settings.audio_encoder.value,
                "-b:a", settings.audio_bitrate,
                output_path
            ]
            
            result = await self._run_command(cmd, capture_output=True)
            return result.returncode == 0
            
        finally:
            os.unlink(list_file)
    
    async def add_text_overlay(
        self,
        input_path: str,
        output_path: str,
        text: str,
        x: int = 10,
        y: int = 10,
        font_size: int = 24,
        font_color: str = "white",
        box: bool = True,
        box_color: str = "black@0.5"
    ) -> bool:
        """Add text overlay to video."""
        # Escape special characters for drawtext
        escaped_text = text.replace("'", "\\'")
        
        drawtext = f"drawtext=text='{escaped_text}':x={x}:y={y}:fontsize={font_size}:fontcolor={font_color}"
        
        if box:
            drawtext += f":box=1:boxcolor={box_color}"
        
        cmd = [
            self.ffmpeg_path,
            "-y",
            "-i", input_path,
            "-vf", drawtext,
            "-c:a", "copy",
            output_path
        ]
        
        result = await self._run_command(cmd, capture_output=True)
        return result.returncode == 0
