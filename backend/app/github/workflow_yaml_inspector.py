import re
from typing import Any

import yaml

from app.github.client import GitHubClient
from app.github.sanitizer import sanitize_text
from app.schemas.investigation import (
    WorkflowJobInspection,
    WorkflowStepInspection,
    WorkflowYamlMetadata,
)
from app.security.secret_scanner import SecretScanner

_ENV_REF_RE = re.compile(r"\$\{\{\s*env\.([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_SECRET_REF_RE = re.compile(r"\$\{\{\s*secrets\.([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")

_BUILD_COMMAND_RE = re.compile(
    r"(?i)\b(?:npm\s+(?:ci|install|run\s+build|test|run\s+test|run\s+lint)|"
    r"yarn\s+(?:install|build|test)|pnpm\s+(?:install|build|test)|"
    r"mvn\s+|gradle\s+|\./gradlew\s+|docker\s+build|docker\s+compose\s+build|"
    r"pytest|pip\s+install|poetry\s+(?:install|build)|python(?:\d+)?\s+-m\s+|"
    r"go\s+(?:build|test)|cargo\s+(?:build|test)|make\b|tsc\b|dotnet\s+(?:build|test))"
)
_DEPLOY_COMMAND_RE = re.compile(
    r"(?i)\b(?:docker\s+push|kubectl\s+(?:apply|set|rollout|delete)|"
    r"helm\s+(?:upgrade|install|deploy)|terraform\s+(?:apply|destroy)|"
    r"aws\s+(?:s3\s+sync|ecs\s+|eks\s+|lambda\s+update|deploy|codedeploy)|"
    r"az\s+(?:webapp|aks|deployment)|gcloud\s+(?:run\s+deploy|app\s+deploy)|"
    r"ssh\s+|scp\s+|rsync\s+|serverless\s+deploy|vercel\s+--prod|netlify\s+deploy)"
)

MAX_DISPLAY_YAML_CHARS = 24_000


def _extract_triggers(data: dict[str, Any]) -> list[str]:
    # YAML 1.1 parses bare `on:` as boolean True.
    raw_on = data.get("on", data.get(True))
    if isinstance(raw_on, str):
        return [raw_on]
    if isinstance(raw_on, list):
        return [str(item) for item in raw_on]
    if isinstance(raw_on, dict):
        return [str(key) for key in raw_on.keys()]
    return []


def _format_runs_on(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return None


def _extract_needs(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value]
    return []


def _classify_commands(
    run_block: str,
    build_commands: list[str],
    deploy_commands: list[str],
) -> None:
    for raw_line in run_block.splitlines():
        line = sanitize_text(raw_line.strip())
        if not line or line.startswith("#"):
            continue
        if _BUILD_COMMAND_RE.search(line) and line not in build_commands:
            build_commands.append(line[:240])
        if _DEPLOY_COMMAND_RE.search(line) and line not in deploy_commands:
            deploy_commands.append(line[:240])


def _collect_env_keys(mapping: Any, target: set[str]) -> None:
    if isinstance(mapping, dict):
        for key in mapping.keys():
            if isinstance(key, str) and key.strip():
                target.add(key.strip())


def parse_workflow_yaml(
    raw_yaml: str,
    workflow_path: str,
    source: str | None = None,
) -> tuple[str, WorkflowYamlMetadata]:
    """Parse workflow YAML into sanitized text and structured metadata without exposing secret values."""
    scan_report = SecretScanner().scan_and_redact(
        raw_yaml,
        source=source or workflow_path,
    )
    sanitized_yaml = scan_report.redacted_text
    if len(sanitized_yaml) > MAX_DISPLAY_YAML_CHARS:
        sanitized_yaml = (
            sanitized_yaml[:MAX_DISPLAY_YAML_CHARS]
            + "\n# ... workflow YAML truncated for size safety ..."
        )

    env_refs: set[str] = set(_ENV_REF_RE.findall(raw_yaml))
    secret_refs: set[str] = set(_SECRET_REF_RE.findall(raw_yaml))

    parsed: Any = None
    try:
        parsed = yaml.safe_load(raw_yaml)
    except yaml.YAMLError:
        parsed = None

    if not isinstance(parsed, dict):
        return (
            sanitized_yaml,
            WorkflowYamlMetadata(
                path=workflow_path,
                env_var_references=sorted(env_refs),
                secret_references=sorted(secret_refs),
            ),
        )

    _collect_env_keys(parsed.get("env"), env_refs)
    triggers = _extract_triggers(parsed)

    jobs_metadata: list[WorkflowJobInspection] = []
    job_dependencies: dict[str, list[str]] = {}
    steps_metadata: list[WorkflowStepInspection] = []
    actions_used: list[str] = []
    build_commands: list[str] = []
    deploy_commands: list[str] = []

    raw_jobs = parsed.get("jobs")
    if isinstance(raw_jobs, dict):
        for job_key, job_def in raw_jobs.items():
            if not isinstance(job_def, dict):
                continue
            job_id = str(job_key)
            _collect_env_keys(job_def.get("env"), env_refs)

            needs = _extract_needs(job_def.get("needs"))
            job_dependencies[job_id] = needs

            raw_steps = job_def.get("steps")
            step_list = raw_steps if isinstance(raw_steps, list) else []

            jobs_metadata.append(
                WorkflowJobInspection(
                    job_id=job_id,
                    name=str(job_def["name"]) if job_def.get("name") else None,
                    runs_on=_format_runs_on(job_def.get("runs-on")),
                    needs=needs,
                    steps_count=len(step_list),
                )
            )

            for idx, step in enumerate(step_list):
                if not isinstance(step, dict):
                    continue
                _collect_env_keys(step.get("env"), env_refs)

                uses = str(step["uses"]).strip() if isinstance(step.get("uses"), str) else None
                if uses and uses not in actions_used:
                    actions_used.append(uses)

                run_block = step.get("run") if isinstance(step.get("run"), str) else None
                preview: str | None = None
                if run_block:
                    _classify_commands(run_block, build_commands, deploy_commands)
                    first_line = sanitize_text(
                        next(
                            (ln.strip() for ln in run_block.splitlines() if ln.strip()),
                            "",
                        )
                    )
                    preview = first_line[:160] if first_line else None

                step_name = (
                    str(step["name"])
                    if step.get("name")
                    else uses or preview or f"Step {idx + 1}"
                )
                steps_metadata.append(
                    WorkflowStepInspection(
                        job_id=job_id,
                        name=step_name,
                        uses=uses,
                        command_preview=preview,
                    )
                )

    metadata = WorkflowYamlMetadata(
        path=workflow_path,
        triggers=triggers,
        jobs=jobs_metadata,
        job_dependencies=job_dependencies,
        steps=steps_metadata,
        actions_used=actions_used,
        env_var_references=sorted(env_refs),
        secret_references=sorted(secret_refs),
        build_commands=build_commands,
        deployment_commands=deploy_commands,
    )
    return sanitized_yaml, metadata


class WorkflowYamlInspector:
    """Fetches and inspects GitHub Actions workflow YAML files safely."""

    def __init__(self, client: GitHubClient) -> None:
        self._client = client

    async def inspect(
        self,
        owner: str,
        repo: str,
        workflow_path: str,
        ref: str | None = None,
    ) -> tuple[str, WorkflowYamlMetadata]:
        """Read and inspect a workflow file from .github/workflows/."""
        raw_yaml = await self._client.get_workflow_file_content(
            owner=owner,
            repo=repo,
            workflow_path=workflow_path,
            ref=ref,
        )
        return parse_workflow_yaml(
            raw_yaml,
            workflow_path=workflow_path,
            source=f"{owner}/{repo}:{workflow_path}",
        )
