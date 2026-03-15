import argparse
import datetime
import logging
import os
from pathlib import Path
from typing import List, Optional, Sequence, Tuple
import subprocess
import sys
import importlib.util
import time

import toml

# ------------------------------------------------------------
# PIL Compatibility Patch for Pillow 10.0.0+
# moviepy 1.0.3 uses PIL.Image.ANTIALIAS which was removed in Pillow 10.0.0
# This patch adds ANTIALIAS as an alias for Resampling.LANCZOS
# ------------------------------------------------------------
try:
    from PIL import Image
    if not hasattr(Image, 'ANTIALIAS'):
        Image.ANTIALIAS = Image.Resampling.LANCZOS
except ImportError:
    pass


# Import for video generation
try:
    from main import run_many
except ImportError as e:
    # Fallback if main.py is not available
    def run_many(count):
        logger.warning("main.py not available for video generation: %s", str(e))
        return

try:
    from moviepy.editor import (
        AudioClip,
        ColorClip,
        VideoFileClip,
        concatenate_videoclips,
    )
except Exception as import_error:
    raise SystemExit(
        f"Failed to import moviepy. Please install dependencies (e.g., pip install moviepy). Error: {import_error}"
    )


# ------------------------------------------------------------
# Logging setup
# ------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="[%(levelname)s] %(message)s",
)
logger = logging.getLogger("compilations")


# ------------------------------------------------------------
# Config helpers
# ------------------------------------------------------------
def load_config(config_path: Path) -> dict:
    if not config_path.exists():
        raise SystemExit(f"Config file not found: {config_path}")
    try:
        return toml.load(config_path)
    except Exception as error:
        raise SystemExit(f"Failed to read config: {error}")


def get_cfg(d: dict, path: Sequence[str], default=None):
    cur = d
    for key in path:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


# ------------------------------------------------------------
# Filesystem helpers
# ------------------------------------------------------------
def coerce_list(value, default_list):
    """Return a list from TOML value that may be a proper list or a stringified list."""
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        # Try to parse python-like list string: "['mp4','mov']" or "[]"
        try:
            import ast
            parsed = ast.literal_eval(value)
            if isinstance(parsed, list):
                return parsed
        except Exception:
            # Try to split by comma as a fallback: "mp4, mov, mkv"
            stripped = value.strip().strip("[]")
            if stripped:
                parts = [p.strip().strip("'\"") for p in stripped.split(",") if p.strip()]
                if parts:
                    return parts
    return list(default_list)
def ensure_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def is_video_file(path: Path, allowed_exts: Sequence[str]) -> bool:
    return path.suffix.lower().lstrip(".") in {ext.lower().lstrip(".") for ext in allowed_exts}


def discover_videos(source_dir: Path, exts: Sequence[str]) -> List[Path]:
    if not source_dir.exists():
        logger.warning("Source directory does not exist: %s", source_dir)
        return []
    files: List[Path] = []
    try:
        for p in source_dir.rglob("*"):
            if p.is_file() and is_video_file(p, exts):
                files.append(p)
    except Exception as e:
        logger.error("Failed while scanning %s: %s", source_dir, e)
    files.sort(key=lambda p: p.stat().st_mtime)
    return files


def discover_new_videos(source_dir: Path, exts: Sequence[str], since_timestamp: float) -> List[Path]:
    """Discover videos modified after a specific timestamp."""
    all_videos = discover_videos(source_dir, exts)
    new_videos = []
    for video_path in all_videos:
        try:
            mtime = video_path.stat().st_mtime
            if mtime > since_timestamp:
                new_videos.append(video_path)
        except OSError as e:
            logger.warning("Failed to get modification time for %s: %s", video_path, e)

    logger.info("Found %d newly generated videos (modified after %s)",
                len(new_videos), datetime.datetime.fromtimestamp(since_timestamp).strftime("%H:%M:%S"))
    return new_videos


def resolve_paths(base_dir: Path, paths: Sequence[str]) -> List[Path]:
    resolved: List[Path] = []
    for item in paths:
        p = Path(item)
        if not p.is_absolute():
            p = (base_dir / p).resolve()
        resolved.append(p)
    return resolved


# ------------------------------------------------------------
# Video helpers
# ------------------------------------------------------------
def make_silent_audio(duration: float, samplerate: int = 44100) -> AudioClip:
    def make_frame(t):
        return [0.0]

    # moviepy's AudioClip expects make_frame to return a list/np.array per channel
    return AudioClip(make_frame, duration=duration).set_fps(samplerate)


def letterbox_clip(clip: VideoFileClip, target_w: int, target_h: int, bg_color=(0, 0, 0)):
    src_w, src_h = clip.size
    scale = min(target_w / src_w, target_h / src_h)
    new_w = int(round(src_w * scale))
    new_h = int(round(src_h * scale))

    resized = clip.resize(newsize=(new_w, new_h))
    # pad to target size, centered
    padded = resized.on_color(
        size=(target_w, target_h),
        color=bg_color,
        pos=("center", "center"),
    )
    return padded


