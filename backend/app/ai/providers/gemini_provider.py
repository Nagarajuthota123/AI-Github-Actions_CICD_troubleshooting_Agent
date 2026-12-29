import time
from typing import Any
from urllib.parse import quote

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

DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider(LLMProvider):
    """Google Gemini REST API provider using x-goog-api-key header (never URL query)."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = DEFAULT_GEMINI_BASE_URL,
        timeout_seconds: float = 120.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key.strip()
        self.model = model.strip()
        self._base_url = (base_url or DEFAULT_GEMINI_BASE_URL).rstrip("/")
        self._timeout = timeout_seconds
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        # Never log this dictionary.
        return {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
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
        safe_model = quote(self.model, safe="-_.")
        endpoint = f"/models/{safe_model}:generateContent"
        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
                "responseMimeType": "application/json",
            },
        }
        timeout = httpx.Timeout(
            connect=min(10.0, self._timeout),
            read=self._timeout,
            write=min(30.0, self._timeout),
            pool=10.0,
        )

        started = time.monotonic()
        logger.info("Calling Gemini model '{}'", self.model)

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                headers=self._headers(),
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(endpoint, json=payload)
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("Google Gemini request timed out.") from exc
        except httpx.RequestError as exc:
            logger.warning("Gemini connection error: {}", type(exc).__name__)
            raise LLMConnectionError("Unable to reach Google Gemini API.") from exc

        elapsed = round(time.monotonic() - started, 2)
        if response.status_code in {401, 403}:
            raise LLMAuthenticationError(
                self._extract_error(
                    response,
                    "Google Gemini rejected GEMINI_API_KEY.",
                )
            )
        if response.status_code == 404:
            raise LLMModelUnavailableError(
                self._extract_error(
                    response,
                    f"Gemini model '{self.model}' was not found.",
                )
            )
        if response.status_code >= 400:
            raise LLMError(
                self._extract_error(
                    response,
                    f"Google Gemini request failed with status {response.status_code}.",
                ),
                status_code=502,
            )

        logger.info("Gemini model '{}' responded in {}s", self.model, elapsed)
        try:
            data = response.json()
            candidates = data.get("candidates", [])
            parts = candidates[0]["content"]["parts"]
            text = "".join(
                part.get("text", "") for part in parts if isinstance(part, dict)
            )
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMMalformedResponseError(
                "Google Gemini returned an unexpected response structure."
            ) from exc

        if not text.strip():
            raise LLMMalformedResponseError("Google Gemini returned empty content.")
        return text

    async def test_connection(self) -> tuple[bool, str]:
        safe_model = quote(self.model, safe="-_.")
        timeout = httpx.Timeout(connect=5.0, read=10.0, write=10.0, pool=5.0)
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                headers=self._headers(),
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.get(f"/models/{safe_model}")
        except httpx.RequestError as exc:
            logger.warning("Gemini connection test failed: {}", type(exc).__name__)
            return (False, "Unable to reach Google Gemini API.")

        if response.status_code in {401, 403}:
            return (
                False,
                self._extract_error(response, "Google Gemini rejected GEMINI_API_KEY."),
            )
        if response.status_code == 404:
            return (
                False,
                self._extract_error(
                    response, f"Gemini model '{self.model}' was not found."
                ),
            )
        if response.status_code >= 400:
            return (
                False,
                self._extract_error(
                    response, f"Google Gemini returned HTTP {response.status_code}."
                ),
            )
        return (True, f"Connected to Google Gemini. Model '{self.model}' is available.")
