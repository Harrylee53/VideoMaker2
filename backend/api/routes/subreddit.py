from typing import List, Dict, Any
from fastapi import APIRouter, Body
from backend.services.subreddit_service import SubredditService

router = APIRouter(prefix="/subreddits", tags=["subreddits"])
service = SubredditService()

@router.get("/favorites", response_model=List[str])
async def list_favorites():
    return await service.list_favorites()

@router.post("/favorites")
async def add_favorite(name: str = Body(..., embed=True)):
    return await service.add_favorite(name)

@router.delete("/favorites/{name}")
async def remove_favorite(name: str):
    return await service.remove_favorite(name)

@router.get("/trending", response_model=List[str])
async def get_trending():
    return await service.get_trending()

@router.post("/search")
async def search_subreddits(query: str = Body(..., embed=True)):
    return await service.search_subreddits(query)
