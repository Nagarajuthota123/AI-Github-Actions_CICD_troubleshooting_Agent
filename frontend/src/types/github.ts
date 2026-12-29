export interface RepositorySummary {
  name: string;
  full_name: string;
  private: boolean;
}

export interface RepositoriesResponse {
  repositories: RepositorySummary[];
}

export interface WorkflowSummary {
  id: number;
  name: string;
  path: string;
  state: string;
}

export interface WorkflowsResponse {
  workflows: WorkflowSummary[];
}

export interface WorkflowRunSummary {
  id: number;
  run_number?: number | null;
  name: string;
  status: string | null;
  conclusion: string | null;
  branch: string | null;
  html_url: string;
}

export interface WorkflowRunDetail extends WorkflowRunSummary {
  workflow_id: number | null;
  path: string | null;
  run_number: number | null;
  run_attempt: number | null;
  event: string | null;
  head_sha: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface WorkflowRunsResponse {
  runs: WorkflowRunSummary[];
}

export interface JobStepSummary {
  number: number;
  name: string;
  status: string | null;
  conclusion: string | null;
}

export interface JobSummary {
  id: number;
  name: string;
  status: string | null;
  conclusion: string | null;
  started_at: string | null;
  completed_at: string | null;
  html_url: string | null;
  steps: JobStepSummary[];
}

export interface JobsResponse {
  jobs: JobSummary[];
}
