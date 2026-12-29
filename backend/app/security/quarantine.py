from app.core.security import audit_log
from app.schemas.investigation import JobLogEvidence, QuarantineRecordOut
from app.security.injection_detector import PromptInjectionDetector

QUARANTINE_LOG_PLACEHOLDER = (
    "[QUARANTINED: suspicious or malformed log content isolated before AI processing]"
)
QUARANTINE_YAML_PLACEHOLDER = (
    "# [QUARANTINED: suspicious workflow YAML content isolated before AI processing]"
)


class QuarantineManager:
    """Isolates malformed or prompt-injection-flagged logs and YAML before LLM analysis."""

    def __init__(self, detector: PromptInjectionDetector | None = None) -> None:
        self._detector = detector or PromptInjectionDetector()

    def process_job_logs(
        self,
        owner: str,
        repo: str,
        logs: list[JobLogEvidence],
    ) -> tuple[list[JobLogEvidence], list[QuarantineRecordOut]]:
        """Inspect job logs and quarantine any rejected or high-risk injection payloads."""
        processed: list[JobLogEvidence] = []
        records: list[QuarantineRecordOut] = []

        for job_log in logs:
            if job_log.validation_status == "rejected":
                reason = (
                    job_log.validation_warnings[0]
                    if job_log.validation_warnings
                    else "Log failed zero-trust format/encoding validation."
                )
                record = QuarantineRecordOut(
                    artifact_type="job_log",
                    artifact_id=f"job:{job_log.job_id}",
                    reason=reason,
                    risk_level="high",
                    signals=["validation_rejected"],
                )
                records.append(record)
                audit_log(
                    "artifact_quarantined",
                    target=f"{owner}/{repo}:job:{job_log.job_id}",
                    outcome="quarantined",
                    reason=reason,
                    risk_level="high",
                )
                processed.append(
                    job_log.model_copy(
                        update={
                            "log_excerpt": QUARANTINE_LOG_PLACEHOLDER,
                            "errors": [],
                            "error_count": 0,
                            "quarantined": True,
                            "quarantine_reason": reason,
                        }
                    )
                )
                continue

            detection = self._detector.analyze(job_log.log_excerpt)
            if detection.should_quarantine:
                reason = (
                    "Quarantined due to detected prompt-injection signals: "
                    + ", ".join(detection.signals_detected)
                )
                record = QuarantineRecordOut(
                    artifact_type="job_log",
                    artifact_id=f"job:{job_log.job_id}",
                    reason=reason,
                    risk_level=detection.risk_level,
                    signals=detection.signals_detected,
                )
                records.append(record)
                audit_log(
                    "artifact_quarantined",
                    target=f"{owner}/{repo}:job:{job_log.job_id}",
                    outcome="quarantined",
                    risk_level=detection.risk_level,
                    signals=",".join(detection.signals_detected),
                )
                processed.append(
                    job_log.model_copy(
                        update={
                            "log_excerpt": QUARANTINE_LOG_PLACEHOLDER,
                            "errors": [],
                            "error_count": 0,
                            "quarantined": True,
                            "quarantine_reason": reason,
                        }
                    )
                )
            else:
                processed.append(
                    job_log.model_copy(
                        update={"log_excerpt": detection.normalized_text}
                    )
                )

        return processed, records

    def process_workflow_yaml(
        self,
        owner: str,
        repo: str,
        workflow_yaml: str,
    ) -> tuple[str, QuarantineRecordOut | None]:
        """Inspect workflow YAML and quarantine if high-risk injection signals are found."""
        if not workflow_yaml:
            return "", None

        detection = self._detector.analyze(workflow_yaml)
        if detection.should_quarantine:
            reason = (
                "Workflow YAML quarantined due to prompt-injection signals: "
                + ", ".join(detection.signals_detected)
            )
            record = QuarantineRecordOut(
                artifact_type="workflow_yaml",
                artifact_id="workflow_yaml",
                reason=reason,
                risk_level=detection.risk_level,
                signals=detection.signals_detected,
            )
            audit_log(
                "artifact_quarantined",
                target=f"{owner}/{repo}:workflow_yaml",
                outcome="quarantined",
                risk_level=detection.risk_level,
                signals=",".join(detection.signals_detected),
            )
            return QUARANTINE_YAML_PLACEHOLDER, record

        return detection.normalized_text, None
