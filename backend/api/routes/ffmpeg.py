"""
FFmpeg Optimization API Routes

Provides video encoding and optimization endpoints.
"""

from typing import List, Optional, Callable
from fastapi import APIRouter, HTTPException, BackgroundTasks, Request
from pydantic import BaseModel, Field

from backend.services.ffmpeg_service import (
    FFmpegService, VideoEncoder, PlatformPreset, EncodingSettings,
    PLATFORM_SPECS
)

router = APIRouter(prefix="/ffmpeg", tags=["ffmpeg"])
# Request/Response Models
class TranscodeRequest(BaseModel):
    input_path: str = Field(..., description="Input video path")
    output_path: str = Field(..., description="Output video path")
    platform: Optional[str] = Field(default=None, description="Target platform preset")
    quality: str = Field(default="balanced", description="fast, balanced, or quality")
    encoder: Optional[str] = Field(default=None, description="Override video encoder")


class BatchTranscodeRequest(BaseModel):
    files: List[tuple] = Field(..., description="List of (input_path, output_path) tuples")
    platform: Optional[str] = Field(default=None)
    quality: str = Field(default="balanced")
    max_concurrent: int = Field(default=2, ge=1, le=4)


class OptimizeRequest(BaseModel):
    input_path: str = Field(..., description="Input video path")
    output_path: str = Field(..., description="Output video path")
    platform: str = Field(default="tiktok", description="Target platform")
    quality: str = Field(default="balanced")


class VideoInfoResponse(BaseModel):
    format: dict = Field(default_factory=dict)
    streams: List[dict] = Field(default_factory=list)
    duration: float = Field(default=0.0)
    width: int = Field(default=0)
    height: int = Field(default=0)
    fps: float = Field(default=0.0)
    video_codec: str = Field(default="")
    audio_codec: str = Field(default="")


class PlatformSpecResponse(BaseModel):
    name: str
    max_resolution: tuple
    recommended_resolution: tuple
    aspect_ratio: str
    max_file_size_mb: int
    max_duration_seconds: int
    recommended_fps: int
    video_codec: str
    audio_codec: str


class EncoderInfoResponse(BaseModel):
    encoder: str
    name: str
    hardware_accelerated: bool
    quality_range: str
    speed_range: str


class ConcatenateRequest(BaseModel):
    video_paths: List[str] = Field(..., description="List of video paths to concatenate")
    output_path: str = Field(..., description="Output path for combined video")
    platform: Optional[str] = Field(default=None)


@router.get("/status")
async def get_ffmpeg_status(request: Request):
    """Get FFmpeg service status and detected hardware."""
    service = request.app.state.ffmpeg_service
    if not service.initialized:
        await service.initialize()
    return {
        "detected_gpu": service.detected_gpu,
        "optimal_encoder": service.get_optimal_encoder().value,
        "hardware_acceleration": service.use_hwaccel,
        "available_encoders": sorted(service.available_encoders),
        "platforms": [p.value for p in PlatformPreset],
        "encoders": [e.value for e in VideoEncoder]
    }


@router.get("/platforms", response_model=List[PlatformSpecResponse])
async def list_platforms():
    """List available platform presets with specifications."""
    return [
        PlatformSpecResponse(
            name=spec.name,
            max_resolution=spec.max_resolution,
            recommended_resolution=spec.recommended_resolution,
            aspect_ratio=spec.aspect_ratio,
            max_file_size_mb=spec.max_file_size_mb,
            max_duration_seconds=spec.max_duration_seconds,
            recommended_fps=spec.recommended_fps,
            video_codec=spec.video_codec,
            audio_codec=spec.audio_codec
        )
        for preset, spec in PLATFORM_SPECS.items()
    ]


@router.get("/platforms/{platform_id}", response_model=PlatformSpecResponse)
async def get_platform_spec(platform_id: str):
    """Get specifications for a specific platform."""
    try:
        preset = PlatformPreset(platform_id)
        spec = PLATFORM_SPECS[preset]
        
        return PlatformSpecResponse(
            name=spec.name,
            max_resolution=spec.max_resolution,
            recommended_resolution=spec.recommended_resolution,
            aspect_ratio=spec.aspect_ratio,
            max_file_size_mb=spec.max_file_size_mb,
            max_duration_seconds=spec.max_duration_seconds,
            recommended_fps=spec.recommended_fps,
            video_codec=spec.video_codec,
            audio_codec=spec.audio_codec
        )
    except ValueError:
        raise HTTPException(status_code=404, detail="Platform not found")


@router.get("/encoders", response_model=List[EncoderInfoResponse])
async def list_encoders():
    """List available video encoders with their characteristics."""
    encoder_info = {
        VideoEncoder.H264_CPU: {
            "name": "H.264 (CPU)",
            "hardware": False,
            "quality": "Excellent",
            "speed": "Slow to Medium"
        },
        VideoEncoder.H265_CPU: {
            "name": "H.265/HEVC (CPU)",
            "hardware": False,
            "quality": "Superior",
            "speed": "Very Slow"
        },
        VideoEncoder.NVIDIA_H264: {
            "name": "H.264 (NVIDIA NVENC)",
            "hardware": True,
            "quality": "Good",
            "speed": "Very Fast"
        },
        VideoEncoder.NVIDIA_H265: {
            "name": "H.265/HEVC (NVIDIA NVENC)",
            "hardware": True,
            "quality": "Very Good",
            "speed": "Very Fast"
        },
        VideoEncoder.AMD_H264: {
            "name": "H.264 (AMD VCE)",
            "hardware": True,
            "quality": "Good",
            "speed": "Fast"
        },
        VideoEncoder.INTEL_H264: {
            "name": "H.264 (Intel QSV)",
            "hardware": True,
            "quality": "Good",
            "speed": "Fast"
        },
        VideoEncoder.VP9_CPU: {
            "name": "VP9 (CPU)",
            "hardware": False,
            "quality": "Excellent",
            "speed": "Very Slow"
        },
    }
    
    return [
        EncoderInfoResponse(
            encoder=e.value,
            name=info["name"],
            hardware_accelerated=info["hardware"],
            quality_range=info["quality"],
            speed_range=info["speed"]
        )
        for e, info in encoder_info.items()
    ]


