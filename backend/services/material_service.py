"""
Free Material Management Service - Pexels & Pixabay Integration

Provides free access to stock videos and images through:
- Pexels (200 requests/hour free)
- Pixabay (100 requests/minute free)

No credit card required for free tiers.

Note: Requires aiohttp to be installed: pip install aiohttp
"""

import asyncio
import logging
import random
from typing import AsyncGenerator, Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum

try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    aiohttp = None

from backend.services.base_service import BaseService

logger = logging.getLogger("backend.material_service")


class MediaType(Enum):
    VIDEO = "video"
    PHOTO = "photo"


class Source(Enum):
    PEXELS = "pexels"
    PIXABAY = "pixabay"


@dataclass
class MediaItem:
    """Represents a media asset from Pexels or Pixabay."""
    id: str
    source: Source
    media_type: MediaType
    url: str  # Direct download/streaming URL
    preview_url: str  # Thumbnail/preview
    width: int
    height: int
    duration: Optional[int] = None  # For videos (seconds)
    author: str = ""
    author_url: str = ""
    title: str = ""
    tags: List[str] = None
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []
    
    @property
    def is_vertical(self) -> bool:
        """Check if media is portrait orientation (good for TikTok/Reels)."""
        return self.height > self.width
    
    @property
    def aspect_ratio(self) -> float:
        """Calculate aspect ratio."""
        return self.width / self.height if self.height > 0 else 0


