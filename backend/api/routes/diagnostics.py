"""Diagnostics endpoints."""

from fastapi import APIRouter, Request

from backend.utils.websocket_manager import manager

router = APIRouter(tags=["diagnostics"])


@router.get("/diagnostics", response_model=dict)
async def run_diagnostics(request: Request):
    service = request.app.state.diagnostics_service

    await manager.broadcast_progress(
        task_id="diagnostics",
        operation="diagnostics",
        percentage=0,
        message="Starting diagnostics",
    )

    results = await service.run_diagnostics()

    await manager.broadcast_progress(
        task_id="diagnostics",
        operation="diagnostics",
        percentage=100,
        message="Diagnostics completed",
        results=results,
    )

    return results


@router.get("/system-info", response_model=dict)
async def get_system_info(request: Request):
    service = request.app.state.diagnostics_service
    return await service.get_system_info()
