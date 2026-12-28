import type { JobSummary } from "@/types/github";

export interface InvestigationRequest {
  owner: string;
  repo: string;
  run_id: number;
}

export interface JobClassification {
  successful_jobs: JobSummary[];
  failed_jobs: JobSummary[];
  cancelled_jobs: JobSummary[];
  skipped_jobs: JobSummary[];
  in_progress_jobs: JobSummary[];
}

export interface FailedStepInfo {
  job_id: number;
  job_name: string;
  step_number: number;
  step_name: string;
  conclusion: string;
  failure_message: string | null;
}

export interface ExtractedError {
  job_id: number;
  job_name: string;
  category: string;
  line_number: number;
  message: string;
  context: string[];
}

export interface JobLogEvidence {
  job_id: number;
  job_name: string;
  truncated: boolean;
  total_lines: number;
  error_count: number;
  log_excerpt: string;
  errors: ExtractedError[];
}

export interface WorkflowJobInspection {
  job_id: string;
  name: string | null;
  runs_on: string | null;
  needs: string[];
  steps_count: number;
}

export interface WorkflowYamlMetadata {
  path: string;
  triggers: string[];
  jobs: WorkflowJobInspection[];
  job_dependencies: Record<string, string[]>;
  actions_used: string[];
  env_var_references: string[];
  secret_references: string[];
  build_commands: string[];
  deployment_commands: string[];
}

export interface JobRunnerInfo {
  job_id: number;
  job_name: string;
  runner_os: string;
  runner_name: string | null;
  labels: string[];
  job_duration_seconds: number | null;
  job_duration: string | null;
  failed_step: string | null;
  execution_status: string;
}

export interface RunnerInformation {
  runner_os: string;
  runner_name: string | null;
  total_duration_seconds: number | null;
  total_duration: string | null;
  execution_status: string;
  failed_steps: string[];
  jobs: JobRunnerInfo[];
}

export interface InvestigationEvidence {
  repository: string;
  repository_full_name: string;
  workflow: string;
  run_id: number;
  run_status: string | null;
  run_conclusion: string | null;
  branch: string | null;
  html_url: string;
  failed_jobs: JobSummary[];
  failed_steps: FailedStepInfo[];
  logs: JobLogEvidence[];
  workflow_yaml: string;
  runner_information: RunnerInformation;
  job_summary: JobClassification;
  workflow_metadata: WorkflowYamlMetadata | null;
  extracted_errors: ExtractedError[];
  warnings: string[];
}

export interface DiagnosisResult {
  pipeline_status: string;
  failed_job: string | null;
  failed_step: string | null;
  root_cause: string;
  explanation: string;
  evidence: string[];
  suggested_fix: string[];
  corrected_configuration: string | null;
  confidence: number;
  confidence_reason: string;
  prevention: string[];
  cause_certainty: "confirmed" | "probable" | "unknown";
  confidence_tier: "high" | "medium" | "low";
  model: string | null;
}

export interface InvestigationResponse {
  status: string;
  investigation: InvestigationEvidence;
  diagnosis: DiagnosisResult | null;
  ai_error: string | null;
}
