import logging
from typing import Any, Dict, Optional
from backend.utils.websocket_manager import manager
from backend.services.config_service import ConfigService

logger = logging.getLogger("backend.base_service")

class BaseService:
    def __init__(self):
        self.config_service = ConfigService()
    
    async def emit_event(self, event_type: str, data: Dict[str, Any], channel: str = "status"):
        """Emit WebSocket event to all connected clients"""
        logger.debug(f"Emitting WebSocket event: type={event_type}, channel={channel}")
        payload = {
            "type": event_type,
            "data": data
        }
        await manager.broadcast(payload, channel)
    
    async def get_config(self, section: Optional[str] = None) -> Dict[str, Any]:
        """Get config section or full config"""
        config = await self.config_service.get_config()
        if section:
            # Handle dot notation if needed, but for now simple section access
            parts = section.split(".")
            cursor = config.get("settings", {})
            for part in parts:
                if isinstance(cursor, dict):
                    cursor = cursor.get(part, {})
                else:
                    return {}
            return cursor
        return config
    
    async def update_config(self, section: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Update config section and persist"""
        return await self.config_service.update_config(section, data)
