from app.github.client import GitHubClient
from app.schemas.github import RepositorySummary


class RepositoryInspector:
    """Inspects repositories accessible to the configured GitHub token."""

    def __init__(self, client: GitHubClient) -> None:
        self._client = client

    async def list_repositories(self) -> list[RepositorySummary]:
        """Return normalized summaries for accessible repositories."""
        raw_repos = await self._client.list_repositories()
        return [
            RepositorySummary(
                name=repo.get("name", ""),
                full_name=repo.get("full_name", ""),
                private=bool(repo.get("private", False)),
            )
            for repo in raw_repos
            if repo.get("name") and repo.get("full_name")
        ]
