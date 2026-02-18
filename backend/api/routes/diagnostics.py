"""Diagnostics endpoints."""

from fastapi import APIRouter, Request, Query
from typing import Optional

from backend.utils.websocket_manager import manager

router = APIRouter(tags=["diagnostics"])


@router.get("/diagnostics", response_model=dict)
async def run_diagnostics(request: Request):
    """Run basic system diagnostics (no tests)."""
    service = request.app.state.diagnostics_service

    await manager.broadcast_progress(
        task_id="diagnostics",
        operation="diagnostics",
        percentage=0,
        message="Starting diagnostics",
    )

    results = await service.run_diagnostics(include_tests=False)

    await manager.broadcast_progress(
        task_id="diagnostics",
        operation="diagnostics",
        percentage=100,
        message="Diagnostics completed",
        results=results,
    )

    return results


@router.get("/diagnostics/tests", response_model=dict)
async def run_tests(
    request: Request,
    test_path: Optional[str] = Query(None, description="Specific test path to run"),
    markers: Optional[str] = Query(None, description="Pytest markers to filter tests"),
):
    """Run test suite with detailed logging."""
    service = request.app.state.diagnostics_service

    await manager.broadcast_progress(
        task_id="tests",
        operation="tests",
        percentage=0,
        message="Starting test execution...",
    )

    # Run tests with logs
    results = await service.run_tests_with_logs(test_path=test_path, markers=markers)

    await manager.broadcast_progress(
        task_id="tests",
        operation="tests",
        percentage=100,
        message="Tests completed",
        results=results,
    )

    return results


@router.get("/diagnostics/full", response_model=dict)
async def run_full_diagnostics(
    request: Request,
    include_tests: bool = Query(True, description="Include test suite in diagnostics"),
):
    """Run full diagnostics including optional test suite."""
    service = request.app.state.diagnostics_service

    await manager.broadcast_progress(
        task_id="full_diagnostics",
        operation="diagnostics",
        percentage=0,
        message="Starting full diagnostics...",
    )

    results = await service.run_diagnostics(include_tests=include_tests)

    await manager.broadcast_progress(
        task_id="full_diagnostics",
        operation="diagnostics",
        percentage=100,
        message="Full diagnostics completed",
        results=results,
    )

    return results


@router.get("/system-info", response_model=dict)
async def get_system_info(request: Request):
    """Get system information."""
    service = request.app.state.diagnostics_service
    return await service.get_system_info()
