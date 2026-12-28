"""Custom exceptions for GitHub REST API interactions."""


class GitHubAPIError(Exception):
    """Base error raised for GitHub REST API failures."""

    def __init__(
        self,
        message: str,
        status_code: int = 502,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retry_after = retry_after


class GitHubAuthenticationError(GitHubAPIError):
    """Raised when the GitHub token is missing or invalid (401)."""

    def __init__(self, message: str = "GitHub authentication failed.") -> None:
        super().__init__(message=message, status_code=401)


class GitHubForbiddenError(GitHubAPIError):
    """Raised when access to a GitHub resource is forbidden (403)."""

    def __init__(self, message: str = "Access to the GitHub resource is forbidden.") -> None:
        super().__init__(message=message, status_code=403)


class GitHubNotFoundError(GitHubAPIError):
    """Raised when a GitHub resource cannot be found (404)."""

    def __init__(self, message: str = "GitHub resource not found.") -> None:
        super().__init__(message=message, status_code=404)


class GitHubRateLimitError(GitHubAPIError):
    """Raised when the GitHub API rate limit is exceeded (429 / rate-limited 403)."""

    def __init__(
        self,
        message: str = "GitHub API rate limit exceeded. Please try again later.",
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message=message, status_code=429, retry_after=retry_after)


class GitHubTimeoutError(GitHubAPIError):
    """Raised when a request to the GitHub API times out (504)."""

    def __init__(self, message: str = "Request to GitHub API timed out.") -> None:
        super().__init__(message=message, status_code=504)
