"""Results API routes for accessing generated videos."""

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import JSONResponse, FileResponse
from pathlib import Path
from typing import Dict, List, Optional
import logging

from backend.utils.video_utils import scan_results_directory, extract_video_metadata

logger = logging.getLogger("backend.api.results")

router = APIRouter(prefix="/results", tags=["results"])


@router.get("/list", response_model=Dict[str, List[Dict[str, object]]])
async def list_results() -> Dict[str, List[Dict[str, object]]]:
    """List all generated videos with metadata.
    
    Returns:
        Dictionary with 'results' key containing list of video metadata
    """
    logger.info("GET /api/v1/results/list called")
    try:
        # Get results directory from environment or default
        results_dir = Path("results").resolve()
        override = __import__('os').getenv("VIDEOMAKER2_RESULTS_DIR")
        if override:
            results_dir = Path(override).expanduser().resolve()
        
        logger.debug(f"Scanning results directory: {results_dir}")
        if not results_dir.exists():
            logger.warning(f"Results directory does not exist: {results_dir}")
            return {"results": []}
        
        videos = scan_results_directory(results_dir)
        logger.debug(f"Found {len(videos)} videos")
        
        # Sort by creation time (newest first)
        videos.sort(key=lambda x: x.get("created_at", 0), reverse=True)
        
        return {"results": videos}
        
    except Exception as e:
        logger.error(f"Error listing results: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to list results")


@router.get("/{subreddit}/{filename}", responses={
    200: {"content": {"video/mp4": {}}},
    404: {"description": "Video not found"}
})
async def get_video_file(subreddit: str, filename: str):
    """Stream a video file.
    
    Args:
        subreddit: Subreddit directory name
        filename: Video filename
        
    Returns:
        FileResponse with video file
    """
    try:
        # Get results directory from environment or default
        results_dir = Path("results").resolve()
        override = __import__('os').getenv("VIDEOMAKER2_RESULTS_DIR")
        if override:
            results_dir = Path(override).expanduser().resolve()
        
        video_path = results_dir / subreddit / filename
        
        video_path = video_path.resolve()
        
        if not video_path.exists():
            raise HTTPException(status_code=404, detail="Video not found")
        
        if not video_path.is_file():
            raise HTTPException(status_code=400, detail="Path is not a file")
        
        # Validate that the path is within the results directory for security
        try:
            video_path.relative_to(results_dir)
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")
        
        return FileResponse(
            video_path,
            media_type="video/mp4",
            filename=filename,
            headers={
                "Cache-Control": "public, max-age=3600",
                "Content-Disposition": f'inline; filename="{filename}"'
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error serving video file: {e}")
        raise HTTPException(status_code=500, detail="Failed to serve video file")


@router.get("/metadata/{subreddit}/{filename}")
async def get_video_metadata(subreddit: str, filename: str) -> Dict[str, object]:
    """Get metadata for a specific video.
    
    Args:
        subreddit: Subreddit directory name
        filename: Video filename
        
    Returns:
        Video metadata dictionary
    """
    try:
        # Get results directory from environment or default
        results_dir = Path("results").resolve()
        override = __import__('os').getenv("VIDEOMAKER2_RESULTS_DIR")
        if override:
            results_dir = Path(override).expanduser().resolve()
        
        video_path = (results_dir / subreddit / filename).resolve()
        
        if not video_path.exists():
            raise HTTPException(status_code=404, detail="Video not found")
        
        # Validate that the path is within the results directory for security
        try:
            video_path.relative_to(results_dir)
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")
        
        metadata = extract_video_metadata(video_path)
        if not metadata:
            raise HTTPException(status_code=404, detail="Failed to extract metadata")
        
        metadata["subreddit"] = subreddit
        
        return metadata
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting video metadata: {e}")
        raise HTTPException(status_code=500, detail="Failed to get video metadata")