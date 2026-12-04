import json
from typing import Any, Protocol
import httpx
from ai_core.config import settings


class LLMError(RuntimeError):
    pass


class LLMService(Protocol):
    async def generate_json(self, system: str, prompt: str) -> dict[str, Any]: ...


class OllamaService:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        temperature: float | None = None,
    ):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ollama_model
        self.timeout = timeout or settings.ollama_timeout
        self.temperature = settings.temperature if temperature is None else temperature

    async def generate_json(self, system: str, prompt: str) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            # Qwen3 enables reasoning by default; disable it for concise structured JSON.
            "think": settings.ollama_think,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "options": {"temperature": self.temperature, "num_predict": settings.max_tokens},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
            content = data.get("message", {}).get("content", "")
            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                raise LLMError("The model response must be a JSON object.")
            return parsed
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise LLMError(f"Ollama request failed or returned invalid JSON: {exc}") from exc
