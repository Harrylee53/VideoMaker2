"""
OpenRouter LLM API Routes

Provides endpoints for accessing 15+ free AI models through OpenRouter.
"""

from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

try:
    from backend.services.llm_service import LLMService, LLMModel, ModelCapability, OPENROUTER_FREE_MODELS, AIOHTTP_AVAILABLE
except ImportError as e:
    # Handle case where aiohttp is not installed
    LLMService = None
    LLMModel = None
    ModelCapability = None
    OPENROUTER_FREE_MODELS = []
    AIOHTTP_AVAILABLE = False

router = APIRouter(prefix="/llm", tags=["llm"])
service = LLMService() if LLMService else None


def check_service():
    """Check if LLM service is available."""
    if service is None:
        raise HTTPException(
            status_code=503,
            detail="LLM service not available. Install aiohttp: pip install aiohttp"
        )


# Request/Response Models
class ChatMessage(BaseModel):
    role: str = Field(..., description="Role: system, user, or assistant")
    content: str = Field(..., description="Message content")


class ChatCompletionRequest(BaseModel):
    messages: List[ChatMessage]
    model: Optional[str] = Field(default=None, description="Model ID to use")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=None, ge=1)
    stream: bool = Field(default=False)
    json_mode: bool = Field(default=False)


class ChatCompletionResponse(BaseModel):
    content: str
    model: str
    usage: Optional[dict] = None


class GenerateScriptRequest(BaseModel):
    topic: str = Field(..., description="Topic or story subject")
    style: str = Field(default="reddit_story", description="Content style")
    duration_seconds: int = Field(default=60, ge=15, le=600)
    model: Optional[str] = Field(default=None)


class EnhancePostRequest(BaseModel):
    post_title: str = Field(..., description="Original post title")
    post_content: str = Field(..., description="Original post content")
    model: Optional[str] = Field(default=None)


class ModelInfoResponse(BaseModel):
    id: str
    name: str
    description: str
    provider: str
    context_length: int
    is_free: bool
    capabilities: List[str]


class APIKeyRequest(BaseModel):
    api_key: str = Field(..., description="OpenRouter API key")


@router.get("/models", response_model=List[ModelInfoResponse])
async def list_models(free_only: bool = True):
    """List available LLM models."""
    check_service()
    models = await service.list_models(free_only=free_only)
    return [
        ModelInfoResponse(
            id=m.id,
            name=m.name,
            description=m.description,
            provider=m.provider,
            context_length=m.context_length,
            is_free=m.is_free,
            capabilities=[c.value for c in m.capabilities]
        )
        for m in models
    ]


@router.post("/apikey")
async def set_api_key(request: APIKeyRequest):
    """Set the OpenRouter API key."""
    check_service()
    service.set_api_key(request.api_key)
    return {"success": True, "message": "API key configured"}


@router.post("/chat", response_model=ChatCompletionResponse)
async def chat_completion(request: ChatCompletionRequest):
    """Send a chat completion request."""
    check_service()
    try:
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        
        response = await service.chat_completion(
            messages=messages,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            stream=request.stream,
            json_mode=request.json_mode
        )
        
        content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
        model_used = response.get("model", request.model or service.default_model)
        usage = response.get("usage")
        
        return ChatCompletionResponse(
            content=content,
            model=model_used,
            usage=usage
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/chat/stream")
async def chat_completion_stream(request: ChatCompletionRequest):
    """Stream chat completion responses."""
    check_service()
    from fastapi.responses import StreamingResponse
    
    async def generate():
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        
        try:
            async for chunk in service.chat_completion_stream(
                messages=messages,
                model=request.model,
                temperature=request.temperature,
                max_tokens=request.max_tokens
            ):
                yield f"data: {chunk}\n\n"
            
            yield "data: [DONE]\n\n"
            
        except Exception as e:
            yield f"data: Error: {str(e)}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream"
    )


@router.post("/generate-script")
async def generate_video_script(request: GenerateScriptRequest):
    """Generate a video script for a topic."""
    check_service()
    try:
        script = await service.generate_video_script(
            topic=request.topic,
            style=request.style,
            duration_seconds=request.duration_seconds,
            model=request.model
        )
        
        return script
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/enhance-post")
async def enhance_reddit_post(request: EnhancePostRequest):
    """Enhance a Reddit post for video narration."""
    check_service()
    try:
        enhanced = await service.enhance_reddit_post(
            post_title=request.post_title,
            post_content=request.post_content,
            model=request.model
        )
        
        return enhanced
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/status")
async def get_llm_status():
    """Get LLM service status."""
    if service is None:
        return {
            "available": False,
            "message": "LLM service not available. Install aiohttp: pip install aiohttp",
            "aiohttp_installed": AIOHTTP_AVAILABLE
        }
    
    return {
        "available": True,
        "configured": service.api_key is not None,
        "default_model": service.default_model,
        "available_free_models": len(OPENROUTER_FREE_MODELS),
        "providers": list(set(m.provider for m in OPENROUTER_FREE_MODELS)),
        "aiohttp_installed": AIOHTTP_AVAILABLE
    }