def build_pause_clip(width: int, height: int, duration: float, fps: int) -> ColorClip:
    pause = ColorClip(size=(width, height), color=(0, 0, 0), duration=duration)
    pause = pause.set_fps(fps)
    # add silent audio so concat keeps audio stream consistent
    pause = pause.set_audio(make_silent_audio(duration))
    return pause


# ------------------------------------------------------------
# Assembly pipeline
# ------------------------------------------------------------
def assemble_compilation(
    intro_path: Optional[Path],
    content_paths: Sequence[Path],
    output_path: Path,
    temp_dir: Path,
    *,
    width: int,
    height: int,
    fps: int,
    pause_seconds: float,
    use_crf: bool,
    crf: int,
    bitrate: str,
    audio_bitrate: str,
    preset: str,
    video_codec: str,
    extra_ffmpeg_params: Optional[List[str]] = None,
) -> None:
    start_time = datetime.datetime.now()

    def emit_progress(**fields):
        parts = ["[COMP_PROGRESS]"] + [f"{k}={v}" for k, v in fields.items()]
        sys.stdout.write(" ".join(parts) + "\n")
        sys.stdout.flush()
    clips = []

    def load_and_standardize(path: Path) -> Optional[VideoFileClip]:
        try:
            # Load video once with audio
            c = VideoFileClip(str(path), audio=True)
            c = c.set_fps(fps)
            c = letterbox_clip(c, width, height)

            # If audio=True and audio loading fails, the VideoFileClip constructor 
            # will raise an exception and the function returns None (not a clip 
            # without audio). If you want a clip without audio, you must handle 
            # the exception and construct a clip with audio=None instead.
            return c
        except Exception as e:
            logger.error("Failed to load clip %s: %s", path, e)
            return None

    total_units = len(content_paths)
    if intro_path and intro_path.exists():
        # count intro as one unit for progress
        total_units += 1
    emit_progress(phase="start", total_clips=total_units)

    # Intro first, if present
    if intro_path and intro_path.exists():
        logger.info("Using intro: %s", intro_path)
        intro_clip = load_and_standardize(intro_path)
        if intro_clip is not None:
            clips.append(intro_clip)
            if pause_seconds > 0:
                clips.append(build_pause_clip(width, height, pause_seconds, fps))
            emit_progress(phase="added", type="intro", processed=1, total=total_units)
        else:
            logger.warning("Intro could not be loaded and will be skipped: %s", intro_path)
    elif intro_path:
        logger.warning("Intro path not found, skipping: %s", intro_path)

    # Content clips
    processed = 1 if intro_path and intro_path.exists() else 0
    for idx, path in enumerate(content_paths, start=1):
        logger.info("Adding clip %d/%d: %s", idx, len(content_paths), path)
        c = load_and_standardize(path)
        if c is None:
            logger.warning("Skipping unreadable clip: %s", path)
            continue
        clips.append(c)
        if pause_seconds > 0 and idx < len(content_paths):
            clips.append(build_pause_clip(width, height, pause_seconds, fps))
        processed += 1
        emit_progress(phase="added", type="content", processed=processed, total=total_units, file=str(path))
        
        # Periodically force garbage collection to free up memory
        if len(clips) % 5 == 0:  # Every 5 clips
            import gc
            gc.collect()

    if not clips:
        raise SystemExit("No clips to concatenate. Aborting.")

    ensure_directory(output_path.parent)
    ensure_directory(temp_dir)

    logger.info("Concatenating %d items...", len(clips))
    emit_progress(phase="concat")
    
    # Use faster concatenation method and optimize memory usage
    # Precompute durations to avoid recalculating during concatenation
    for i, clip in enumerate(clips):
        # Ensure each clip has proper audio (create silent if missing)
        if clip.audio is None:
            silent_audio = make_silent_audio(clip.duration)
            clips[i] = clip.set_audio(silent_audio)
    
    # Use the faster concatenate_videoclips method with memory optimization
    logger.info("Starting video concatenation with %d clips...", len(clips))
    final = concatenate_videoclips(clips, method="chain", padding_frames=2)  # Use 'chain' instead of 'compose' for better performance
    
    # Close individual clips to free memory after concatenation
    for clip in clips:
        try:
            if hasattr(clip, 'close'):
                clip.close()
        except (IOError, OSError):
            # Log the error at debug level but continue processing
            logger.debug("Error occurred while closing clip, continuing...", exc_info=True)
            pass  # Ignore errors when closing clips
    
    # Force garbage collection
    import gc
    gc.collect()
    
    logger.info("Video concatenation completed.")

    # Create a timestamped name if output path is a directory
    if output_path.is_dir():
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = output_path / f"compiled_{ts}.mp4"

    logger.info("Writing output to: %s", output_path)
    emit_progress(phase="write_start", output=str(output_path))

    # Use optimized thread count and settings for better performance
    optimal_threads = min(os.cpu_count() or 4, 8)  # Cap at 8 threads to avoid overhead
    
    write_kwargs = dict(
        codec=video_codec,
        audio_codec="aac",
        preset=preset,
        temp_audiofile=str(temp_dir / "temp-audio.m4a"),
        remove_temp=True,
        threads=optimal_threads,
        verbose=False,  # Reduce logging for better performance
        logger=None,    # Disable logger for faster processing
    )

    ff_params = list(extra_ffmpeg_params or [])
    # Ensure portable pixel format for playback compatibility
    if "-pix_fmt" not in ff_params:
        ff_params += ["-pix_fmt", "yuv420p"]

    if video_codec == "libx264":
        if use_crf:
            ff_params += ["-crf", str(crf)]
            write_kwargs["bitrate"] = None
        else:
            write_kwargs["bitrate"] = bitrate
            write_kwargs["audio_bitrate"] = audio_bitrate
    else:
        # Hardware encoders use different rate control params
        if use_crf:
            # Try to map CRF to constant quality for HW encoders
            # NVENC/AMF/QSV support -cq (NVENC) or -global_quality (QSV) in some builds
            if video_codec == "h264_nvenc":
                ff_params += ["-cq", str(crf), "-rc", "vbr"]
            elif video_codec == "h264_qsv":
                ff_params += ["-global_quality", str(crf), "-look_ahead", "1"]
            elif video_codec == "h264_amf":
                ff_params += ["-rc", "vbr", "-qp_i", str(crf), "-qp_p", str(crf), "-qp_b", str(crf)]
            write_kwargs["bitrate"] = None
        else:
            write_kwargs["bitrate"] = bitrate
            write_kwargs["audio_bitrate"] = audio_bitrate

    if ff_params:
        write_kwargs["ffmpeg_params"] = ff_params

    # Add timeout handling for the video writing process on Windows
    try:
        import threading
        import time
        from queue import Queue, Empty
        
        result_queue = Queue()
        
        def write_video():
            try:
                final.write_videofile(str(output_path), fps=fps, **write_kwargs)
                result_queue.put(('success', None))
            except Exception as e:
                result_queue.put(('error', e))
        
        # Start the video writing in a separate thread
        write_thread = threading.Thread(target=write_video)
        # Remove daemon=True to ensure proper cleanup of resources
        write_thread.start()
        
        # Wait for completion with timeout (e.g., 2 hours)
        timeout_seconds = 7200  # 2 hours
        try:
            result, error = result_queue.get(timeout=timeout_seconds)
            if result == 'error':
                raise error
        except Empty:
            logger.error(f"Video writing timed out after {timeout_seconds} seconds")
            # Try to interrupt the process (though this might not work reliably)
            raise TimeoutError(f"Video writing timed out after {timeout_seconds} seconds")
        finally:
            # Ensure thread completes before continuing
            write_thread.join(timeout=0.1)  # Give a little extra time for cleanup
        
    except TimeoutError as e:
        logger.error(f"Compilation timed out: {e}")
        raise SystemExit(f"Compilation timed out: {e}")
    except Exception as e:
        logger.error(f"Error during video compilation: {e}")
        raise SystemExit(f"Compilation failed: {e}")

    elapsed = (datetime.datetime.now() - start_time).total_seconds()
    emit_progress(phase="completed", output=str(output_path), seconds=int(elapsed))


