export interface RepositoryOut {
  id: number;
  owner: string;
  name: string;
  full_name: string;
  created_at: string;
}

export interface DiagnosisOut {
  id: number;
  investigation_id: number;
  failed_job: string | null;
  failed_step: string | null;
  root_cause: string;
  explanation: string;
  suggested_fix: string[];
  confidence: number;
  prevention: string[];
  created_at: string;
}

export interface InvestigationLogOut {
  id: number;
  investigation_id: number;
  log_excerpt: string;
  error_type: string | null;
  created_at: string;
}

export interface InvestigationHistoryItem {
  id: number;
  repository_id: number;
  repository: RepositoryOut;
  workflow_name: string;
  run_id: number;
  branch: string | null;
  commit_sha: string | null;
  status: string;
  created_at: string;
  diagnosis: DiagnosisOut | null;
}

export interface InvestigationHistoryDetail extends InvestigationHistoryItem {
  logs: InvestigationLogOut[];
}

export interface HistoryListResponse {
  investigations: InvestigationHistoryItem[];
  total: number;
}

export interface DeleteHistoryResponse {
  status: string;
  id: number;
}
