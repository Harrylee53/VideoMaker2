"""API test service for testing external API connections."""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger("backend.api_test_service")


class APITestService:
    """Service for testing external API connections."""

    async def test_edge_tts(self, voice: str = "en-US-GuyNeural") -> Dict[str, Any]:
        """Test Edge TTS by generating a short audio sample."""
        try:
            import asyncio
            import edge_tts
            import tempfile
            import os

            communicate = edge_tts.Communicate("Hello, this is a test.", voice)
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                temp_path = f.name

            await communicate.save(temp_path)
            file_size = os.path.getsize(temp_path)
            os.unlink(temp_path)

            if file_size > 0:
                return {
                    "success": True,
                    "message": f"Edge TTS connection successful. Voice '{voice}' works.",
                    "voice": voice,
                    "file_size": file_size,
                }
            return {"success": False, "message": "Generated audio file is empty"}
        except ImportError:
            return {
                "success": False,
                "message": "edge-tts package not installed. Run: pip install edge-tts",
            }
        except Exception as e:
            logger.error(f"Edge TTS test failed: {e}", exc_info=True)
            return {"success": False, "message": f"Edge TTS test failed: {str(e)}"}

    async def test_openrouter(self, api_key: str, model: str = "openai/gpt-4o-mini") -> Dict[str, Any]:
        """Test OpenRouter API key with a simple completion."""
        try:
            import httpx

            if not api_key or not api_key.strip():
                return {"success": False, "message": "API key is required"}

            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://redditvideomakerbot.local",
                        "X-Title": "Reddit Video Maker Bot",
                    },
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": "Say hello in one word."}],
                        "max_tokens": 10,
                    },
                )

                if response.status_code == 200:
                    data = response.json()
                    content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                    return {
                        "success": True,
                        "message": "OpenRouter API connection successful",
                        "model": model,
                        "response": content[:50],
                    }
                elif response.status_code == 401:
                    return {"success": False, "message": "Invalid API key (401 Unauthorized)"}
                elif response.status_code == 402:
                    return {"success": False, "message": "Insufficient credits (402 Payment Required)"}
                else:
                    error_data = response.json() if response.content else {}
                    error_msg = error_data.get("error", {}).get("message", str(response.status_code))
                    return {"success": False, "message": f"API error: {error_msg}"}
        except ImportError:
            return {"success": False, "message": "httpx package not installed. Run: pip install httpx"}
        except Exception as e:
            logger.error(f"OpenRouter test failed: {e}", exc_info=True)
            return {"success": False, "message": f"OpenRouter test failed: {str(e)}"}

    async def test_pexels(self, api_key: str) -> Dict[str, Any]:
        """Test Pexels API key with a simple search."""
        try:
            import httpx

            if not api_key or not api_key.strip():
                return {"success": False, "message": "API key is required"}

            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(
                    "https://api.pexels.com/videos/search",
                    headers={"Authorization": api_key},
                    params={"query": "nature", "per_page": 1},
                )

                if response.status_code == 200:
                    data = response.json()
                    total = data.get("total_results", 0)
                    return {
                        "success": True,
                        "message": "Pexels API connection successful",
                        "total_results": total,
                    }
                elif response.status_code == 401:
                    return {"success": False, "message": "Invalid API key (401 Unauthorized)"}
                else:
                    return {"success": False, "message": f"API error: {response.status_code}"}
        except ImportError:
            return {"success": False, "message": "httpx package not installed"}
        except Exception as e:
            logger.error(f"Pexels test failed: {e}", exc_info=True)
            return {"success": False, "message": f"Pexels test failed: {str(e)}"}

    async def test_pixabay(self, api_key: str) -> Dict[str, Any]:
        """Test Pixabay API key with a simple search."""
        try:
            import httpx

            if not api_key or not api_key.strip():
                return {"success": False, "message": "API key is required"}

            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(
                    "https://pixabay.com/api/videos/",
                    params={"key": api_key, "q": "nature", "per_page": 1},
                )

                if response.status_code == 200:
                    data = response.json()
                    total = data.get("total", 0)
                    return {
                        "success": True,
                        "message": "Pixabay API connection successful",
                        "total_results": total,
                    }
                elif response.status_code == 400:
                    return {"success": False, "message": "Invalid API key or request"}
                else:
                    return {"success": False, "message": f"API error: {response.status_code}"}
        except ImportError:
            return {"success": False, "message": "httpx package not installed"}
        except Exception as e:
            logger.error(f"Pixabay test failed: {e}", exc_info=True)
            return {"success": False, "message": f"Pixabay test failed: {str(e)}"}

    async def get_edge_tts_voices(self) -> Dict[str, Any]:
        """Get list of available Edge TTS voices with metadata."""
        try:
            import edge_tts

            voices = await edge_tts.list_voices()
            formatted_voices = []
            for v in voices:
                formatted_voices.append({
                    "name": v.get("ShortName", v.get("Name", "")),
                    "locale": v.get("Locale", ""),
                    "friendly_name": v.get("FriendlyName", ""),
                    "gender": v.get("Gender", "Unknown"),
                    "language": v.get("Locale", "").split("-")[0] if v.get("Locale") else "",
                })

            return {
                "success": True,
                "voices": formatted_voices,
                "total": len(formatted_voices),
            }
        except ImportError:
            return {"success": False, "message": "edge-tts package not installed", "voices": []}
        except Exception as e:
            logger.error(f"Failed to get Edge TTS voices: {e}", exc_info=True)
            return {"success": False, "message": str(e), "voices": []}

    async def get_openrouter_models(self, api_key: Optional[str] = None, free_only: bool = False) -> Dict[str, Any]:
        """Get list of available OpenRouter models."""
        try:
            import httpx

            async with httpx.AsyncClient(timeout=15) as client:
                headers = {"Content-Type": "application/json"}
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"

                response = await client.get(
                    "https://openrouter.ai/api/v1/models",
                    headers=headers,
                )

                if response.status_code == 200:
                    data = response.json()
                    models = data.get("data", [])
                    formatted_models = []
                    for m in models:
                        pricing = m.get("pricing", {})
                        is_free = all(float(v) == 0 for v in pricing.values()) if pricing else False

                        if free_only and not is_free:
                            continue

                        formatted_models.append({
                            "id": m.get("id", ""),
                            "name": m.get("name", m.get("id", "")),
                            "description": m.get("description", "")[:100] if m.get("description") else "",
                            "context_length": m.get("context_length", 0),
                            "pricing": pricing,
                            "is_free": is_free,
                            "creator": m.get("id", "").split("/")[0] if "/" in m.get("id", "") else "",
                        })

                    return {
                        "success": True,
                        "models": formatted_models,
                        "total": len(formatted_models),
                    }
                else:
                    return {"success": False, "message": f"API error: {response.status_code}", "models": []}
        except ImportError:
            return {"success": False, "message": "httpx package not installed", "models": []}
        except Exception as e:
            logger.error(f"Failed to get OpenRouter models: {e}", exc_info=True)
            return {"success": False, "message": str(e), "models": []}