class MaterialService(BaseService):
    """
    Service for fetching free stock videos and images.
    
    Features:
    - Pexels integration (200 req/hour free)
    - Pixabay integration (100 req/min free)
    - Automatic failover between services
    - Optimized for vertical video content
    """
    
    PEXELS_API_URL = "https://api.pexels.com/v1"
    PEXELS_VIDEOS_URL = "https://api.pexels.com/videos"
    PIXABAY_API_URL = "https://pixabay.com/api"
    PIXABAY_VIDEOS_URL = "https://pixabay.com/api/videos"
    
    # Default search queries for background videos
    DEFAULT_VIDEO_QUERIES = [
        "nature landscape",
        "city night lights",
        "ocean waves",
        "forest trees",
        "coffee shop",
        "lofi aesthetic",
        "stars sky",
        "rain window",
        "cozy room",
        "abstract background",
        "sunset clouds",
        "snow mountains",
    ]
    
    def __init__(self, config_service: Optional[Any] = None):
        super().__init__(config_service=config_service)
        self.pexels_api_key: Optional[str] = None
        self.pixabay_api_key: Optional[str] = None
        self.session: Optional[Any] = None
        
        if not AIOHTTP_AVAILABLE:
            logger.warning("aiohttp not installed. Material service will not function. Run: pip install aiohttp")
        
    async def _get_session(self) -> Any:
        """Get or create HTTP session."""
        if not AIOHTTP_AVAILABLE:
            raise ImportError("aiohttp is required for material service. Install with: pip install aiohttp")
        
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    def set_api_keys(
        self, 
        pexels_key: Optional[str] = None, 
        pixabay_key: Optional[str] = None
    ) -> None:
        """Set API keys for the services."""
        self.pexels_api_key = pexels_key
        self.pixabay_api_key = pixabay_key
        logger.info("Material service API keys configured")
    
    # ==================== Pexels Methods ====================
    
    async def _search_pexels_photos(
        self, 
        query: str, 
        per_page: int = 20,
        orientation: Optional[str] = None
    ) -> List[MediaItem]:
        """Search photos on Pexels."""
        if not self.pexels_api_key:
            logger.warning("Pexels API key not configured")
            return []
        
        session = await self._get_session()
        
        params = {
            "query": query,
            "per_page": min(per_page, 80),
        }
        
        if orientation:
            params["orientation"] = orientation  # landscape, portrait, square
        
        headers = {"Authorization": self.pexels_api_key}
        
        try:
            async with session.get(
                f"{self.PEXELS_API_URL}/search",
                headers=headers,
                params=params
            ) as response:
                if response.status == 429:
                    logger.warning("Pexels rate limit exceeded")
                    return []
                
                if response.status != 200:
                    logger.error(f"Pexels API error: {response.status}")
                    return []
                
                data = await response.json()
                
                items = []
                for photo in data.get("photos", []):
                    items.append(MediaItem(
                        id=f"pexels_{photo['id']}",
                        source=Source.PEXELS,
                        media_type=MediaType.PHOTO,
                        url=photo["src"]["original"],
                        preview_url=photo["src"]["medium"],
                        width=photo["width"],
                        height=photo["height"],
                        author=photo.get("photographer", ""),
                        author_url=photo.get("photographer_url", ""),
                        title=photo.get("alt", ""),
                    ))
                
                return items
                
        except aiohttp.ClientError as e:
            logger.error(f"Pexels network error: {e}")
            return []
    
    async def _search_pexels_videos(
        self, 
        query: str, 
        per_page: int = 20,
        orientation: Optional[str] = None,
        min_duration: int = 10,
        max_duration: int = 60
    ) -> List[MediaItem]:
        """Search videos on Pexels."""
        if not self.pexels_api_key:
            logger.warning("Pexels API key not configured")
            return []
        
        session = await self._get_session()
        
        params = {
            "query": query,
            "per_page": min(per_page, 80),
        }
        
        if orientation:
            params["orientation"] = orientation
        
        headers = {"Authorization": self.pexels_api_key}
        
        try:
            async with session.get(
                f"{self.PEXELS_VIDEOS_URL}/search",
                headers=headers,
                params=params
            ) as response:
                if response.status == 429:
                    logger.warning("Pexels rate limit exceeded")
                    return []
                
                if response.status != 200:
                    logger.error(f"Pexels videos API error: {response.status}")
                    return []
                
                data = await response.json()
                
                items = []
                for video in data.get("videos", []):
                    duration = video.get("duration", 0)
                    
                    # Filter by duration
                    if duration < min_duration or duration > max_duration:
                        continue
                    
                    # Get best quality video file
                    video_files = video.get("video_files", [])
                    if not video_files:
                        continue
                    
                    # Prefer HD or SD quality
                    best_file = None
                    for vf in video_files:
                        if vf.get("quality") in ["hd", "sd"]:
                            best_file = vf
                            break
                    
                    if not best_file:
                        best_file = video_files[0]
                    
                    items.append(MediaItem(
                        id=f"pexels_video_{video['id']}",
                        source=Source.PEXELS,
                        media_type=MediaType.VIDEO,
                        url=best_file["link"],
                        preview_url=video.get("image", ""),
                        width=best_file.get("width", video["width"]),
                        height=best_file.get("height", video["height"]),
                        duration=duration,
                        author=video.get("user", {}).get("name", ""),
                        author_url=video.get("user", {}).get("url", ""),
                    ))
                
                return items
                
        except aiohttp.ClientError as e:
            logger.error(f"Pexels videos network error: {e}")
            return []
    
    # ==================== Pixabay Methods ====================
    
    async def _search_pixabay_photos(
        self, 
        query: str, 
        per_page: int = 20,
        orientation: Optional[str] = None
    ) -> List[MediaItem]:
        """Search photos on Pixabay."""
        if not self.pixabay_api_key:
            logger.warning("Pixabay API key not configured")
            return []
        
        session = await self._get_session()
        
        params = {
            "key": self.pixabay_api_key,
            "q": query,
            "per_page": min(per_page, 200),
            "image_type": "photo",
            "safesearch": "true",
        }
        
        if orientation:
            params["orientation"] = orientation  # horizontal, vertical
        
        try:
            async with session.get(
                self.PIXABAY_API_URL,
                params=params
            ) as response:
                if response.status == 429:
                    logger.warning("Pixabay rate limit exceeded")
                    return []
                
                if response.status != 200:
                    logger.error(f"Pixabay API error: {response.status}")
                    return []
                
                data = await response.json()
                
                items = []
                for hit in data.get("hits", []):
                    items.append(MediaItem(
                        id=f"pixabay_{hit['id']}",
                        source=Source.PIXABAY,
                        media_type=MediaType.PHOTO,
                        url=hit["largeImageURL"],
                        preview_url=hit["webformatURL"],
                        width=hit["imageWidth"],
                        height=hit["imageHeight"],
                        author=hit.get("user", ""),
                        author_url=f"https://pixabay.com/users/{hit.get('user', '')}",
                        tags=hit.get("tags", "").split(", "),
                    ))
                
                return items
                
        except aiohttp.ClientError as e:
            logger.error(f"Pixabay network error: {e}")
            return []
    
    async def _search_pixabay_videos(
        self, 
        query: str, 
        per_page: int = 20,
        orientation: Optional[str] = None
    ) -> List[MediaItem]:
        """Search videos on Pixabay."""
        if not self.pixabay_api_key:
            logger.warning("Pixabay API key not configured")
            return []
        
        session = await self._get_session()
        
        params = {
            "key": self.pixabay_api_key,
            "q": query,
            "per_page": min(per_page, 200),
            "video_type": "film",
        }
        
        if orientation:
            params["orientation"] = orientation
        
        try:
            async with session.get(
                self.PIXABAY_VIDEOS_URL,
                params=params
            ) as response:
                if response.status == 429:
                    logger.warning("Pixabay rate limit exceeded")
                    return []
                
                if response.status != 200:
                    logger.error(f"Pixabay videos API error: {response.status}")
                    return []
                
                data = await response.json()
                
                items = []
                for hit in data.get("hits", []):
                    # Get best quality video
                    videos = hit.get("videos", {})
                    best_quality = videos.get("large", videos.get("medium", videos.get("small", {})))
                    
                    if not best_quality:
                        continue
                    
                    items.append(MediaItem(
                        id=f"pixabay_video_{hit['id']}",
                        source=Source.PIXABAY,
                        media_type=MediaType.VIDEO,
                        url=best_quality["url"],
                        preview_url=hit.get("videos", {}).get("tiny", {}).get("url", ""),
                        width=best_quality.get("width", 0),
                        height=best_quality.get("height", 0),
                        duration=hit.get("duration", 0),
                        author=hit.get("user", ""),
                        author_url=f"https://pixabay.com/users/{hit.get('user', '')}",
                        tags=hit.get("tags", "").split(", "),
                    ))
                
                return items
                
        except aiohttp.ClientError as e:
            logger.error(f"Pixabay videos network error: {e}")
            return []
    
    # ==================== Public API ====================
    
    async def search_media(
        self,
        query: str,
        media_type: MediaType = MediaType.VIDEO,
        source: Optional[Source] = None,
        per_page: int = 20,
        orientation: Optional[str] = None,
        vertical_only: bool = False
    ) -> List[MediaItem]:
        """
        Search for media across configured sources.
        
        Args:
            query: Search query
            media_type: Type of media to search
            source: Specific source to use (None = all)
            per_page: Results per page
            orientation: Preferred orientation
            vertical_only: Filter for vertical/portrait content
            
        Returns:
            List of media items
        """
        all_items = []
        
        # Determine orientation
        if vertical_only:
            if media_type == MediaType.VIDEO:
                orientation = "portrait"
            else:
                orientation = "vertical"
        
        # Search specific or all sources
        if source == Source.PEXELS or source is None:
            if media_type == MediaType.VIDEO:
                items = await self._search_pexels_videos(query, per_page, orientation)
            else:
                items = await self._search_pexels_photos(query, per_page, orientation)
            all_items.extend(items)
        
        if source == Source.PIXABAY or source is None:
            # Map orientation for Pixabay
            pix_orientation = None
            if orientation == "portrait":
                pix_orientation = "vertical"
            elif orientation == "landscape":
                pix_orientation = "horizontal"
            
            if media_type == MediaType.VIDEO:
                items = await self._search_pixabay_videos(query, per_page, pix_orientation)
            else:
                items = await self._search_pixabay_photos(query, per_page, pix_orientation)
            all_items.extend(items)
        
        # Filter for vertical if requested
        if vertical_only:
            all_items = [item for item in all_items if item.is_vertical]
        
        # Shuffle results for variety
        random.shuffle(all_items)
        
        return all_items[:per_page]
    
    async def get_background_videos(
        self,
        category: Optional[str] = None,
        count: int = 10,
        min_duration: int = 30,
        vertical_only: bool = True
    ) -> List[MediaItem]:
        """
        Get background videos suitable for Reddit videos.
        
        Args:
            category: Optional category (nature, urban, abstract, etc.)
            count: Number of videos to return
            min_duration: Minimum video duration in seconds
            vertical_only: Only return vertical videos
            
        Returns:
            List of suitable background videos
        """
        # Use category or pick random query
        if category:
            query = category
        else:
            query = random.choice(self.DEFAULT_VIDEO_QUERIES)
        
        # Search both sources
        items = await self.search_media(
            query=query,
            media_type=MediaType.VIDEO,
            per_page=count * 2,  # Get extra to filter
            vertical_only=vertical_only
        )
        
        # Filter by minimum duration
        items = [item for item in items if item.duration and item.duration >= min_duration]
        
        return items[:count]
    
    async def download_media(
        self,
        item: MediaItem,
        output_path: str,
        progress_callback: Optional[Any] = None
    ) -> bool:
        """
        Download media to local storage.
        
        Args:
            item: MediaItem to download
            output_path: Where to save the file
            progress_callback: Optional callback for progress updates
            
        Returns:
            True if successful
        """
        session = await self._get_session()
        
        try:
            async with session.get(item.url) as response:
                if response.status != 200:
                    logger.error(f"Download failed: {response.status}")
                    return False
                
                total_size = int(response.headers.get("content-length", 0))
                downloaded = 0
                
                with open(output_path, "wb") as f:
                    async for chunk in response.content.iter_chunked(8192):
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        if progress_callback and total_size > 0:
                            progress = (downloaded / total_size) * 100
                            await progress_callback(progress)
                
                logger.info(f"Downloaded {item.id} to {output_path}")
                return True
                
        except Exception as e:
            logger.error(f"Download error for {item.id}: {e}")
            return False
    
    async def get_attribution(self, item: MediaItem) -> str:
        """Get proper attribution string for the media."""
        if item.source == Source.PEXELS:
            return f"Video by {item.author} from Pexels"
        elif item.source == Source.PIXABAY:
            return f"Video by {item.author} from Pixabay"
        return f"Video from {item.source.value}"
    
    async def close(self):
        """Close the HTTP session."""
        if self.session and not self.session.closed:
            await self.session.close()
