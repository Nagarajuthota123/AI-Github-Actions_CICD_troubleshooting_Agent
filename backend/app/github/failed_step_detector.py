from app.github.job_inspector import FAILED_CONCLUSIONS
from app.schemas.github import JobSummary
from app.schemas.investigation import FailedStepInfo


class FailedStepDetector:
    """Identifies failed steps across GitHub Actions jobs."""

    def detect(self, jobs: list[JobSummary]) -> list[FailedStepInfo]:
        """Return all failed steps across the provided jobs."""
        failed_steps: list[FailedStepInfo] = []

        for job in jobs:
            job_failed_steps: list[FailedStepInfo] = []
            for step in job.steps:
                conclusion = (step.conclusion or "").lower()
                if conclusion in FAILED_CONCLUSIONS:
                    job_failed_steps.append(
                        FailedStepInfo(
                            job_id=job.id,
                            job_name=job.name,
                            step_number=step.number,
                            step_name=step.name,
                            conclusion=conclusion,
                        )
                    )

            if job_failed_steps:
                failed_steps.extend(job_failed_steps)
            elif (job.conclusion or "").lower() in FAILED_CONCLUSIONS:
                # Handle job-level failures (e.g., startup failure or timeout without a failed step).
                failed_steps.append(
                    FailedStepInfo(
                        job_id=job.id,
                        job_name=job.name,
                        step_number=0,
                        step_name="Job execution",
                        conclusion=(job.conclusion or "failure").lower(),
                        failure_message=f"Job ended with conclusion '{job.conclusion}'.",
                    )
                )

        return failed_steps
