import json
from typing import List, Dict, Any
from backend.services.base_service import BaseService
from backend.api.models.music import MusicTrack, AudioConfig
from backend.utils.runtime import app_root

class MusicService(BaseService):
    def __init__(self):
        super().__init__()
        self.background_audios_path = app_root() / "utils" / "background_audios.json"

    async def list_available_music(self) -> List[MusicTrack]:
        if not self.background_audios_path.exists():
            return []
        
        try:
            with open(self.background_audios_path, "r") as f:
                raw = json.load(f)
        except Exception:
            return []
            
        music = []
        for key, data in raw.items():
            if key == "__comment":
                continue
            if isinstance(data, list) and len(data) >= 3:
                music.append(MusicTrack(
                    id=key,
                    name=key.replace("-", " ").title(),
                    url=data[0],
                    filename=data[1],
                    citation=data[2]
                ))
        return music

    async def get_audio_config(self) -> AudioConfig:
        config_data = await self.get_config("background")
        return AudioConfig(
            background_audio=config_data.get("background_audio", "lofi"),
            background_audio_volume=config_data.get("background_audio_volume", 0.15)
        )

    async def update_audio_config(self, config: AudioConfig) -> Dict[str, Any]:
        return await self.update_config("settings.background", config.dict())

    async def list_music_sources(self) -> List[str]:
        return ["youtube", "local"]
