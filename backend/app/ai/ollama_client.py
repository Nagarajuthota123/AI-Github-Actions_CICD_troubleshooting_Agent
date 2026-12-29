import time
from typing import Any

import httpx
from loguru import logger

from app.ai.exceptions import (
    OllamaConnectionError,
    OllamaError,
    OllamaMalformedResponseError,
    OllamaModelUnavailableError,
    OllamaTimeoutError,
)
from app.core.config import Settings, get_settings


class OllamaClient:
    """Async client for local Ollama inference via POST /api/chat."""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings: Settings = get_settings()
        self._base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self._model = (model or settings.ollama_model).strip()
        self._timeout = timeout_seconds or settings.ollama_timeout_seconds
        self._transport = transport

    @property
    def model(self) -> str:
        """Return the configured Ollama model name."""
        return self._model

    def _extract_error_message(self, response: httpx.Response, fallback: str) -> str:
        try:
            payload = response.json()
        except ValueError:
            return fallback

        if isinstance(payload, dict):
            raw = payload.get("error") or payload.get("message")
            if isinstance(raw, str) and raw.strip():
                return raw.strip()
        return fallback

    async def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int | None = None,
    ) -> str:
        """Send a non-streaming JSON-formatted chat request to local Ollama."""
        if not self._model:
            raise OllamaModelUnavailableError("OLLAMA_MODEL is not configured.")

        options: dict[str, Any] = {"temperature": temperature}
        if max_tokens is not None:
            options["num_predict"] = int(max_tokens)

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "format": "json",
            "options": options,
        }
        timeout = httpx.Timeout(
            connect=min(10.0, self._timeout),
            read=self._timeout,
            write=min(30.0, self._timeout),
            pool=10.0,
        )

        started = time.monotonic()
        logger.info("Calling local Ollama POST /api/chat with model '{}'", self._model)

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.post("/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            logger.warning("Ollama /api/chat timed out for model '{}'", self._model)
            raise OllamaTimeoutError(
                f"Local Ollama inference timed out after {int(self._timeout)}s."
            ) from exc
        except httpx.RequestError as exc:
            logger.warning(
                "Ollama /api/chat connection error: {}",
                type(exc).__name__,
            )
            raise OllamaConnectionError(
                f"Unable to reach local Ollama server at {self._base_url}."
            ) from exc

        elapsed = round(time.monotonic() - started, 2)
        if response.status_code == 404:
            detail = self._extract_error_message(
                response,
                f"Ollama model '{self._model}' is not available locally.",
            )
            logger.warning("Ollama model unavailable ({}): {}", self._model, detail)
            raise OllamaModelUnavailableError(
                f"{detail} Run 'ollama pull {self._model}' on your host."
            )

        if response.status_code >= 400:
            detail = self._extract_error_message(
                response,
                f"Ollama request failed with status {response.status_code}.",
            )
            lowered = detail.lower()
            if "model" in lowered and ("not found" in lowered or "pull" in lowered):
                raise OllamaModelUnavailableError(
                    f"{detail} Run 'ollama pull {self._model}' on your host."
                )
            logger.warning(
                "Ollama /api/chat returned status {}: {}",
                response.status_code,
                detail,
            )
            raise OllamaError(detail, status_code=502)

        logger.info(
            "Ollama /api/chat completed for model '{}' in {}s",
            self._model,
            elapsed,
        )

        try:
            body = response.json()
        except ValueError as exc:
            raise OllamaMalformedResponseError(
                "Ollama returned a non-JSON HTTP response body."
            ) from exc

        if not isinstance(body, dict):
            raise OllamaMalformedResponseError(
                "Ollama returned an unexpected response structure."
            )

        message = body.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise OllamaMalformedResponseError(
                "Ollama returned an empty assistant response."
            )

        return content