def build_ffmpeg_fast_command(
    inputs: List[Path],
    *,
    intro: Optional[Path],
    width: int,
    height: int,
    pause_seconds: float,
    fps: int,
    output_path: Path,
    video_codec: str,
    audio_bitrate: str,
    preset: str,
    use_crf: bool,
    crf: int,
    bitrate: str,
    decode_hw: str,
    nvenc_preset: str,
    nvenc_cq: int,
    nvenc_rc_lookahead: int,
    nvenc_b_frames: int,
    gop: int,
) -> List[str]:
    """
    Build an ffmpeg command that:
    - Uses hwaccel if requested (cuda)
    - Uses CPU-based scaling and filtering for better compatibility
    - Interleaves video/audio inputs for concat
    """

    cmd: List[str] = ["ffmpeg", "-y", "-hide_banner", "-nostdin"]

    # Hardware acceleration flags (decoding only)
    if decode_hw and decode_hw.lower() in ("cuda", "auto"):
        hw = "cuda" if decode_hw.lower() == "cuda" else "auto"
        cmd += ["-hwaccel", hw]
        # Remove hwaccel_output_format to avoid format conversion issues

    # Build list of input files (intro first)
    input_paths: List[Path] = []
    if intro and intro.exists():
        input_paths.append(intro)
    input_paths.extend(inputs)

    for p in input_paths:
        cmd += ["-i", str(p)]

    filter_chains: List[str] = []
    map_v_labels: List[str] = []
    map_a_labels: List[str] = []

    # For each input, produce a video stream label and audio stream label
    for i in range(len(input_paths)):
        v_in = f"[{i}:v]"
        a_in = f"[{i}:a]"
        v_out = f"[v{i}]"
        a_out = f"[a{i}]"

        # Use CPU-based scaling and padding for better compatibility
        # This avoids the hardware/software format conversion issues
        # setsar=1:1 fixes SAR mismatch issues with concat filter
        scale_part = (
            f"{v_in} scale=w={width}:h={height}:force_original_aspect_ratio=decrease"
            f",pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black,setsar=1:1,fps={fps} {v_out}"
        )
        filter_chains.append(scale_part)

        # Ensure audio stream exists and is converted to a consistent format
        audio_part = f"{a_in} aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo {a_out}"
        filter_chains.append(audio_part)

        map_v_labels.append(v_out)
        map_a_labels.append(a_out)

    # Build pause (black) segments (video + silent audio) if pause_seconds > 0 and we need pauses
    pause_v_labels: List[str] = []
    pause_a_labels: List[str] = []
    if pause_seconds > 0 and len(input_paths) > 1:
        # We'll create (n-1) pauses
        for j in range(len(input_paths) - 1):
            pv = f"[pv{j}]"
            pa = f"[pa{j}]"
            # color is CPU-side; set fps to target fps and ensure SAR=1:1
            filter_chains.append(f"color=size={width}x{height}:color=black:duration={pause_seconds},setsar=1:1,fps={fps} {pv}")
            # silent audio for pause: stereo @ 44100, trimmed to pause duration
            filter_chains.append(f"anullsrc=r=44100:cl=stereo,atrim=duration={pause_seconds} {pa}")
            pause_v_labels.append(pv)
            pause_a_labels.append(pa)

    # Interleave video/audio sequence for concat: [v0][a0][pv0][pa0][v1][a1]...
    interleaved_inputs: List[str] = []
    for idx in range(len(map_v_labels)):
        interleaved_inputs.append(map_v_labels[idx])
        interleaved_inputs.append(map_a_labels[idx])
        # insert pause after each clip except the last
        if idx < len(map_v_labels) - 1 and pause_v_labels:
            interleaved_inputs.append(pause_v_labels[idx])
            interleaved_inputs.append(pause_a_labels[idx])

    n_segments = len(interleaved_inputs) // 2  # each segment is a pair (video,audio)

    # concat expects the inputs as interleaved labels
    concat_input_sequence = "".join(interleaved_inputs)
    filter_chains.append(f"{concat_input_sequence} concat=n={n_segments}:v=1:a=1 [vout][aout]")

    # Combine filter chain lines with semicolons
    filter_complex = ";".join(filter_chains)

    cmd += ["-filter_complex", filter_complex, "-map", "[vout]", "-map", "[aout]"]

    # Encoder settings (video) - OPTIMIZED
    cmd += ["-c:v", video_codec]
    if video_codec == "h264_nvenc":
        # NVENC-specific flags with optimized settings for faster encoding
        cmd += [
            "-preset", nvenc_preset, 
            "-g", str(gop), 
            "-bf", str(nvenc_b_frames), 
            "-pix_fmt", "yuv420p",
            "-b_ref_mode", "middle"  # Use B-frame as reference
        ]
        if use_crf:
            # Constant-quality style for nvenc
            cmd += [
                "-cq", str(nvenc_cq), 
                "-rc-lookahead", str(nvenc_rc_lookahead), 
                "-rc", "vbr",
                "-multipass", "fullres"  # Use full resolution multipass for better quality/speed balance
            ]
        else:
            cmd += ["-b:v", bitrate]
    elif video_codec == "h264_qsv":  # Intel Quick Sync
        # Intel QSV optimized settings
        cmd += [
            "-preset", "faster",  # Use faster preset for QSV
            "-g", str(gop),
            "-pix_fmt", "yuv420p",
            "-look_ahead", "1",  # Enable lookahead for better rate control
            "-async_depth", "1"   # Reduce latency
        ]
        if use_crf:
            cmd += ["-global_quality", str(crf)]
        else:
            cmd += ["-b:v", bitrate]
    elif video_codec == "h264_amf":  # AMD AMF
        # AMD AMF optimized settings
        cmd += [
            "-preset", "balanced",  # Use balanced preset for AMF
            "-g", str(gop),
            "-pix_fmt", "yuv420p",
            "-usage", "transcoding"  # Optimize for transcoding
        ]
        if use_crf:
            cmd += [
                "-qp_i", str(crf), 
                "-qp_p", str(crf), 
                "-qp_b", str(crf)
            ]
        else:
            cmd += ["-b:v", bitrate]
    else:
        # libx264 / generic with optimized settings
        cmd += [
            "-preset", "faster",  # Faster preset
            "-tune", "fastdecode",  # Optimize for fast decode
            "-pix_fmt", "yuv420p", 
            "-g", str(gop),
            "-x264-params", "no-psy=1"  # Reduce encoding complexity
        ]
        if use_crf:
            cmd += ["-crf", str(crf)]
        else:
            cmd += ["-b:v", bitrate]

    # Audio encoder with optimized settings
    cmd += [
        "-c:a", "aac", 
        "-b:a", audio_bitrate, 
        "-movflags", "+faststart",  # Enable fast start for streaming
        "-strict", "experimental",  # Allow experimental features for better compression
        str(output_path)
    ]

    return cmd



