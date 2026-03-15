"""Log retrieval endpoints."""

from typing import Optional

from fastapi import APIRouter, Query, Request

router = APIRouter(tags=["logs"])


@router.get("/logs", response_model=list)
async def get_logs(
    request: Request,
    level: Optional[str] = Query(default=None, description="Filter by log level"),
    source: Optional[str] = Query(default=None, description="Filter by source"),
    limit: int = Query(default=100, ge=1, le=1000),
):
    service = request.app.state.logs_service
    return await service.get_recent_logs(level=level, source=source, limit=limit)
