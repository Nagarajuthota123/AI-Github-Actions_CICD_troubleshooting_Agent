from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Abstract base interface for independent LLM provider implementations."""

    provider_name: str
    model: str

    @abstractmethod
    async def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> str:
        """Send a system + user prompt and return the raw assistant text response."""

    @abstractmethod
    async def test_connection(self) -> tuple[bool, str]:
        """Verify reachability, credentials, and model availability without exposing keys."""