def assemble_compilation_fast(
    intro_path: Optional[Path],
    content_paths: Sequence[Path],
    output_path: Path,
    *,
    width: int,
    height: int,
    fps: int,
    pause_seconds: float,
    video_codec: str,
    audio_bitrate: str,
    preset: str,
    use_crf: bool,
    crf: int,
    bitrate: str,
    decode_hw: str,
    nvenc_preset: str,
    nvenc_cq: int,
    nvenc_rc_lookahead: int,
    nvenc_b_frames: int,
    gop: int,
) -> None:
    ensure_directory(output_path.parent)
    # Build command
    cmd = build_ffmpeg_fast_command(
        inputs=list(content_paths),
        intro=intro_path,
        width=width,
        height=height,
        pause_seconds=pause_seconds,
        fps=fps,
        output_path=output_path,
        video_codec=video_codec,
        audio_bitrate=audio_bitrate,
        preset=preset,
        use_crf=use_crf,
        crf=crf,
        bitrate=bitrate,
        decode_hw=decode_hw,
        nvenc_preset=nvenc_preset,
        nvenc_cq=nvenc_cq,
        nvenc_rc_lookahead=nvenc_rc_lookahead,
        nvenc_b_frames=nvenc_b_frames,
        gop=gop,
    )
    logger.info("FFmpeg fast command: %s", " ".join(cmd))
    sys.stdout.write("[COMP_PROGRESS] phase=write_start output=" + str(output_path) + "\n")
    sys.stdout.flush()
    
    # Use subprocess with timeout to prevent hanging
    try:
        # Stream ffmpeg output live so the GUI can show progress
        proc = subprocess.Popen(
            cmd, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.STDOUT, 
            text=True, 
            bufsize=1, 
            universal_newlines=True
        )
        
        import threading
        import queue
        import time
        
        def read_output(queue_obj, process):
            """Read output from process in a separate thread"""
            try:
                for line in iter(process.stdout.readline, ''):
                    if line:  # Only put non-empty lines
                        queue_obj.put(line)
                queue_obj.put(None)  # Signal end of output
            except Exception as e:
                logger.error(f"Error reading output: {e}")
                queue_obj.put(None)  # Signal end on error too
        
        # Start thread to read output
        output_queue = queue.Queue()
        reader_thread = threading.Thread(target=read_output, args=(output_queue, proc))
        reader_thread.daemon = True
        reader_thread.start()
        
        # Read output with timeout handling
        timeout_seconds = 7200  # 2 hour timeout - adjust as needed for long compilations
        start_time = time.time()
        
        lines_without_progress = 0  # Track lines without progress updates
        
        while True:
            try:
                # Wait for output with timeout
                line = output_queue.get(timeout=30)  # 30 second timeout for each line
                if line is None:  # End of output
                    break
                
                sys.stdout.write(line)
                sys.stdout.flush()
                start_time = time.time()  # Reset timeout counter
                lines_without_progress = 0  # Reset progress counter
                
            except queue.Empty:
                # Check if process is still running
                return_code = proc.poll()
                if return_code is not None:
                    logger.info(f"FFmpeg process completed with return code: {return_code}")
                    break
                    
                # Check for timeout
                elapsed_time = time.time() - start_time
                if elapsed_time > timeout_seconds:
                    logger.error(f"Compilation timed out after {timeout_seconds} seconds. Terminating FFmpeg process.")
                    proc.terminate()
                    try:
                        proc.wait(timeout=10)  # Wait up to 10 seconds for graceful termination
                    except subprocess.TimeoutExpired:
                        logger.warning("Process did not terminate gracefully, forcing...")
                        proc.kill()  # Force kill if it doesn't terminate
                        proc.wait()
                    raise SystemExit(f"Compilation timed out after {timeout_seconds} seconds")
                
                # Log progress every few minutes if no output received
                if elapsed_time % 300 < 30:  # Log every 5 minutes
                    logger.info(f"Compilation in progress, {elapsed_time//60:.0f} minutes elapsed...")
        
        # Wait for the process to complete if it hasn't already
        if proc.poll() is None:  # Process still running
            try:
                proc.wait(timeout=60)  # Wait up to 60 seconds for completion
            except subprocess.TimeoutExpired:
                logger.warning("Process not responding, attempting to terminate...")
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    logger.error("Process did not respond to terminate, killing...")
                    proc.kill()
                    proc.wait()
        
        # Get the return code
        ret = proc.returncode
        if ret != 0:
            raise SystemExit(f"ffmpeg failed with code {ret}")
        
    except KeyboardInterrupt:
        logger.info("Compilation interrupted by user")
        if 'proc' in locals():
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        raise SystemExit("Compilation interrupted by user")
    except Exception as e:
        logger.error(f"Error during compilation: {e}")
        if 'proc' in locals():
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            except (OSError, AttributeError):
                # Handle cases where process might have already terminated
                # or doesn't have terminate method
                pass
        raise SystemExit(f"Compilation failed: {e}")


