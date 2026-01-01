import logging
from typing import Any, Dict, Optional
from backend.utils.websocket_manager import manager

logger = logging.getLogger("backend.base_service")

class BaseService:
    def __init__(self, config_service=None):
        """
        Initialize BaseService with optional ConfigService dependency injection.
        
        Args:
            config_service: Optional ConfigService instance. If not provided,
                          a new instance will be created to maintain backward compatibility.
        """
        if config_service is not None:
            self.config_service = config_service
        else:
            # Lazy import to avoid circular dependency (fallback for backward compatibility)
            from backend.services.config_service import ConfigService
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
