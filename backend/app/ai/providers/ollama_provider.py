import httpx
from loguru import logger

from app.ai.ollama_client import OllamaClient
from app.ai.providers.base import LLMProvider
from app.github.sanitizer import sanitize_text


class OllamaProvider(LLMProvider):
    """Local Ollama provider implementation wrapping OllamaClient."""

    provider_name = "ollama"

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout_seconds: float = 120.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self.model = model.strip()
        self._timeout = timeout_seconds
        self._transport = transport
        self._client = OllamaClient(
            base_url=self._base_url,
            model=self.model,
            timeout_seconds=timeout_seconds,
            transport=transport,
        )

    async def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> str:
        return await self._client.chat(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    async def test_connection(self) -> tuple[bool, str]:
        timeout = httpx.Timeout(connect=5.0, read=10.0, write=10.0, pool=5.0)
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.get("/api/tags")
        except httpx.RequestError as exc:
            logger.warning("Ollama connection test failed: {}", type(exc).__name__)
            return (
                False,
                f"Unable to reach Ollama at {self._base_url}. Ensure Ollama is running.",
            )

        if response.status_code >= 400:
            return (
                False,
                f"Ollama returned HTTP {response.status_code} while listing models.",
            )

        try:
            data = response.json()
            models = [
                str(entry.get("name", ""))
                for entry in data.get("models", [])
                if isinstance(entry, dict)
            ]
        except ValueError:
            return (False, "Ollama returned an invalid response from /api/tags.")

        if self.model in models:
            return (True, f"Connected to Ollama. Model '{self.model}' is ready.")

        available = ", ".join(m for m in models if m) or "none"
        return (
            False,
            sanitize_text(
                f"Connected to Ollama, but model '{self.model}' is not pulled. "
                f"Available models: {available}. Run: ollama pull {self.model}"
            ),
        )
