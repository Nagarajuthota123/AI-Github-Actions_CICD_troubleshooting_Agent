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

DEFAULT_ANTHROPIC_BASE_URL = "https://api.anthropic.com"
ANTHROPIC_API_VERSION = "2023-06-01"


class AnthropicProvider(LLMProvider):
    """Anthropic Claude Messages API provider."""

    provider_name = "anthropic"

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = DEFAULT_ANTHROPIC_BASE_URL,
        timeout_seconds: float = 120.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key.strip()
        self.model = model.strip()
        self._base_url = (base_url or DEFAULT_ANTHROPIC_BASE_URL).rstrip("/")
        self._timeout = timeout_seconds
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        # Never log this dictionary.
        return {
            "Content-Type": "application/json",
            "x-api-key": self._api_key,
            "anthropic-version": ANTHROPIC_API_VERSION,
        }

    def _extract_error(self, response: httpx.Response, fallback: str) -> str:
        try:
            body = response.json()
            err = body.get("error") if isinstance(body, dict) else None
            if isinstance(err, dict) and isinstance(err.get("message"), str):
                return sanitize_text(err["message"].strip())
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
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        timeout = httpx.Timeout(
            connect=min(10.0, self._timeout),
            read=self._timeout,
            write=min(30.0, self._timeout),
            pool=10.0,
        )

        started = time.monotonic()
        logger.info("Calling Anthropic model '{}'", self.model)

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                headers=self._headers(),
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.post("/v1/messages", json=payload)
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("Anthropic Claude request timed out.") from exc
        except httpx.RequestError as exc:
            logger.warning("Anthropic connection error: {}", type(exc).__name__)
            raise LLMConnectionError("Unable to reach Anthropic API.") from exc

        elapsed = round(time.monotonic() - started, 2)
        if response.status_code in {401, 403}:
            raise LLMAuthenticationError(
                self._extract_error(
                    response,
                    "Anthropic rejected ANTHROPIC_API_KEY.",
                )
            )
        if response.status_code == 404:
            raise LLMModelUnavailableError(
                self._extract_error(
                    response,
                    f"Anthropic model '{self.model}' was not found.",
                )
            )
        if response.status_code >= 400:
            raise LLMError(
                self._extract_error(
                    response,
                    f"Anthropic request failed with status {response.status_code}.",
                ),
                status_code=502,
            )

        logger.info("Anthropic model '{}' responded in {}s", self.model, elapsed)
        try:
            data = response.json()
            blocks = data.get("content", [])
            text = "".join(
                block.get("text", "")
                for block in blocks
                if isinstance(block, dict) and block.get("type") == "text"
            )
        except (ValueError, TypeError) as exc:
            raise LLMMalformedResponseError(
                "Anthropic returned an unexpected response structure."
            ) from exc

        if not text.strip():
            raise LLMMalformedResponseError("Anthropic returned empty content.")
        return text

    async def test_connection(self) -> tuple[bool, str]:
        timeout = httpx.Timeout(connect=5.0, read=15.0, write=15.0, pool=5.0)
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                headers=self._headers(),
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    "/v1/messages",
                    json={
                        "model": self.model,
                        "max_tokens": 8,
                        "messages": [{"role": "user", "content": "Reply with OK."}],
                    },
                )
        except httpx.RequestError as exc:
            logger.warning("Anthropic connection test failed: {}", type(exc).__name__)
            return (False, "Unable to reach Anthropic API.")

        if response.status_code in {401, 403}:
            return (
                False,
                self._extract_error(response, "Anthropic rejected ANTHROPIC_API_KEY."),
            )
        if response.status_code == 404:
            return (
                False,
                self._extract_error(
                    response, f"Anthropic model '{self.model}' was not found."
                ),
            )
        if response.status_code >= 400:
            return (
                False,
                self._extract_error(
                    response, f"Anthropic returned HTTP {response.status_code}."
                ),
            )
        return (True, f"Connected to Anthropic Claude. Model '{self.model}' responded.")
