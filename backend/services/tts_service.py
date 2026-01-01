import asyncio
from typing import List, Optional, Dict, Any
from backend.services.base_service import BaseService
from backend.api.models.tts import Voice, VoiceProgress
from piper_voice_manager import PiperVoiceManager

class TTSService(BaseService):
    def __init__(self, config_service: Optional[Any] = None):
        super().__init__(config_service=config_service)
        self.voice_manager = PiperVoiceManager()

    async def list_voices(self, language: str = "", quality: str = "") -> List[Voice]:
        voices_raw = self.voice_manager.get_available_voices(language, quality)
        return [
            Voice(
                id=v["id"],
                display_name=v.get("display_name", v["id"]),
                language=v.get("language", "unknown"),
                quality=v.get("quality", "medium"),
                installed=v.get("installed", False),
                size_mb=v.get("size_mb"),
                file_path=v.get("install_path"),
                dataset=v.get("dataset"),
                license=v.get("license")
            )
            for v in voices_raw
        ]

    async def get_installed_voices(self) -> List[Voice]:
        voices_raw = self.voice_manager.get_installed_voices()
        return [
            Voice(
                id=v["id"],
                display_name=v.get("display_name", v["id"]),
                language=v.get("language", "unknown"),
                quality=v.get("quality", "medium"),
                installed=True,
                size_mb=0, # Already installed
                file_path=v.get("onnx_path"),
                dataset=v.get("dataset")
            )
            for v in voices_raw
        ]

    async def get_voice_details(self, voice_id: str) -> Optional[Voice]:
        voices = await self.list_voices()
        for v in voices:
            if v.id == voice_id:
                return v
        return None

    async def download_voice(self, voice_id: str):
        await self.emit_event("voice:download:started", {"voice_id": voice_id}, channel="progress")
        
        def progress_callback(current, total):
            progress = (current / total) * 100 if total > 0 else 0
            # We can't use async emit_event here easily as it's a sync callback
            # But the PiperVoiceManager runs this in a thread if we use download_voice_async
            # Actually, we'll wrap it ourselves.
            asyncio.run_coroutine_threadsafe(
                self.emit_event("voice:download:progress", {
                    "voice_id": voice_id,
                    "progress": progress,
                    "current_bytes": current,
                    "total_bytes": total,
                    "status": "downloading"
                }, channel="progress"),
                asyncio.get_event_loop()
            )

        try:
            loop = asyncio.get_event_loop()
            success = await loop.run_in_executor(None, self.voice_manager.download_voice, voice_id, progress_callback)
            
            if success:
                self.voice_manager._scan_installed_voices() # Refresh
                voice = await self.get_voice_details(voice_id)
                await self.emit_event("voice:download:completed", {
                    "voice_id": voice_id,
                    "success": True,
                    "installed_path": voice.file_path if voice else None
                }, channel="progress")
            else:
                await self.emit_event("voice:download:completed", {
                    "voice_id": voice_id,
                    "success": False,
                    "message": "Download failed"
                }, channel="progress")
        except Exception as e:
            await self.emit_event("voice:download:completed", {
                "voice_id": voice_id,
                "success": False,
                "message": str(e)
            }, channel="progress")

    async def delete_voice(self, voice_id: str) -> bool:
        loop = asyncio.get_event_loop()
        success = await loop.run_in_executor(None, self.voice_manager.delete_voice, voice_id)
        return success

    async def preview_voice(self, voice_id: str, text: str) -> Optional[str]:
        # Get voice details to find the model path
        voice = await self.get_voice_details(voice_id)
        if not voice or not voice.installed:
            return None
        
        from piper_tts import PiperTTS
        from backend.utils.runtime import app_root
        
        output_dir = app_root() / "backend" / "static" / "previews"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / f"preview_{voice_id}.mp3"
        
        config = {
            "piper_model": voice.file_path,
            "piper_executable": "piper"
        }
        
        tts = PiperTTS(config)
        loop = asyncio.get_event_loop()
        success = await loop.run_in_executor(None, tts.generate_audio, text, str(output_file))
        
        if success:
            # Return URL to the preview
            return f"/static/previews/preview_{voice_id}.mp3"
        return None

    async def refresh_manifest(self) -> bool:
        loop = asyncio.get_event_loop()
        success = await loop.run_in_executor(None, self.voice_manager.fetch_manifest)
        if success:
            await self.emit_event("voice:manifest:updated", {
                "timestamp": self.voice_manager.voices_manifest.get("last_updated"),
                "voice_count": len(self.voice_manager.voices_manifest.get("voices", {}))
            })
        return success
