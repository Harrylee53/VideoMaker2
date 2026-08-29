"""
Free Materials API Routes - Pexels & Pixabay Integration

Provides access to free stock videos and images.
"""

from typing import List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

try:
    from backend.services.material_service import (
        MaterialService, MediaItem, MediaType, Source, AIOHTTP_AVAILABLE
    )
except ImportError:
    MaterialService = None
    MediaItem = None
    MediaType = None
    Source = None
    AIOHTTP_AVAILABLE = False

router = APIRouter(prefix="/materials", tags=["materials"])
service = MaterialService() if MaterialService else None


def check_service():
    """Check if material service is available."""
    if service is None:
        raise HTTPException(
            status_code=503,
            detail="Material service not available. Install aiohttp: pip install aiohttp"
        )


# Request/Response Models
class MediaItemResponse(BaseModel):
    id: str
    source: str
    media_type: str
    url: str
    preview_url: str
    width: int
    height: int
    duration: Optional[int] = None
    author: str
    title: str = ""
    tags: List[str] = []
    is_vertical: bool
    aspect_ratio: float


class SearchMediaRequest(BaseModel):
    query: str = Field(..., description="Search query")
    media_type: str = Field(default="video", description="video or photo")
    source: Optional[str] = Field(default=None, description="pexels, pixabay, or None for both")
    per_page: int = Field(default=20, ge=1, le=100)
    vertical_only: bool = Field(default=True)


class BackgroundVideosRequest(BaseModel):
    category: Optional[str] = Field(default=None, description="Optional category filter")
    count: int = Field(default=10, ge=1, le=50)
    min_duration: int = Field(default=30, ge=5)
    vertical_only: bool = Field(default=True)


class APIKeysRequest(BaseModel):
    pexels_key: Optional[str] = Field(default=None)
    pixabay_key: Optional[str] = Field(default=None)


class DownloadRequest(BaseModel):
    item_id: str = Field(..., description="Media item ID to download")
    output_path: str = Field(..., description="Where to save the file")


def _media_item_to_response(item: MediaItem) -> MediaItemResponse:
    """Convert MediaItem to response model."""
    return MediaItemResponse(
        id=item.id,
        source=item.source.value,
        media_type=item.media_type.value,
        url=item.url,
        preview_url=item.preview_url,
        width=item.width,
        height=item.height,
        duration=item.duration,
        author=item.author,
        title=item.title,
        tags=item.tags,
        is_vertical=item.is_vertical,
        aspect_ratio=item.aspect_ratio
    )


@router.post("/apikeys")
async def set_api_keys(request: APIKeysRequest):
    """Set API keys for material sources."""
    service.set_api_keys(
        pexels_key=request.pexels_key,
        pixabay_key=request.pixabay_key
    )
    
    return {
        "success": True,
        "pexels_configured": request.pexels_key is not None,
        "pixabay_configured": request.pixabay_key is not None
    }


@router.post("/search", response_model=List[MediaItemResponse])
async def search_media(request: SearchMediaRequest):
    """Search for media across configured sources."""
    try:
        media_type = MediaType.VIDEO if request.media_type == "video" else MediaType.PHOTO
        source = Source(request.source) if request.source else None
        
        items = await service.search_media(
            query=request.query,
            media_type=media_type,
            source=source,
            per_page=request.per_page,
            vertical_only=request.vertical_only
        )
        
        return [_media_item_to_response(item) for item in items]
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/background-videos", response_model=List[MediaItemResponse])
async def get_background_videos(request: BackgroundVideosRequest):
    """Get background videos suitable for Reddit videos."""
    items = await service.get_background_videos(
        category=request.category,
        count=request.count,
        min_duration=request.min_duration,
        vertical_only=request.vertical_only
    )
    
    return [_media_item_to_response(item) for item in items]


@router.get("/categories")
async def get_background_categories():
    """Get list of recommended background video categories."""
    return {
        "categories": [
            {"id": "nature", "name": "Nature & Landscapes", "query": "nature landscape"},
            {"id": "urban", "name": "Urban & City", "query": "city night lights"},
            {"id": "ocean", "name": "Ocean & Water", "query": "ocean waves"},
            {"id": "forest", "name": "Forest & Trees", "query": "forest trees"},
            {"id": "cozy", "name": "Cozy & Coffee", "query": "coffee shop cozy"},
            {"id": "lofi", "name": "Lo-fi Aesthetic", "query": "lofi aesthetic"},
            {"id": "abstract", "name": "Abstract", "query": "abstract background"},
            {"id": "sunset", "name": "Sunset & Sky", "query": "sunset clouds"},
            {"id": "space", "name": "Space & Stars", "query": "stars sky night"},
            {"id": "rain", "name": "Rain & Weather", "query": "rain window"},
        ]
    }


@router.post("/download")
async def download_media(
    request: DownloadRequest,
    background_tasks: BackgroundTasks
):
    """Download a media item to local storage."""
    # Find the item by ID (we'd need to store searched items or re-search)
    # For now, return an error suggesting to use the URL directly
    
    raise HTTPException(
        status_code=501,
        detail="Direct download by ID not implemented. Use the URL from search results with a direct download."
    )


@router.get("/status")
async def get_materials_status():
    """Get materials service status."""
    return {
        "pexels_configured": service.pexels_api_key is not None,
        "pixabay_configured": service.pixabay_api_key is not None,
        "sources": ["pexels", "pixabay"],
        "rate_limits": {
            "pexels": "200 requests/hour (free tier)",
            "pixabay": "100 requests/minute (free tier)"
        }
    }


@router.get("/attribution/{item_id}")
async def get_attribution(item_id: str):
    """Get attribution information for a media item."""
    # This would need the full item, for now return generic attribution
    if item_id.startswith("pexels"):
        return {
            "source": "Pexels",
            "attribution_text": "Photo/Video by [author] from Pexels",
            "required": True,
            "license": "Pexels License (free to use)"
        }
    elif item_id.startswith("pixabay"):
        return {
            "source": "Pixabay",
            "attribution_text": "Image/Video by [author] from Pixabay",
            "required": False,  # Pixabay doesn't require attribution but appreciates it
            "license": "Pixabay License (free to use)"
        }
    else:
        raise HTTPException(status_code=404, detail="Unknown media source")
