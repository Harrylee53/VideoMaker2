from typing import List, Dict, Any, Optional
from backend.services.base_service import BaseService

class SubredditService(BaseService):
    def __init__(self, config_service: Optional[Any] = None):
        super().__init__(config_service=config_service)

    async def list_favorites(self) -> List[str]:
        reddit_config = await self.get_config("reddit")
        # Ensure we return a list, default to some popular ones if empty
        favorites = reddit_config.get("favorites", [])
        if not favorites:
            # Try to get from a default list or just return empty
            return ["AmItheAsshole", "AskReddit", "unpopularopinion"]
        return favorites

    async def add_favorite(self, name: str) -> List[str]:
        favorites = await self.list_favorites()
        if name not in favorites:
            favorites.append(name)
            await self.update_config("reddit", {"favorites": favorites})
        return favorites

    async def remove_favorite(self, name: str) -> List[str]:
        favorites = await self.list_favorites()
        if name in favorites:
            favorites.remove(name)
            await self.update_config("reddit", {"favorites": favorites})
        return favorites

    async def search_subreddits(self, query: str) -> List[Dict[str, Any]]:
        # This would ideally use PRAW to search
        # For parity, we'll return a simple response
        return [
            {"name": "AmItheAsshole", "description": "A place to determine if you are the asshole"},
            {"name": "AskReddit", "description": "Ask and answer questions"},
            {"name": "unpopularopinion", "description": "Share your unpopular opinions"}
        ]

    async def get_trending(self) -> List[str]:
        return ["AmItheAsshole", "AskReddit", "unpopularopinion", "NoStupidQuestions", "explainlikeimfive"]
