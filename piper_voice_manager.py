"""
Piper Voice Manager

Provides a simple voice manifest browser and installer for Piper TTS models.
Designed to be used by the Tkinter GUI. Network access is optional; if the
remote manifest cannot be fetched, the manager falls back to a minimal
built-in list so the UI remains functional.

This module exposes:
- PiperVoiceManager: handles manifest refresh, install/delete/preview helpers
- VoiceInfo: light-weight data carrier for a model/voice

All long-running work (network/file IO) should be executed from a worker
thread by the caller. The manager supports progress callbacks that are safe
for use from those worker threads.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import urllib.request
import urllib.error
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

# Types
ProgressCb = Callable[[str, int, Optional[int]], None]
StatusCb = Callable[[str, str], None]


@dataclass
class VoiceInfo:
    """Represents a Piper voice/model entry in the manifest."""
    id: str                 # e.g., "en_US-amy-medium"
    language: str           # e.g., "English (US)"
    quality: str            # e.g., "medium" | "low" | "high"
    display_name: str       # e.g., "Amy (US)"
    size_bytes: int         # approximate size of onnx + json
    onnx_url: str           # downloadable URL to the .onnx
    json_url: Optional[str] # downloadable URL to the .onnx.json (if needed by CLI)
    sample_url: Optional[str] = None  # downloadable preview clip

    def to_row(self, installed: bool) -> Tuple[str, str, str, str, str]:
        size_mb = f"{max(self.size_bytes, 0) / (1024*1024):.1f} MB" if self.size_bytes else "?"
        return (
            self.display_name,
            self.language,
            self.quality,
            size_mb,
            "Installed" if installed else "Not Installed",
        )


class PiperVoiceManager:
    """Manages manifest and installation of Piper voices.

    Parameters
    - models_dir: directory where models are stored
    - piper_executable: path/name for the Piper binary (used for diagnostics)
    """

    DEFAULT_RECOMMENDED = "en_US-amy-medium"

    def __init__(self, models_dir: Path, piper_executable: str = "piper") -> None:
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.piper_executable = piper_executable or "piper"
        self._manifest: Dict[str, VoiceInfo] = {}
        self._manifest_lock = threading.Lock()

    # ---------------- Manifest ----------------
    def refresh_manifest(self) -> None:
        """Fetch manifest from remote if possible; otherwise fall back to built-in list."""
        voices: Dict[str, VoiceInfo] = {}
        # Attempt remote manifest (best effort, safe failures)
        try:
            # Known community location; keep best-effort to avoid hard failing without internet
            remote = (
                "https://huggingface.co/datasets/rhasspy/piper-voices/"  # dataset repo
                "resolve/main/voices.json?download=true"
            )
            with urllib.request.urlopen(remote, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                # Expect structure similar to {"voices": {"en/en_US-amy-medium": {...}}}
                # We normalize a small subset for the GUI if layout differs.
                for key, meta in (data.get("voices") or {}).items():
                    # Build URLs if present; otherwise skip
                    name = meta.get("name") or key.split("/")[-1]
                    lang = meta.get("language", "") or meta.get("language_code", "")
                    quality = meta.get("quality", "")
                    size = int(meta.get("size_bytes", 0) or 0)
                    files = meta.get("files", {}) or {}
                    onnx = files.get("onnx") or files.get("model") or meta.get("onnx")
                    jfile = files.get("json") or files.get("onnx_json") or meta.get("json")
                    sample = meta.get("sample") or files.get("sample") or None
                    if not onnx:
                        continue
                    # Some manifests provide relative paths; try to resolve sensibly
                    if onnx.startswith("http"):
                        onnx_url = onnx
                    else:
                        onnx_url = (
                            "https://huggingface.co/rhasspy/piper-voices/resolve/main/" + onnx.lstrip("/")
                        )
                    json_url = None
                    if jfile:
                        if jfile.startswith("http"):
                            json_url = jfile
                        else:
                            json_url = (
                                "https://huggingface.co/rhasspy/piper-voices/resolve/main/" + jfile.lstrip("/")
                            )
                    voice_id = name
                    display_name = meta.get("display_name") or name.replace("_", " ")
                    language_display = meta.get("language_display") or lang or "Unknown"
                    voices[voice_id] = VoiceInfo(
                        id=voice_id,
                        language=language_display,
                        quality=quality or "",
                        display_name=display_name,
                        size_bytes=size,
                        onnx_url=onnx_url,
                        json_url=json_url,
                        sample_url=sample,
                    )
        except Exception:
            # Ignore network errors and fall back
            pass

        # Merge with fallback subset to ensure at least a few known-good voices are present
        fallback = self._fallback_manifest()
        if not voices:
            voices = fallback
        else:
            for k, v in fallback.items():
                if k not in voices:
                    voices[k] = v

        with self._manifest_lock:
            self._manifest = voices

    def _fallback_manifest(self) -> Dict[str, VoiceInfo]:
        base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
        # We include a small curated subset known to work well
        subset: List[VoiceInfo] = [
            VoiceInfo(
                id="en_US-amy-medium",
                language="English (US)",
                quality="medium",
                display_name="Amy (US)",
                size_bytes=48 * 1024 * 1024,
                onnx_url=base + "en/en_US-amy-medium.onnx",
                json_url=base + "en/en_US-amy-medium.onnx.json",
                sample_url=None,
            ),
            VoiceInfo(
                id="en_GB-alba-medium",
                language="English (UK)",
                quality="medium",
                display_name="Alba (UK)",
                size_bytes=45 * 1024 * 1024,
                onnx_url=base + "en/en_GB-alba-medium.onnx",
                json_url=base + "en/en_GB-alba-medium.onnx.json",
                sample_url=str((Path(__file__).resolve().parent / "piper" / "models" / "en_GB" / "alba" / "medium" / "samples" / "speaker_0.mp3")),
            ),
            VoiceInfo(
                id="en_US-joe-medium",
                language="English (US)",
                quality="medium",
                display_name="Joe (US)",
                size_bytes=46 * 1024 * 1024,
                onnx_url=base + "en/en_US-joe-medium.onnx",
                json_url=base + "en/en_US-joe-medium.onnx.json",
                sample_url=None,
            ),
        ]
        return {v.id: v for v in subset}

    # ---------------- Query helpers ----------------
    def all_voice_ids(self) -> List[str]:
        with self._manifest_lock:
            return list(self._manifest.keys())

    def get_voice(self, voice_id: str) -> Optional[VoiceInfo]:
        with self._manifest_lock:
            return self._manifest.get(voice_id)

    def iter_voices(self) -> Iterable[VoiceInfo]:
        with self._manifest_lock:
            return list(self._manifest.values())

    # ---------------- Installation state ----------------
    def installed_files_for(self, voice: VoiceInfo) -> Tuple[Path, Optional[Path]]:
        onnx_name = voice.onnx_url.split("/")[-1]
        json_name = voice.json_url.split("/")[-1] if voice.json_url else None
        onnx_path = self.models_dir / onnx_name
        json_path = self.models_dir / json_name if json_name else None
        return onnx_path, json_path

    def is_installed(self, voice_id: str) -> bool:
        voice = self.get_voice(voice_id)
        if not voice:
            return False
        onnx_path, json_path = self.installed_files_for(voice)
        if not onnx_path.exists():
            return False
        # json is optional; if present in manifest then require it too
        if voice.json_url and (not json_path or not json_path.exists()):
            return False
        return True

    def installed_voices(self) -> List[str]:
        return [v.id for v in self.iter_voices() if self.is_installed(v.id)]

    # ---------------- Download/Delete ----------------
    def _download_with_progress(self, url: str, dest: Path, progress: Optional[ProgressCb], voice_id: str) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        bytes_so_far = 0
        total_size = None

        def stream_from(u: str) -> bool:
            nonlocal bytes_so_far, total_size
            try:
                with urllib.request.urlopen(u) as resp, open(tmp, "wb") as out:
                    total_size = int(resp.headers.get("Content-Length") or 0) or None
                    while True:
                        chunk = resp.read(1024 * 64)
                        if not chunk:
                            break
                        out.write(chunk)
                        bytes_so_far += len(chunk)
                        if progress:
                            progress(voice_id, bytes_so_far, total_size)
                return True
            except Exception:
                return False

        # Try primary URL then fallbacks for common hosting variations
        tried = [url]
        ok = stream_from(url)
        if not ok:
            def alt_urls(u: str):
                # Toggle between dataset and repo
                yield u.replace("https://huggingface.co/rhasspy/piper-voices/resolve/main/",
                                 "https://huggingface.co/datasets/rhasspy/piper-voices/resolve/main/")
                yield u.replace("https://huggingface.co/datasets/rhasspy/piper-voices/resolve/main/",
                                 "https://huggingface.co/rhasspy/piper-voices/resolve/main/")
                # Explicit download query
                if "?download=true" not in u:
                    yield u + "?download=true"
                # Raw GitHub fallback
                yield u.replace("https://huggingface.co/rhasspy/piper-voices/resolve/main/",
                                 "https://raw.githubusercontent.com/rhasspy/piper-voices/master/")
                # GitHub releases latest asset name
                from urllib.parse import urlparse
                name = Path(urlparse(u).path).name
                yield "https://github.com/rhasspy/piper-voices/releases/latest/download/" + name
            for alt in alt_urls(url):
                if alt in tried:
                    continue
                tried.append(alt)
                if stream_from(alt):
                    ok = True
                    break
        if ok:
            tmp.replace(dest)
        else:
            # Last resort: clean temp
            if tmp.exists():
                try:
                    tmp.unlink()
                except Exception:
                    pass
            raise Exception("HTTP Error 404: Not Found")

    def download_voice(self, voice_id: str, progress: Optional[ProgressCb] = None) -> Tuple[Path, Optional[Path]]:
        voice = self.get_voice(voice_id)
        if not voice:
            raise ValueError(f"Unknown voice: {voice_id}")
        onnx_path, json_path = self.installed_files_for(voice)
        self._download_with_progress(voice.onnx_url, onnx_path, progress, voice_id)
        if voice.json_url and json_path:
            self._download_with_progress(voice.json_url, json_path, progress, voice_id)
        # Final notify as 100%
        if progress:
            try:
                size = onnx_path.stat().st_size + (json_path.stat().st_size if (json_path and json_path.exists()) else 0)
                progress(voice_id, size, size)
            except Exception:
                progress(voice_id, -1, -1)
        return onnx_path, json_path

    def delete_voice(self, voice_id: str) -> None:
        voice = self.get_voice(voice_id)
        if not voice:
            return
        onnx_path, json_path = self.installed_files_for(voice)
        for p in [onnx_path, json_path]:
            if p and p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass

    # ---------------- Preview helpers ----------------
    def download_sample(self, voice_id: str) -> Optional[Path]:
        """Return or download a preview sample and return the path.
        Uses local packaged sample when available, otherwise downloads.
        """
        voice = self.get_voice(voice_id)
        if not voice or not voice.sample_url:
            return None
        # Local packaged sample path support
        if not voice.sample_url.lower().startswith("http"):
            p = Path(voice.sample_url)
            return p if p.exists() else None
        try:
            ext = ".wav" if voice.sample_url.lower().endswith(".wav") else ".mp3"
            fd, tmp = tempfile.mkstemp(prefix=f"piper_{voice_id}_", suffix=ext)
            os.close(fd)
            dest = Path(tmp)
            self._download_with_progress(voice.sample_url, dest, None, voice_id)
            return dest
        except Exception:
            return None

    # ---------------- Diagnostics ----------------
    def piper_available(self) -> bool:
        exe_str = str(self.piper_executable)
        if " -m piper" in exe_str:
            try:
                import piper as _p  # noqa: F401
                return True
            except Exception:
                return False
        exe = Path(exe_str)
        if exe.is_file() and os.access(str(exe), os.X_OK):
            return True
        from shutil import which
        return which(exe_str) is not None

    # ---------------- Utilities ----------------
    @staticmethod
    def format_size(n: int) -> str:
        try:
            return f"{n/(1024*1024):.1f} MB"
        except Exception:
            return "?"
