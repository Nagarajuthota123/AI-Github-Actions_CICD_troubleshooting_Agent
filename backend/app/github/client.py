import base64
import time
from typing import Any
from urllib.parse import quote, urlparse

import httpx
from loguru import logger

from app.core.config import Settings, get_settings
from app.core.security import get_credential_manager, sanitize_runtime_text
from app.github.exceptions import (
    GitHubAPIError,
    GitHubAuthenticationError,
    GitHubForbiddenError,
    GitHubNotFoundError,
    GitHubRateLimitError,
    GitHubTimeoutError,
)

GITHUB_API_VERSION = "2022-11-28"
DEFAULT_PER_PAGE = 100
DEFAULT_MAX_PAGES = 10
DEFAULT_RUNS_MAX_PAGES = 3
MAX_JOB_LOG_BYTES = 2_000_000
MAX_WORKFLOW_YAML_BYTES = 512_000


def encode_path_segment(value: str, field_name: str) -> str:
    """Validate and URL-encode a single GitHub path segment."""
    cleaned = value.strip()
    if not cleaned or cleaned in {".", ".."}:
        raise GitHubAPIError(
            message=f"Invalid {field_name} value.",
            status_code=400,
        )
    return quote(cleaned, safe="")


class GitHubClient:
    """Read-only async client for the official GitHub REST API."""

    def __init__(
        self,
        token: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings: Settings = get_settings()
        self._token = (
            get_credential_manager().get_github_token() if token is None else token
        ).strip()
        self._base_url = (base_url or settings.github_api_base_url).rstrip("/")
        self._timeout = timeout_seconds or settings.github_timeout_seconds
        self._base_host = urlparse(self._base_url).netloc.lower()
        self._base_scheme = urlparse(self._base_url).scheme.lower()
        self._transport = transport

    def _build_headers(self) -> dict[str, str]:
        """Build GitHub REST API headers. Never log the returned dictionary."""
        if not self._token:
            raise GitHubAuthenticationError(
                "GITHUB_TOKEN is not configured. Set GITHUB_TOKEN in your environment."
            )

        return {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self._token}",
            "X-GitHub-Api-Version": GITHUB_API_VERSION,
        }

    def _extract_retry_after(self, response: httpx.Response) -> int | None:
        """Compute retry wait seconds from GitHub rate-limit headers."""
        retry_after_raw = response.headers.get("Retry-After")
        if retry_after_raw and retry_after_raw.isdigit():
            return int(retry_after_raw)

        reset_raw = response.headers.get("X-RateLimit-Reset")
        if reset_raw and reset_raw.isdigit():
            return max(0, int(reset_raw) - int(time.time()))

        return None

    def _extract_error_message(self, response: httpx.Response, fallback: str) -> str:
        """Extract a concise error message from a GitHub API response."""
        try:
            payload = response.json()
        except ValueError:
            return fallback

        if isinstance(payload, dict):
            raw_message = payload.get("message")
            if isinstance(raw_message, str) and raw_message.strip():
                return sanitize_runtime_text(raw_message.strip())
        return fallback

    def _raise_for_status(self, response: httpx.Response, safe_path: str) -> None:
        """Map GitHub HTTP error responses to structured domain exceptions."""
        status_code = response.status_code
        if 200 <= status_code < 300:
            return

        logger.warning("GitHub API GET {} returned status {}", safe_path, status_code)

        if status_code == 401:
            raise GitHubAuthenticationError(
                self._extract_error_message(
                    response,
                    "GitHub authentication failed. Check that GITHUB_TOKEN is valid.",
                )
            )

        if status_code == 429:
            retry_after = self._extract_retry_after(response)
            raise GitHubRateLimitError(
                self._extract_error_message(
                    response,
                    "GitHub API rate limit exceeded. Please try again later.",
                ),
                retry_after=retry_after,
            )

        if status_code == 403:
            remaining = response.headers.get("X-RateLimit-Remaining")
            retry_after_header = response.headers.get("Retry-After")
            message = self._extract_error_message(
                response,
                "Access to the GitHub resource is forbidden.",
            )
            if remaining == "0" or retry_after_header or "rate limit" in message.lower():
                raise GitHubRateLimitError(
                    message,
                    retry_after=self._extract_retry_after(response),
                )
            raise GitHubForbiddenError(message)

        if status_code == 404:
            raise GitHubNotFoundError(
                self._extract_error_message(response, "GitHub resource not found.")
            )

        raise GitHubAPIError(
            message=self._extract_error_message(
                response,
                f"GitHub API request failed with status {status_code}.",
            ),
            status_code=502,
        )

    def _validate_next_url(self, next_url: str) -> str | None:
        """Ensure pagination links stay on the configured GitHub API host."""
        parsed = urlparse(next_url)
        if (
            parsed.scheme.lower() != self._base_scheme
            or parsed.netloc.lower() != self._base_host
        ):
            logger.warning("Ignoring pagination link targeting unexpected host")
            return None
        return next_url

    async def _request_json(
        self,
        url_or_path: str,
        params: dict[str, Any] | None = None,
    ) -> tuple[Any, httpx.Response]:
        """Execute a single read-only GET request against the GitHub REST API."""
        headers = self._build_headers()
        timeout = httpx.Timeout(
            connect=min(5.0, self._timeout),
            read=self._timeout,
            write=self._timeout,
            pool=self._timeout,
        )

        is_absolute = url_or_path.startswith(("http://", "https://"))
        safe_path = urlparse(url_or_path).path if is_absolute else url_or_path

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                headers=headers,
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.get(
                    url_or_path,
                    params=None if is_absolute else params,
                )
        except httpx.TimeoutException as exc:
            logger.warning("GitHub API GET {} timed out", safe_path)
            raise GitHubTimeoutError("Request to GitHub API timed out.") from exc
        except httpx.RequestError as exc:
            logger.warning("GitHub API GET {} network error: {}", safe_path, type(exc).__name__)
            raise GitHubAPIError(
                message="Unable to reach the GitHub API.",
                status_code=502,
            ) from exc

        self._raise_for_status(response, safe_path)
        logger.debug("GitHub API GET {} -> {}", safe_path, response.status_code)

        try:
            payload = response.json()
        except ValueError as exc:
            raise GitHubAPIError(
                message="GitHub API returned an invalid JSON response.",
                status_code=502,
            ) from exc

        return payload, response

    async def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """Fetch a single JSON resource from the GitHub REST API."""
        payload, _ = await self._request_json(path, params=params)
        return payload

    async def get_paginated_list(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        max_pages: int = DEFAULT_MAX_PAGES,
    ) -> list[dict[str, Any]]:
        """Fetch a paginated endpoint whose response body is a JSON array."""
        items: list[dict[str, Any]] = []
        query = {"per_page": DEFAULT_PER_PAGE, **(params or {})}
        next_target: str | None = path

        for page_index in range(max(1, max_pages)):
            payload, response = await self._request_json(
                next_target,
                params=query if page_index == 0 else None,
            )
            if not isinstance(payload, list):
                raise GitHubAPIError(
                    message="Unexpected GitHub API response format (expected list).",
                    status_code=502,
                )
            items.extend(item for item in payload if isinstance(item, dict))

            raw_next = response.links.get("next", {}).get("url")
            if not raw_next:
                break
            next_target = self._validate_next_url(raw_next)
            if not next_target:
                break

        return items

    async def get_paginated_items(
        self,
        path: str,
        items_key: str,
        params: dict[str, Any] | None = None,
        max_pages: int = DEFAULT_MAX_PAGES,
    ) -> list[dict[str, Any]]:
        """Fetch a paginated endpoint whose response wraps items under items_key."""
        items: list[dict[str, Any]] = []
        query = {"per_page": DEFAULT_PER_PAGE, **(params or {})}
        next_target: str | None = path

        for page_index in range(max(1, max_pages)):
            payload, response = await self._request_json(
                next_target,
                params=query if page_index == 0 else None,
            )
            if not isinstance(payload, dict) or not isinstance(payload.get(items_key), list):
                raise GitHubAPIError(
                    message=f"Unexpected GitHub API response format (missing '{items_key}').",
                    status_code=502,
                )
            items.extend(item for item in payload[items_key] if isinstance(item, dict))

            raw_next = response.links.get("next", {}).get("url")
            if not raw_next:
                break
            next_target = self._validate_next_url(raw_next)
            if not next_target:
                break

        return items

    async def list_repositories(
        self,
        max_pages: int = DEFAULT_MAX_PAGES,
    ) -> list[dict[str, Any]]:
        """List repositories accessible to the authenticated GitHub token."""
        return await self.get_paginated_list(
            "/user/repos",
            params={
                "sort": "updated",
                "direction": "desc",
                "affiliation": "owner,collaborator,organization_member",
            },
            max_pages=max_pages,
        )

    async def list_workflows(
        self,
        owner: str,
        repo: str,
        max_pages: int = DEFAULT_MAX_PAGES,
    ) -> list[dict[str, Any]]:
        """List GitHub Actions workflows for a repository."""
        safe_owner = encode_path_segment(owner, "owner")
        safe_repo = encode_path_segment(repo, "repo")
        return await self.get_paginated_items(
            f"/repos/{safe_owner}/{safe_repo}/actions/workflows",
            items_key="workflows",
            max_pages=max_pages,
        )

    async def list_workflow_runs(
        self,
        owner: str,
        repo: str,
        workflow_id: int | None = None,
        branch: str | None = None,
        status: str | None = None,
        max_pages: int = DEFAULT_RUNS_MAX_PAGES,
    ) -> list[dict[str, Any]]:
        """List GitHub Actions workflow runs for a repository or specific workflow."""
        safe_owner = encode_path_segment(owner, "owner")
        safe_repo = encode_path_segment(repo, "repo")

        if workflow_id is not None:
            path = f"/repos/{safe_owner}/{safe_repo}/actions/workflows/{workflow_id}/runs"
        else:
            path = f"/repos/{safe_owner}/{safe_repo}/actions/runs"

        params: dict[str, Any] = {}
        if branch:
            params["branch"] = branch
        if status:
            params["status"] = status

        return await self.get_paginated_items(
            path,
            items_key="workflow_runs",
            params=params,
            max_pages=max_pages,
        )

    async def get_workflow_run(
        self,
        owner: str,
        repo: str,
        run_id: int,
    ) -> dict[str, Any]:
        """Get details for a single GitHub Actions workflow run."""
        safe_owner = encode_path_segment(owner, "owner")
        safe_repo = encode_path_segment(repo, "repo")
        payload = await self.get(
            f"/repos/{safe_owner}/{safe_repo}/actions/runs/{run_id}"
        )
        if not isinstance(payload, dict):
            raise GitHubAPIError(
                message="Unexpected GitHub API response format for workflow run.",
                status_code=502,
            )
        return payload

    async def list_run_jobs(
        self,
        owner: str,
        repo: str,
        run_id: int,
        max_pages: int = DEFAULT_MAX_PAGES,
    ) -> list[dict[str, Any]]:
        """List jobs belonging to a specific workflow run."""
        safe_owner = encode_path_segment(owner, "owner")
        safe_repo = encode_path_segment(repo, "repo")
        return await self.get_paginated_items(
            f"/repos/{safe_owner}/{safe_repo}/actions/runs/{run_id}/jobs",
            items_key="jobs",
            params={"filter": "latest"},
            max_pages=max_pages,
        )

    async def validate_token_permissions(self) -> dict[str, Any]:
        """Validate GitHub token status and fine-grained/classic permissions without exposing the token."""
        if not self._token:
            return {
                "valid": False,
                "token_type": "none",
                "scopes": [],
                "expires_at": None,
                "message": "GITHUB_TOKEN is not configured.",
            }

        token_type = (
            "fine_grained_pat"
            if self._token.startswith("github_pat_")
            else "classic_pat"
            if self._token.startswith(("ghp_", "gho_", "ghu_", "ghs_"))
            else "unknown"
        )

        headers = self._build_headers()
        timeout = httpx.Timeout(connect=5.0, read=10.0, write=10.0, pool=5.0)
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                headers=headers,
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.get("/rate_limit")
        except httpx.TimeoutException:
            return {
                "valid": False,
                "token_type": token_type,
                "scopes": [],
                "expires_at": None,
                "message": "Timed out while validating GitHub token.",
            }
        except httpx.RequestError:
            return {
                "valid": False,
                "token_type": token_type,
                "scopes": [],
                "expires_at": None,
                "message": "Unable to reach GitHub API to validate token.",
            }

        if response.status_code == 401:
            return {
                "valid": False,
                "token_type": token_type,
                "scopes": [],
                "expires_at": None,
                "message": "GITHUB_TOKEN is invalid or expired (401 Unauthorized).",
            }
        if response.status_code == 403:
            return {
                "valid": False,
                "token_type": token_type,
                "scopes": [],
                "expires_at": None,
                "message": "GITHUB_TOKEN lacks required read permissions (403 Forbidden).",
            }

        raw_scopes = response.headers.get("X-OAuth-Scopes", "")
        scopes = [s.strip() for s in raw_scopes.split(",") if s.strip()]
        expires_at = response.headers.get("GitHub-Authentication-Token-Expiration")

        return {
            "valid": True,
            "token_type": token_type,
            "scopes": scopes,
            "expires_at": expires_at,
            "message": (
                "Fine-grained PAT verified (ensure Actions: read, Contents: read, Metadata: read on target repos)."
                if token_type == "fine_grained_pat"
                else "GitHub token verified."
            ),
        }

    async def get_workflow_file_content(
        self,
        owner: str,
        repo: str,
        workflow_path: str,
        ref: str | None = None,
        max_bytes: int = MAX_WORKFLOW_YAML_BYTES,
    ) -> str:
        """Read a workflow YAML file from .github/workflows/ via GitHub Contents API."""
        normalized_path = workflow_path.strip().lstrip("/")
        if "@" in normalized_path:
            normalized_path = normalized_path.split("@", 1)[0]
        segments = [seg for seg in normalized_path.split("/") if seg]
        if (
            len(segments) < 3
            or segments[0] != ".github"
            or segments[1] != "workflows"
            or any(seg in {".", ".."} for seg in segments)
        ):
            raise GitHubAPIError(
                message="Workflow path must reside inside .github/workflows/.",
                status_code=400,
            )

        safe_owner = encode_path_segment(owner, "owner")
        safe_repo = encode_path_segment(repo, "repo")
        encoded_path = "/".join(quote(seg, safe="") for seg in segments)
        params: dict[str, Any] = {"ref": ref} if ref else {}

        payload = await self.get(
            f"/repos/{safe_owner}/{safe_repo}/contents/{encoded_path}",
            params=params or None,
        )
        if not isinstance(payload, dict):
            raise GitHubAPIError(
                message="Unexpected GitHub API response format for workflow file.",
                status_code=502,
            )

        size = payload.get("size")
        if isinstance(size, int) and size > max_bytes:
            raise GitHubAPIError(
                message="Workflow file exceeds the maximum supported inspection size.",
                status_code=413,
            )

        encoding = payload.get("encoding")
        raw_content = payload.get("content")
        if encoding == "base64" and isinstance(raw_content, str):
            decoded = base64.b64decode(raw_content, validate=False)
            return decoded[:max_bytes].decode("utf-8", errors="replace")

        raise GitHubAPIError(
            message="Workflow file content is unavailable or unsupported encoding.",
            status_code=502,
        )

    async def download_job_logs(
        self,
        owner: str,
        repo: str,
        job_id: int,
        max_bytes: int = MAX_JOB_LOG_BYTES,
    ) -> str:
        """Download plain-text logs for a GitHub Actions job without forwarding auth on redirect."""
        raw_bytes, _ = await self.download_job_logs_bytes(
            owner=owner,
            repo=repo,
            job_id=job_id,
            max_bytes=max_bytes,
        )
        return raw_bytes.decode("utf-8", errors="replace")

    async def download_job_logs_bytes(
        self,
        owner: str,
        repo: str,
        job_id: int,
        max_bytes: int = MAX_JOB_LOG_BYTES,
    ) -> tuple[bytes, bool]:
        """Download raw job log bytes and indicate whether the stream exceeded max_bytes."""
        safe_owner = encode_path_segment(owner, "owner")
        safe_repo = encode_path_segment(repo, "repo")
        safe_path = f"/repos/{safe_owner}/{safe_repo}/actions/jobs/{job_id}/logs"
        headers = self._build_headers()
        timeout = httpx.Timeout(
            connect=min(5.0, self._timeout),
            read=self._timeout,
            write=self._timeout,
            pool=self._timeout,
        )

        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                headers=headers,
                timeout=timeout,
                follow_redirects=False,
                transport=self._transport,
            ) as client:
                response = await client.get(safe_path)
        except httpx.TimeoutException as exc:
            logger.warning("GitHub API GET {} timed out", safe_path)
            raise GitHubTimeoutError("Request for GitHub job logs timed out.") from exc
        except httpx.RequestError as exc:
            logger.warning("GitHub API GET {} network error: {}", safe_path, type(exc).__name__)
            raise GitHubAPIError(
                message="Unable to reach GitHub to download job logs.",
                status_code=502,
            ) from exc

        if response.status_code in {301, 302, 303, 307, 308}:
            location = response.headers.get("Location")
            if not location:
                raise GitHubAPIError(
                    message="GitHub log redirect did not include a Location header.",
                    status_code=502,
                )
            parsed = urlparse(location)
            if parsed.scheme.lower() != "https" or not parsed.netloc:
                raise GitHubAPIError(
                    message="GitHub log redirect targeted an invalid URL.",
                    status_code=502,
                )
            return await self._download_raw_bytes_limited(location, max_bytes=max_bytes)

        self._raise_for_status(response, safe_path)
        content = response.content
        truncated = len(content) > max_bytes
        return content[:max_bytes], truncated

    async def _download_raw_bytes_limited(
        self,
        signed_url: str,
        max_bytes: int,
    ) -> tuple[bytes, bool]:
        """Download raw log bytes from a pre-signed URL without sending GitHub credentials."""
        timeout = httpx.Timeout(
            connect=min(5.0, self._timeout),
            read=self._timeout,
            write=self._timeout,
            pool=self._timeout,
        )
        chunks = bytearray()
        truncated = False
        try:
            async with httpx.AsyncClient(
                timeout=timeout,
                follow_redirects=True,
                transport=self._transport,
            ) as client:
                async with client.stream("GET", signed_url) as response:
                    if response.status_code >= 400:
                        logger.warning(
                            "Signed job log download returned status {}",
                            response.status_code,
                        )
                        raise GitHubAPIError(
                            message=f"Failed to download job logs (status {response.status_code}).",
                            status_code=502,
                        )
                    async for chunk in response.aiter_bytes():
                        remaining = max_bytes - len(chunks)
                        if remaining <= 0:
                            truncated = True
                            break
                        if len(chunk) > remaining:
                            chunks.extend(chunk[:remaining])
                            truncated = True
                            break
                        chunks.extend(chunk)
        except httpx.TimeoutException as exc:
            logger.warning("Signed job log download timed out")
            raise GitHubTimeoutError("Downloading GitHub job logs timed out.") from exc
        except httpx.RequestError as exc:
            logger.warning(
                "Signed job log download network error: {}",
                type(exc).__name__,
            )
            raise GitHubAPIError(
                message="Unable to download GitHub job logs.",
                status_code=502,
            ) from exc

        return bytes(chunks), truncated
