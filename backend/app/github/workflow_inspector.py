from app.github.client import GitHubClient
from app.schemas.github import WorkflowSummary


class WorkflowInspector:
    """Inspects GitHub Actions workflows within a repository."""

    def __init__(self, client: GitHubClient) -> None:
        self._client = client

    async def list_workflows(self, owner: str, repo: str) -> list[WorkflowSummary]:
        """Return normalized summaries for workflows in the given repository."""
        raw_workflows = await self._client.list_workflows(owner=owner, repo=repo)
        return [
            WorkflowSummary(
                id=int(workflow["id"]),
                name=workflow.get("name") or "",
                path=workflow.get("path") or "",
                state=workflow.get("state") or "unknown",
            )
            for workflow in raw_workflows
            if workflow.get("id") is not None
        ]
