import time
from typing import Any

import httpx
from loguru import logger

from app.ai.exceptions import (
    LLMAuthenticationError,
    LLMConnectionError,
    LLMError,
    LLMMalformedResponseError,
    LLMModelUnavailableError,
    LLMTimeoutError,
)
from app.ai.providers.base import LLMProvider
from app.github.sanitizer import sanitize_text


class OpenAICompatibleProvider(LLMProvider):
    """Independent provider for OpenAI, Groq, OpenRouter, and custom OpenAI-compatible APIs."""

    def __init__(
        self,
        provider_name: str,
        base_url: str,
        model: str,
        api_key: str = "",
        timeout_seconds: float = 120.0,
        extra_headers: dict[str, str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.provider_name = provider_name
        self._base_url = base_url.rstrip("/")
        self.model = model.strip()
        self._api_key = api_key.strip()
        self._timeout = timeout_seconds
        self._extra_headers = extra_headers or {}
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        # Never log this dictionary.
        headers = {
            "Content-Type": "application/json",
            **self._extra_headers,
        }
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _extract_error(self, response: httpx.Response, fallback: str) -> str:
        try:
            body = response.json()
            if isinstance(body, dict):
                err = body.get("error")
                if isinstance(err, dict) and isinstance(err.get("message"), str):
                    return sanitize_text(err["message"].strip())
                if isinstance(err, str) and err.strip():
                    return sanitize_text(err.strip())
                if isinstance(body.get("message"), str) and body["message"].strip():
                    return sanitize_text(body["message"].strip())
        except ValueError:
            pass
        return fallback

    async def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        timeout = httpx.Timeout(
            connect=min(10.0, self._timeout),
            read=self._timeout,
            write=min(30.0, self._timeout),
            pool=10.0,
        )

        started = time.monotonic()
        logger.info("Calling {} model '{}'", self.provider_name, self.model)

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                headers=self._headers(),
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.post("/chat/completions", json=payload)
                # Some custom/open models reject response_format; retry once cleanly without it.
                if response.status_code == 400 and "response_format" in response.text.lower():
                    payload.pop("response_format", None)
                    response = await client.post("/chat/completions", json=payload)
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError(
                f"{self.provider_name} request timed out."
            ) from exc
        except httpx.RequestError as exc:
            logger.warning(
                "{} connection error: {}",
                self.provider_name,
                type(exc).__name__,
            )
            raise LLMConnectionError(
                f"Unable to reach {self.provider_name} API endpoint."
            ) from exc

        elapsed = round(time.monotonic() - started, 2)
        if response.status_code in {401, 403}:
            raise LLMAuthenticationError(
                self._extract_error(
                    response,
                    f"{self.provider_name} rejected the configured API key.",
                )
            )
        if response.status_code == 404:
            raise LLMModelUnavailableError(
                self._extract_error(
                    response,
                    f"Model '{self.model}' was not found on {self.provider_name}.",
                )
            )
        if response.status_code >= 400:
            raise LLMError(
                self._extract_error(
                    response,
                    f"{self.provider_name} request failed with status {response.status_code}.",
                ),
                status_code=502,
            )

        logger.info(
            "{} model '{}' responded in {}s",
            self.provider_name,
            self.model,
            elapsed,
        )
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMMalformedResponseError(
                f"{self.provider_name} returned an unexpected response structure."
            ) from exc

        if not isinstance(content, str) or not content.strip():
            raise LLMMalformedResponseError(
                f"{self.provider_name} returned empty content."
            )
        return content

    async def test_connection(self) -> tuple[bool, str]:
        timeout = httpx.Timeout(connect=5.0, read=12.0, write=12.0, pool=5.0)
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                headers=self._headers(),
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.get("/models")
        except httpx.RequestError as exc:
            logger.warning(
                "{} connection test failed: {}",
                self.provider_name,
                type(exc).__name__,
            )
            return (
                False,
                f"Unable to reach {self.provider_name} at {self._base_url}.",
            )

        if response.status_code in {401, 403}:
            return (
                False,
                self._extract_error(
                    response,
                    f"{self.provider_name} rejected the configured API key.",
                ),
            )
        if response.status_code >= 400:
            return (
                False,
                self._extract_error(
                    response,
                    f"{self.provider_name} returned HTTP {response.status_code}.",
                ),
            )
        return (
            True,
            f"Connected to {self.provider_name}. Ready to use model '{self.model}'.",
        )
