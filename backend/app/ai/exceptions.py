"""Custom exceptions for local Ollama inference."""


class OllamaError(Exception):
    """Base error raised for Ollama inference failures."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class OllamaConnectionError(OllamaError):
    """Raised when the local Ollama server cannot be reached."""

    def __init__(
        self,
        message: str = "Unable to connect to the local Ollama server.",
    ) -> None:
        super().__init__(message=message, status_code=503)


class OllamaTimeoutError(OllamaError):
    """Raised when an Ollama inference request times out."""

    def __init__(
        self,
        message: str = "Local Ollama inference timed out.",
    ) -> None:
        super().__init__(message=message, status_code=504)


class OllamaModelUnavailableError(OllamaError):
    """Raised when the configured Ollama model is not available locally."""

    def __init__(
        self,
        message: str = "Configured Ollama model is unavailable.",
    ) -> None:
        super().__init__(message=message, status_code=503)


class OllamaMalformedResponseError(OllamaError):
    """Raised when Ollama returns malformed or invalid JSON."""

    def __init__(
        self,
        message: str = "Ollama returned malformed JSON that failed validation.",
    ) -> None:
        super().__init__(message=message, status_code=502)
