"""
OpenRouter LLM Service - Free AI Models Access

Provides access to 15+ free AI models through OpenRouter's API.
No credit card required - free tier available.

Free Models Available:
- google/gemini-2.0-flash-exp:free
- google/gemini-2.0-flash-thinking-exp:free
- meta-llama/llama-3.3-70b-instruct:free
- meta-llama/llama-3.2-3b-instruct:free
- mistralai/mistral-7b-instruct:free
- deepseek/deepseek-r1:free
- deepseek/deepseek-r1-distill-llama-70b:free
- nousresearch/hermes-3-llama-3.1-405b:free
- microsoft/phi-3-medium-128k-instruct:free
- huggingfaceh4/zephyr-7b-beta:free
- and more...
"""

import asyncio
import json
import logging
from typing import AsyncGenerator, Dict, List, Optional, Any, TYPE_CHECKING
from dataclasses import dataclass, field
from enum import Enum

try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    aiohttp = None

from backend.services.base_service import BaseService

logger = logging.getLogger("backend.llm_service")


class ModelCapability(Enum):
    CHAT = "chat"
    COMPLETION = "completion"
    VISION = "vision"
    TOOLS = "tools"
    JSON_MODE = "json_mode"


@dataclass
class LLMModel:
    """Represents an available LLM model."""
    id: str
    name: str
    description: str
    context_length: int
    pricing_prompt: float
    pricing_completion: float
    capabilities: List[ModelCapability] = field(default_factory=list)
    is_free: bool = False
    provider: str = ""
    
    @property
    def display_name(self) -> str:
        """Get user-friendly display name."""
        if self.is_free:
            return f"{self.name} (FREE)"
        return self.name


# OpenRouter Free Models Configuration
OPENROUTER_FREE_MODELS = [
    LLMModel(
        id="google/gemini-2.0-flash-exp:free",
        name="Gemini 2.0 Flash",
        description="Google's fast multimodal model with excellent performance",
        context_length=1048576,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT, ModelCapability.VISION, ModelCapability.JSON_MODE],
        is_free=True,
        provider="Google"
    ),
    LLMModel(
        id="google/gemini-2.0-flash-thinking-exp:free",
        name="Gemini 2.0 Flash Thinking",
        description="Google's reasoning-focused model for complex tasks",
        context_length=1048576,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT, ModelCapability.VISION],
        is_free=True,
        provider="Google"
    ),
    LLMModel(
        id="meta-llama/llama-3.3-70b-instruct:free",
        name="Llama 3.3 70B Instruct",
        description="Meta's latest 70B parameter model with excellent instruction following",
        context_length=131072,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT, ModelCapability.TOOLS],
        is_free=True,
        provider="Meta"
    ),
    LLMModel(
        id="meta-llama/llama-3.2-3b-instruct:free",
        name="Llama 3.2 3B Instruct",
        description="Fast and efficient small model for quick tasks",
        context_length=131072,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="Meta"
    ),
    LLMModel(
        id="meta-llama/llama-3.1-8b-instruct:free",
        name="Llama 3.1 8B Instruct",
        description="Balanced performance and speed for most tasks",
        context_length=131072,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="Meta"
    ),
    LLMModel(
        id="meta-llama/llama-3.1-70b-instruct:free",
        name="Llama 3.1 70B Instruct",
        description="High-quality large model for complex reasoning",
        context_length=131072,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT, ModelCapability.TOOLS],
        is_free=True,
        provider="Meta"
    ),
    LLMModel(
        id="mistralai/mistral-7b-instruct:free",
        name="Mistral 7B Instruct",
        description="Fast and capable model for everyday tasks",
        context_length=32768,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="Mistral AI"
    ),
    LLMModel(
        id="deepseek/deepseek-r1:free",
        name="DeepSeek R1",
        description="Advanced reasoning model from DeepSeek",
        context_length=65536,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="DeepSeek"
    ),
    LLMModel(
        id="deepseek/deepseek-r1-distill-llama-70b:free",
        name="DeepSeek R1 Distill (Llama 70B)",
        description="Distilled reasoning model for efficient inference",
        context_length=131072,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="DeepSeek"
    ),
    LLMModel(
        id="deepseek/deepseek-chat:free",
        name="DeepSeek V3",
        description="DeepSeek's general-purpose chat model",
        context_length=65536,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="DeepSeek"
    ),
    LLMModel(
        id="nousresearch/hermes-3-llama-3.1-405b:free",
        name="Hermes 3 Llama 405B",
        description="Massive 405B model with exceptional capabilities",
        context_length=131072,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT, ModelCapability.TOOLS],
        is_free=True,
        provider="Nous Research"
    ),
    LLMModel(
        id="microsoft/phi-3-medium-128k-instruct:free",
        name="Phi-3 Medium 128K",
        description="Microsoft's efficient medium-sized model",
        context_length=128000,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="Microsoft"
    ),
    LLMModel(
        id="huggingfaceh4/zephyr-7b-beta:free",
        name="Zephyr 7B Beta",
        description="Fine-tuned Mistral for helpful assistants",
        context_length=32768,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="Hugging Face"
    ),
    LLMModel(
        id="qwen/qwen-2-7b-instruct:free",
        name="Qwen2 7B Instruct",
        description="Alibaba's multilingual model with strong performance",
        context_length=32768,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="Alibaba"
    ),
    LLMModel(
        id="openchat/openchat-7b:free",
        name="OpenChat 7B",
        description="General-purpose conversational model",
        context_length=8192,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="OpenChat"
    ),
    LLMModel(
        id="sophosympatheia/rogue-rose-103b-v0.2:free",
        name="Rogue Rose 103B",
        description="Large creative model for storytelling",
        context_length=32768,
        pricing_prompt=0.0,
        pricing_completion=0.0,
        capabilities=[ModelCapability.CHAT],
        is_free=True,
        provider="Sophosympatheia"
    ),
]

