import logging
from typing import List, Dict, Any, Optional
from backend.services.base_service import BaseService

logger = logging.getLogger("backend.subreddit_service")


class SubredditConfigError(Exception):
    pass


class SubredditService(BaseService):
    def __init__(self, config_service: Optional[Any] = None):
        super().__init__(config_service=config_service)

    async def list_favorites(self) -> List[str]:
        try:
            reddit_config = await self.get_config("reddit")
            if not isinstance(reddit_config, dict):
                logger.warning("Reddit config is not a dictionary, using defaults")
                return ["AmItheAsshole", "AskReddit", "unpopularopinion"]
            
            favorites = reddit_config.get("favorites", [])
            if not isinstance(favorites, list):
                logger.warning("Favorites is not a list, using defaults")
                return ["AmItheAsshole", "AskReddit", "unpopularopinion"]
            
            if not favorites:
                return ["AmItheAsshole", "AskReddit", "unpopularopinion"]
            return favorites
        except ConnectionError as e:
            logger.error(f"Network error while fetching favorites: {e}")
            raise SubredditConfigError(f"Failed to fetch favorites due to network error: {e}") from e
        except KeyError as e:
            logger.error(f"Missing required config key: {e}")
            raise SubredditConfigError(f"Missing required configuration key: {e}") from e
        except Exception as e:
            logger.error(f"Unexpected error while listing favorites: {e}")
            raise SubredditConfigError(f"Failed to list favorites: {e}") from e

    async def add_favorite(self, name: str) -> List[str]:
        if not name or not isinstance(name, str):
            logger.error(f"Invalid subreddit name provided: {name}")
            raise ValueError("Subreddit name must be a non-empty string")
        
        try:
            favorites = await self.list_favorites()
            if name not in favorites:
                favorites.append(name)
                await self.update_config("reddit", {"favorites": favorites})
            return favorites
        except SubredditConfigError:
            raise
        except ConnectionError as e:
            logger.error(f"Network error while adding favorite '{name}': {e}")
            raise SubredditConfigError(f"Failed to add favorite due to network error: {e}") from e
        except Exception as e:
            logger.error(f"Unexpected error while adding favorite '{name}': {e}")
            raise SubredditConfigError(f"Failed to add favorite '{name}': {e}") from e

    async def remove_favorite(self, name: str) -> List[str]:
        if not name or not isinstance(name, str):
            logger.error(f"Invalid subreddit name provided: {name}")
            raise ValueError("Subreddit name must be a non-empty string")
        
        try:
            favorites = await self.list_favorites()
            if name in favorites:
                favorites.remove(name)
                await self.update_config("reddit", {"favorites": favorites})
            return favorites
        except SubredditConfigError:
            raise
        except ConnectionError as e:
            logger.error(f"Network error while removing favorite '{name}': {e}")
            raise SubredditConfigError(f"Failed to remove favorite due to network error: {e}") from e
        except Exception as e:
            logger.error(f"Unexpected error while removing favorite '{name}': {e}")
            raise SubredditConfigError(f"Failed to remove favorite '{name}': {e}") from e

    async def search_subreddits(self, query: str) -> List[Dict[str, Any]]:
        if not query or not isinstance(query, str):
            logger.error(f"Invalid search query provided: {query}")
            raise ValueError("Search query must be a non-empty string")
        
        try:
            return [
                {"name": "AmItheAsshole", "description": "A place to determine if you are the asshole"},
                {"name": "AskReddit", "description": "Ask and answer questions"},
                {"name": "unpopularopinion", "description": "Share your unpopular opinions"}
            ]
        except Exception as e:
            logger.error(f"Unexpected error while searching subreddits with query '{query}': {e}")
            raise SubredditConfigError(f"Failed to search subreddits: {e}") from e

    async def get_trending(self) -> List[str]:
        try:
            return ["AmItheAsshole", "AskReddit", "unpopularopinion", "NoStupidQuestions", "explainlikeimfive"]
        except Exception as e:
            logger.error(f"Unexpected error while getting trending subreddits: {e}")
            raise SubredditConfigError(f"Failed to get trending subreddits: {e}") from e
