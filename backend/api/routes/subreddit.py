from typing import List, Any
from fastapi import APIRouter, Body, Depends
from backend.services.subreddit_service import SubredditService

router = APIRouter(prefix="/subreddits", tags=["subreddits"])

def get_service() -> SubredditService:
    if not hasattr(get_service, "_instance"):
        get_service._instance = SubredditService()
    return get_service._instance

@router.get("/favorites", response_model=List[str])
async def list_favorites(service: SubredditService = Depends(get_service)):
    return await service.list_favorites()

@router.post("/favorites")
async def add_favorite(name: str = Body(..., embed=True), service: SubredditService = Depends(get_service)):
    return await service.add_favorite(name)

@router.delete("/favorites/{name}")
async def remove_favorite(name: str, service: SubredditService = Depends(get_service)):
    return await service.remove_favorite(name)

@router.get("/trending", response_model=List[str])
async def get_trending(service: SubredditService = Depends(get_service)):
    return await service.get_trending()

@router.post("/search")
async def search_subreddits(query: str = Body(..., embed=True), service: SubredditService = Depends(get_service)):
    return await service.search_subreddits(query)