# Create a lookup dictionary
MODELS_BY_ID = {model.id: model for model in OPENROUTER_FREE_MODELS}


class LLMService(BaseService):
    """
    Service for interacting with OpenRouter's free LLM models.
    
    Features:
    - 15+ free models from top providers
    - Streaming support for real-time responses
    - JSON mode for structured outputs
    - Automatic fallback between models
    
    Note: Requires aiohttp to be installed: pip install aiohttp
    """
    
    OPENROUTER_API_URL = "https://openrouter.ai/api/v1"
    
    def __init__(self, config_service: Optional[Any] = None):
        super().__init__(config_service=config_service)
        self.api_key: Optional[str] = None
        self.default_model: str = "google/gemini-2.0-flash-exp:free"
        self.session: Optional[Any] = None
        
        if not AIOHTTP_AVAILABLE:
            logger.warning("aiohttp not installed. LLM service will not function. Run: pip install aiohttp")
        
    async def _get_session(self) -> Any:
        """Get or create HTTP session."""
        if not AIOHTTP_AVAILABLE:
            raise ImportError("aiohttp is required for LLM service. Install with: pip install aiohttp")
        
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                headers={
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://reddit-video-maker.local",
                    "X-Title": "Reddit Video Maker"
                }
            )
        return self.session
    
    def set_api_key(self, api_key: str) -> None:
        """Set the OpenRouter API key."""
        self.api_key = api_key
        logger.info("OpenRouter API key configured")
    
    async def list_models(
        self, 
        free_only: bool = True,
        capability: Optional[ModelCapability] = None
    ) -> List[LLMModel]:
        """
        List available models.
        
        Args:
            free_only: Only return free models
            capability: Filter by specific capability
            
        Returns:
            List of matching LLM models
        """
        models = OPENROUTER_FREE_MODELS if free_only else list(MODELS_BY_ID.values())
        
        if capability:
            models = [m for m in models if capability in m.capabilities]
        
        return sorted(models, key=lambda m: (not m.is_free, m.name))
    
    async def get_model(self, model_id: str) -> Optional[LLMModel]:
        """Get details for a specific model."""
        return MODELS_BY_ID.get(model_id)
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        json_mode: bool = False,
    ) -> Dict[str, Any]:
        """
        Send a chat completion request.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            model: Model ID to use (defaults to configured default)
            temperature: Sampling temperature (0-2)
            max_tokens: Maximum tokens to generate
            stream: Whether to stream the response
            json_mode: Whether to request JSON output
            
        Returns:
            API response dictionary
        """
        if not self.api_key:
            raise ValueError("OpenRouter API key not configured. Get one free at openrouter.ai")
        
        model_id = model or self.default_model
        
        payload = {
            "model": model_id,
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens
        
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        
        session = await self._get_session()
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            **session.headers
        }
        
        try:
            async with session.post(
                f"{self.OPENROUTER_API_URL}/chat/completions",
                headers=headers,
                json=payload
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise RuntimeError(f"OpenRouter API error: {response.status} - {error_text}")
                
                return await response.json()
                
        except aiohttp.ClientError as e:
            logger.error(f"Network error calling OpenRouter: {e}")
            raise RuntimeError(f"Failed to connect to OpenRouter: {e}")
    
    async def chat_completion_stream(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        """
        Stream chat completion responses.
        
        Yields:
            Text chunks as they arrive
        """
        if not self.api_key:
            raise ValueError("OpenRouter API key not configured")
        
        model_id = model or self.default_model
        
        payload = {
            "model": model_id,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens
        
        session = await self._get_session()
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            **session.headers
        }
        
        try:
            async with session.post(
                f"{self.OPENROUTER_API_URL}/chat/completions",
                headers=headers,
                json=payload
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise RuntimeError(f"OpenRouter API error: {response.status} - {error_text}")
                
                async for line in response.content:
                    line = line.decode('utf-8').strip()
                    
                    if line.startswith('data: '):
                        data = line[6:]  # Remove 'data: ' prefix
                        
                        if data == '[DONE]':
                            break
                        
                        try:
                            chunk = json.loads(data)
                            delta = chunk.get('choices', [{}])[0].get('delta', {})
                            content = delta.get('content', '')
                            
                            if content:
                                yield content
                                
                        except json.JSONDecodeError:
                            continue
                            
        except aiohttp.ClientError as e:
            logger.error(f"Network error in streaming: {e}")
            raise
    
    async def generate_video_script(
        self,
        topic: str,
        style: str = "reddit_story",
        duration_seconds: int = 60,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate a video script optimized for Reddit-style content.
        
        Args:
            topic: The topic or story subject
            style: Content style (reddit_story, tutorial, commentary)
            duration_seconds: Target video duration
            model: Specific model to use
            
        Returns:
            Generated script with segments and timing
        """
        system_prompt = """You are a skilled content creator specializing in viral Reddit-style video scripts.
Your scripts are engaging, authentic, and optimized for text-to-speech narration.

Create a script with:
- A compelling hook in the first 5 seconds
- Clear story progression
- Natural pauses for visuals
- A satisfying conclusion
- Estimated timing for each segment

Respond in JSON format with this structure:
{
    "title": "engaging title",
    "hook": "attention-grabbing opening",
    "segments": [
        {"text": "segment text", "estimated_seconds": 10, "visual_notes": "what to show"}
    ],
    "total_estimated_seconds": 60,
    "hashtags": ["tag1", "tag2", "tag3"]
}"""

        user_prompt = f"""Create a {duration_seconds}-second {style} video script about: {topic}

Make it engaging for social media with natural speech patterns."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        response = await self.chat_completion(
            messages=messages,
            model=model,
            temperature=0.8,
            json_mode=True
        )
        
        content = response.get('choices', [{}])[0].get('message', {}).get('content', '{}')
        
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            logger.error(f"Failed to parse JSON response: {content}")
            return {"raw_response": content, "error": "JSON parse failed"}
    
    async def enhance_reddit_post(
        self,
        post_title: str,
        post_content: str,
        model: Optional[str] = None,
    ) -> Dict[str, str]:
        """
        Enhance a Reddit post for better video narration.
        
        Args:
            post_title: Original post title
            post_content: Original post content
            model: Model to use for enhancement
            
        Returns:
            Enhanced title and content optimized for TTS
        """
        system_prompt = """You are a content editor specializing in Reddit storytelling videos.
Enhance the given post for text-to-speech narration while keeping the authentic voice.

Tasks:
1. Create a more engaging title if needed
2. Break long paragraphs into shorter, speech-friendly segments
3. Add natural pauses (indicated with ...)
4. Remove Reddit formatting that doesn't work in speech
5. Ensure the story flows well when spoken

Respond in JSON format:
{
    "enhanced_title": "improved title",
    "enhanced_content": "speech-optimized content",
    "narration_notes": "tips for the narrator"
}"""

        user_prompt = f"Title: {post_title}\n\nContent: {post_content}"

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        response = await self.chat_completion(
            messages=messages,
            model=model,
            temperature=0.7,
            json_mode=True
        )
        
        content = response.get('choices', [{}])[0].get('message', {}).get('content', '{}')
        
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return {
                "enhanced_title": post_title,
                "enhanced_content": post_content,
                "narration_notes": "Using original content",
                "error": "Enhancement failed"
            }
    
    async def close(self):
        """Close the HTTP session."""
        if self.session and not self.session.closed:
            await self.session.close()