# ------------------------------------------------------------
# Video generation helper
# ------------------------------------------------------------
def generate_videos(count: int, results_dir: Path, config_path: Path) -> bool:
    """Generate videos using the main video creation process.

    Returns True if videos were successfully generated, False otherwise."""
    if count <= 0:
        logger.warning("Invalid video count: %d, skipping generation", count)
        return False

    logger.info("Generating %d videos using times_to_run setting...", count)

    # Count existing videos before generation to compare
    ext_list = ["mp4", "mov", "mkv"]
    videos_before = len(list(results_dir.rglob("*.mp4"))) if results_dir.exists() else 0
    sys.stdout.write("[COMP_PROGRESS] phase=video_gen_start\n")
    sys.stdout.flush()

    try:
        generation_started = time.time()

        # Load the config
        config = load_config(config_path)

        # Temporarily modify times_to_run in the config to generate the desired count
        original_times_to_run = config.get("settings", {}).get("times_to_run", 1)
        if "settings" not in config:
            config["settings"] = {}
        config["settings"]["times_to_run"] = count

        # Save the modified config temporarily
        temp_config_path = config_path.with_suffix('.temp.toml')
        with open(temp_config_path, 'w') as f:
            toml.dump(config, f)

        # Import the necessary modules to use settings
        try:
            from utils import settings
            # Reload settings with the modified config
            settings.config = config
        except ImportError:
            logger.warning("Could not import settings module, trying alternate approach")

        try:
            # Call run_many directly with the count
            sys.stdout.write("[COMP_PROGRESS] phase=video_gen_running\n")
            sys.stdout.flush()

            run_many(count)

            # Restore original config
            config["settings"]["times_to_run"] = original_times_to_run
            with open(temp_config_path, 'w') as f:
                toml.dump(config, f)

            # Check if videos were actually created
            videos_after = len(list(results_dir.rglob("*.mp4"))) if results_dir.exists() else 0
            generation_time = time.time() - generation_started

            if videos_after > videos_before:
                # Videos were successfully created
                new_videos_created = videos_after - videos_before
                logger.info("Video generation completed successfully - %d new video(s) created in %.1f seconds",
                           new_videos_created, generation_time)
                sys.stdout.write("[COMP_PROGRESS] phase=video_gen_complete\n")
                sys.stdout.flush()
                return True
            else:
                # No new videos were created
                logger.error("Video generation completed but no new videos were found")
                sys.stdout.write(f"[COMP_PROGRESS] phase=video_gen_failed error=No new videos created\n")
                sys.stdout.flush()
                return False

        except Exception as e:
            logger.error(f"Video generation failed: {e}")
            sys.stdout.write(f"[COMP_PROGRESS] phase=video_gen_failed error={str(e)}\n")
            sys.stdout.flush()
            return False

        finally:
            # Clean up temp config file
            if temp_config_path.exists():
                temp_config_path.unlink()

    except Exception as e:
        error_msg = f"Video generation setup failed: {e}"
        logger.error(error_msg)
        sys.stdout.write(f"[COMP_PROGRESS] phase=video_gen_failed error={str(e)}\n")
        sys.stdout.flush()
        return False