@router.post("/transcode")
async def transcode_video(payload: TranscodeRequest, background_tasks: BackgroundTasks, request: Request):
    """Transcode a video with optimized settings."""
    try:
        # Determine settings based on platform or use defaults
        service = request.app.state.ffmpeg_service
        if payload.platform:
            preset = PlatformPreset(payload.platform)
            settings = service.get_encoding_settings(preset, payload.quality)
        else:
            settings = EncodingSettings()
        
        # Override encoder if specified
        if payload.encoder:
            settings.video_encoder = VideoEncoder(payload.encoder)
        
        # Run transcode in background
        background_tasks.add_task(
            service.transcode_video,
            payload.input_path,
            payload.output_path,
            settings
        )
        
        return {
            "success": True,
            "message": "Transcoding started",
            "input": payload.input_path,
            "output": payload.output_path,
            "settings": {
                "encoder": settings.video_encoder.value,
                "preset": settings.preset,
                "crf": settings.crf
            }
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/optimize")
async def optimize_for_platform(payload: OptimizeRequest, background_tasks: BackgroundTasks, request: Request):
    """Optimize a video for a specific platform."""
    try:
        service = request.app.state.ffmpeg_service
        platform = PlatformPreset(payload.platform)
        
        # Run optimization in background
        background_tasks.add_task(
            service.optimize_for_platform,
            payload.input_path,
            payload.output_path,
            platform,
            payload.quality
        )
        
        spec = PLATFORM_SPECS[platform]
        
        return {
            "success": True,
            "message": f"Optimization for {spec.name} started",
            "input": payload.input_path,
            "output": payload.output_path,
            "target_resolution": spec.recommended_resolution,
            "target_fps": spec.recommended_fps
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/batch-transcode")
async def batch_transcode(payload: BatchTranscodeRequest, request: Request):
    """Transcode multiple videos concurrently."""
    try:
        # Determine settings
        service = request.app.state.ffmpeg_service
        if payload.platform:
            preset = PlatformPreset(payload.platform)
            settings = service.get_encoding_settings(preset, payload.quality)
        else:
            settings = None
        
        # Convert tuples to list of tuples
        files = [(inp, out) for inp, out in payload.files]
        
        # Run batch transcode
        results = await service.batch_transcode(
            files=files,
            settings=settings,
            max_concurrent=payload.max_concurrent
        )
        
        return {
            "success": True,
            "results": results,
            "total": len(files),
            "successful": sum(1 for v in results.values() if v),
            "failed": sum(1 for v in results.values() if not v)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/info/{video_path:path}")
async def get_video_info(video_path: str, request: Request):
    """Get detailed information about a video file."""
    try:
        service = request.app.state.ffmpeg_service
        info = await service.get_video_info(video_path)
        duration = await service.get_video_duration(video_path)
        
        # Extract key information
        video_stream = next(
            (s for s in info.get("streams", []) if s.get("codec_type") == "video"),
            {}
        )
        audio_stream = next(
            (s for s in info.get("streams", []) if s.get("codec_type") == "audio"),
            {}
        )
        
        # Parse FPS
        fps_str = video_stream.get("r_frame_rate", "0/1")
        try:
            num, den = map(int, fps_str.split("/"))
            fps = num / den if den != 0 else 0
        except:
            fps = 0
        
        return VideoInfoResponse(
            format=info.get("format", {}),
            streams=info.get("streams", []),
            duration=duration,
            width=video_stream.get("width", 0),
            height=video_stream.get("height", 0),
            fps=fps,
            video_codec=video_stream.get("codec_name", ""),
            audio_codec=audio_stream.get("codec_name", "")
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading video: {str(e)}")


@router.post("/concatenate")
async def concatenate_videos(payload: ConcatenateRequest, background_tasks: BackgroundTasks, request: Request):
    """Concatenate multiple videos into one."""
    try:
        service = request.app.state.ffmpeg_service
        if payload.platform:
            preset = PlatformPreset(payload.platform)
            settings = service.get_encoding_settings(preset)
        else:
            settings = None
        
        # Run in background
        background_tasks.add_task(
            service.concatenate_videos,
            payload.video_paths,
            payload.output_path,
            settings
        )
        
        return {
            "success": True,
            "message": "Concatenation started",
            "videos": len(payload.video_paths),
            "output": payload.output_path
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/settings/presets/{platform_id}")
async def get_encoding_preset(platform_id: str, request: Request, quality: str = "balanced"):
    """Get the encoding settings for a platform preset."""
    try:
        service = request.app.state.ffmpeg_service
        preset = PlatformPreset(platform_id)
        settings = service.get_encoding_settings(preset, quality)
        
        return {
            "platform": platform_id,
            "quality": quality,
            "encoder": settings.video_encoder.value,
            "video_bitrate": settings.video_bitrate,
            "audio_bitrate": settings.audio_bitrate,
            "fps": settings.fps,
            "crf": settings.crf,
            "preset": settings.preset,
            "hwaccel_decode": settings.hwaccel_decode,
            "target_resolution": [settings.target_width, settings.target_height]
        }
        
    except ValueError:
        raise HTTPException(status_code=404, detail="Platform not found")
