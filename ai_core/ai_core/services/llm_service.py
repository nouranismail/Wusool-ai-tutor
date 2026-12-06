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
        think: bool | None = None,
        max_tokens: int | None = None,
        context_tokens: int | None = None,
    ):
        self.base_url = (base_url or settings.ollama_base_url).strip().rstrip("/").removesuffix("/api/chat").removesuffix("/api")
        self.model = model or settings.ollama_model
        self.timeout = timeout or settings.ollama_timeout
        self.temperature = settings.temperature if temperature is None else temperature
        self.think = settings.ollama_think if think is None else think
        self.max_tokens = settings.max_tokens if max_tokens is None else max_tokens
        self.context_tokens = settings.ollama_context_tokens if context_tokens is None else context_tokens

    async def generate_json(
        self, system: str, prompt: str, *, schema: dict | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "stream": False,
            "format": schema or "json",
            # Qwen3 enables reasoning by default; disable it for concise structured JSON.
            "think": self.think,
            "messages": [
                {"role": "system", "content": system},
                *(history or []),
                {"role": "user", "content": prompt},
            ],
            "options": {
                "temperature": self.temperature,
                "num_predict": self.max_tokens,
                "num_ctx": self.context_tokens,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
            content = data["message"]["content"]
            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                raise LLMError("The model response must be a JSON object.")
            return parsed
        except httpx.HTTPStatusError as exc:
            raise LLMError(f"Ollama returned HTTP {exc.response.status_code} for model {self.model}: {exc.response.text[:300]}") from exc
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise LLMError(f"Ollama request failed or returned invalid JSON: {exc}") from exc