# ------------------------------------------------------------
# Main
# ------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Generate a compilation from results videos")
    parser.add_argument("--config", default="config.toml", help="Path to config.toml")
    parser.add_argument("--source", default=None, help="Override source_dir")
    parser.add_argument("--output-dir", default=None, help="Override output_dir")
    parser.add_argument("--intro", default=None, help="Override intro path")
    parser.add_argument("--pause", type=float, default=None, help="Override pause_seconds")
    parser.add_argument("--max-clips", type=int, default=None, help="Override max_clips")
    parser.add_argument("--fps", type=int, default=None, help="Override target_fps")
    parser.add_argument("--use-crf", type=int, choices=[0, 1], default=None, help="Override use_crf (1/0)")
    parser.add_argument("--crf", type=int, default=None, help="Override CRF value")
    parser.add_argument("--bitrate", default=None, help="Override bitrate when use_crf=0")
    parser.add_argument("--selected-files", default=None, help="Comma-separated list of files to use (overrides config)")
    parser.add_argument("--selected-files-file", default=None, help="Path to a text file with one file path per line (overrides config)")
    parser.add_argument(
        "--respect-chronological",
        type=int,
        choices=[0, 1],
        default=None,
        help="Override respect_chronological (1/0)",
    )
    parser.add_argument(
        "--generate-videos",
        type=int,
        choices=[0, 1],
        default=None,
        help="Generate videos using main.py before creating compilation (1/0). Default checks config.",
    )
    parser.add_argument(
        "--generate-count",
        type=int,
        default=None,
        help="Number of videos to generate if --generate-videos is enabled",
    )

    args = parser.parse_args()

    cfg = load_config(Path(args.config))
    comp = cfg.get("compilations", {})

    # Read base settings
    source_dir = Path(args.source or comp.get("source_dir", "results")).resolve()
    output_dir = Path(args.output_dir or comp.get("output_dir", "compilations")).resolve()
    temp_dir = Path(comp.get("temp_dir", "compilations/temp")).resolve()
    video_exts = coerce_list(comp.get("video_extensions", ["mp4", "mov", "mkv"]), ["mp4", "mov", "mkv"]) or ["mp4"]

    selection_mode = comp.get("selection_mode", "manual").lower()
    selected_files_cfg: List[str] = coerce_list(comp.get("selected_files", []), []) or []
    target_w = int(comp.get("target_width", 1080))
    target_h = int(comp.get("target_height", 1920))
    fps = int(args.fps or comp.get("target_fps", 30))
    pause_seconds = float(args.pause if args.pause is not None else comp.get("pause_seconds", 0.2))
    max_clips = int(args.max_clips if args.max_clips is not None else comp.get("max_clips", 0))

    respect_chronological = comp.get("respect_chronological", True)
    if args.respect_chronological is not None:
        respect_chronological = bool(args.respect_chronological)

    # Intro resolution standardization will be applied if present
    intro_custom = comp.get("intro_custom_path", "") or ""
    intro_default = comp.get("intro_default_path", "assets/intro/default_intro.mp4")
    intro_override = args.intro
    intro_path: Optional[Path] = None
    if intro_override:
        intro_path = Path(intro_override).resolve()
    elif intro_custom:
        intro_path = Path(intro_custom).resolve()
    else:
        intro_path = Path(intro_default).resolve()

    # Encoding
    use_crf = bool(comp.get("use_crf", True)) if args.use_crf is None else bool(args.use_crf)
    crf = int(args.crf if args.crf is not None else comp.get("crf", 18))
    bitrate = str(args.bitrate if args.bitrate is not None else comp.get("bitrate", "8M"))
    audio_bitrate = str(comp.get("audio_bitrate", "192k"))
    preset = str(comp.get("preset", "medium"))

    # GPU encoder selection: prefer [compilations].compilation_encoder, fallback to [settings.gpu].encoder
    encoder_pref = (comp.get("compilation_encoder") or get_cfg(cfg, ["settings", "gpu", "encoder"], "cpu") or "cpu").lower()
    # Map to ffmpeg video codec
    if encoder_pref in ("nvidia", "nvenc", "cuda"):
        video_codec = "h264_nvenc"
        extra_params = ["-preset", "p4"]  # p1 fastest - p7 slowest (quality); p4 ~ medium
    elif encoder_pref in ("amd", "amf"):
        video_codec = "h264_amf"
        extra_params = ["-quality", "balanced"]
    elif encoder_pref in ("intel", "qsv"):
        video_codec = "h264_qsv"
        extra_params = []
    else:
        video_codec = "libx264"
        extra_params = []

    # Selected files from CLI override (comma-separated)
    if args.selected_files_file:
        try:
            path = Path(args.selected_files_file)
            if path.exists():
                lines = path.read_text(encoding="utf-8").splitlines()
                selected_files_cfg = [s for s in lines if s.strip()]
        except Exception:
            pass
    elif args.selected_files:
        selected_files_cfg = [s for s in args.selected_files.split(",") if s.strip()]

    # Check if we should generate videos first
    generate_videos_flag = args.generate_videos if args.generate_videos is not None else comp.get("generate_videos_before_compilation", False)
    generate_count = args.generate_count if args.generate_count is not None else comp.get("video_generation_count", cfg.get("settings", {}).get("times_to_run", 5))

    # Track timestamp before generation to filter newly generated videos
    generation_start_time = time.time()

    if generate_videos_flag:
        logger.info("Video generation enabled, running before compilation...")
        try:
            generation_success = generate_videos(generate_count, source_dir, Path(args.config))
            if not generation_success:
                logger.error("Video generation failed - no videos were created. Compilation will not proceed.")
                sys.stdout.write("[COMP_PROGRESS] phase=video_gen_aborted error=No videos created - cannot proceed with compilation\n")
                sys.stdout.flush()
                raise SystemExit("Video generation failed - no videos were created")
        except Exception as e:
            logger.error(f"Video generation error: {e}")
            sys.stdout.write(f"[COMP_PROGRESS] phase=video_gen_aborted error={str(e)}\n")
            sys.stdout.flush()
            raise SystemExit(f"Video generation failed: {e}")
        logger.info("Video generation completed successfully. Filtering newly generated videos...")

    # Wait a moment to ensure files are written and accessible
    time.sleep(1)  # Brief delay to allow file system to update

    # Resolve candidate clips
    if selection_mode == "manual" and selected_files_cfg:
        all_paths = resolve_paths(source_dir, selected_files_cfg)
        # Filter only existing and with allowed extensions
        content_paths = [p for p in all_paths if p.exists() and is_video_file(p, video_exts)]
        if respect_chronological:
            content_paths.sort(key=lambda p: p.stat().st_mtime)
    else:
        # If videos were just generated, only use newly generated videos
        if generate_videos_flag:
            content_paths = discover_new_videos(source_dir, video_exts, generation_start_time)
        else:
            content_paths = discover_videos(source_dir, video_exts)

    # When using newly generated videos, ensure chronological sorting
    if respect_chronological or generate_videos_flag:
        content_paths.sort(key=lambda p: p.stat().st_mtime)

    if max_clips and max_clips > 0:
        content_paths = content_paths[:max_clips]

    # Preflight: emit counts and apply a safety hard-cap to avoid enormous filter graphs by accident
    try:
        sys.stdout.write(f"[COMP_PROGRESS] phase=preflight selected={len(content_paths)}\n")
        sys.stdout.flush()
    except Exception:
        pass

    hard_cap = int(comp.get("hard_cap", 0))
    if hard_cap and len(content_paths) > hard_cap:
        content_paths = content_paths[:hard_cap]
        try:
            sys.stdout.write(f"[COMP_PROGRESS] phase=preflight_cap applied={hard_cap}\n")
            sys.stdout.flush()
        except Exception:
            pass

    if not content_paths:
        logger.error("No content videos found. Source: %s", source_dir)
        raise SystemExit(1)

    # Output path is a directory; file name created with timestamp
    # Determine fast path usage
    fast_ffmpeg = bool(comp.get("fast_ffmpeg", True))
    decode_hw = str(comp.get("decode_hw", "cuda"))
    nvenc_preset_cfg = str(comp.get("nvenc_preset", "p3"))
    nvenc_cq = int(comp.get("nvenc_cq", 19))
    nvenc_rc_lookahead = int(comp.get("nvenc_rc_lookahead", 8))
    nvenc_b_frames = int(comp.get("nvenc_b_frames", 2))
    gop = int(comp.get("gop", 60))

    if fast_ffmpeg:
        # Build destination filename inside output_dir
        ensure_directory(output_dir)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = output_dir / f"compiled_{ts}.mp4"
        assemble_compilation_fast(
            intro_path=intro_path,
            content_paths=content_paths,
            output_path=output_file,
            width=target_w,
            height=target_h,
            fps=fps,
            pause_seconds=pause_seconds,
            video_codec=video_codec,
            audio_bitrate=audio_bitrate,
            preset=preset,
            use_crf=use_crf,
            crf=crf,
            bitrate=bitrate,
            decode_hw=decode_hw,
            nvenc_preset=nvenc_preset_cfg,
            nvenc_cq=nvenc_cq,
            nvenc_rc_lookahead=nvenc_rc_lookahead,
            nvenc_b_frames=nvenc_b_frames,
            gop=gop,
        )
        return

    assemble_compilation(
        intro_path=intro_path,
        content_paths=content_paths,
        output_path=output_dir,
        temp_dir=temp_dir,
        width=target_w,
        height=target_h,
        fps=fps,
        pause_seconds=pause_seconds,
        use_crf=use_crf,
        crf=crf,
        bitrate=bitrate,
        audio_bitrate=audio_bitrate,
        preset=preset,
        video_codec=video_codec,
        extra_ffmpeg_params=extra_params,
    )


if __name__ == "__main__":
    main()
