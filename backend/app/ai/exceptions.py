"""Custom exceptions for LLM provider configuration and inference."""


class LLMError(Exception):
    """Base error raised for any LLM provider failure."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class LLMConfigurationError(LLMError):
    """Raised when provider configuration or required environment API key is missing/invalid."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=400)


class LLMAuthenticationError(LLMError):
    """Raised when an LLM provider rejects the configured API key (401/403)."""

    def __init__(self, message: str = "LLM provider authentication failed.") -> None:
        super().__init__(message=message, status_code=401)


class LLMConnectionError(LLMError):
    """Raised when an LLM provider server cannot be reached."""

    def __init__(
        self,
        message: str = "Unable to connect to the LLM provider server.",
    ) -> None:
        super().__init__(message=message, status_code=503)


class LLMTimeoutError(LLMError):
    """Raised when an LLM inference request times out."""

    def __init__(
        self,
        message: str = "LLM inference timed out.",
    ) -> None:
        super().__init__(message=message, status_code=504)


class LLMModelUnavailableError(LLMError):
    """Raised when the configured LLM model is not available."""

    def __init__(
        self,
        message: str = "Configured LLM model is unavailable.",
    ) -> None:
        super().__init__(message=message, status_code=503)


class LLMMalformedResponseError(LLMError):
    """Raised when an LLM provider returns malformed or invalid JSON."""

    def __init__(
        self,
        message: str = "LLM returned malformed JSON that failed validation.",
    ) -> None:
        super().__init__(message=message, status_code=502)


# Backwards-compatible Ollama exception aliases used by existing tests and code.
class OllamaError(LLMError):
    """Base error raised for Ollama inference failures."""


class OllamaConnectionError(OllamaError, LLMConnectionError):
    """Raised when the local Ollama server cannot be reached."""

    def __init__(
        self,
        message: str = "Unable to connect to the local Ollama server.",
    ) -> None:
        LLMError.__init__(self, message=message, status_code=503)


class OllamaTimeoutError(OllamaError, LLMTimeoutError):
    """Raised when an Ollama inference request times out."""

    def __init__(
        self,
        message: str = "Local Ollama inference timed out.",
    ) -> None:
        LLMError.__init__(self, message=message, status_code=504)


class OllamaModelUnavailableError(OllamaError, LLMModelUnavailableError):
    """Raised when the configured Ollama model is not available locally."""

    def __init__(
        self,
        message: str = "Configured Ollama model is unavailable.",
    ) -> None:
        LLMError.__init__(self, message=message, status_code=503)


class OllamaMalformedResponseError(OllamaError, LLMMalformedResponseError):
    """Raised when Ollama returns malformed or invalid JSON."""

    def __init__(
        self,
        message: str = "Ollama returned malformed JSON that failed validation.",
    ) -> None:
        LLMError.__init__(self, message=message, status_code=502)
