"""Diagnostics endpoints."""

from fastapi import APIRouter, Request

router = APIRouter(tags=["diagnostics"])


@router.get("/diagnostics", response_model=dict)
async def run_diagnostics(request: Request):
    service = request.app.state.diagnostics_service
    return await service.run_diagnostics()


@router.get("/system-info", response_model=dict)
async def get_system_info(request: Request):
    service = request.app.state.diagnostics_service
    return await service.get_system_info()
