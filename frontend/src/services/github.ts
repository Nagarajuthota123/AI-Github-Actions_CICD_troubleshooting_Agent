import axios from "axios";

import { apiClient } from "@/services/api";
import type {
  JobsResponse,
  RepositoriesResponse,
  WorkflowRunDetail,
  WorkflowRunsResponse,
  WorkflowsResponse,
} from "@/types/github";

export async function fetchRepositories(): Promise<RepositoriesResponse> {
  const { data } = await apiClient.get<RepositoriesResponse>(
    "/github/repositories",
  );
  return data;
}

export async function fetchWorkflows(
  owner: string,
  repo: string,
): Promise<WorkflowsResponse> {
  const { data } = await apiClient.get<WorkflowsResponse>(
    `/github/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/workflows`,
  );
  return data;
}

export async function fetchWorkflowRuns(
  owner: string,
  repo: string,
  workflowId?: number,
): Promise<WorkflowRunsResponse> {
  const { data } = await apiClient.get<WorkflowRunsResponse>(
    `/github/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/runs`,
    {
      params: workflowId ? { workflow_id: workflowId } : undefined,
    },
  );
  return data;
}

export async function fetchRunDetail(
  owner: string,
  repo: string,
  runId: number,
): Promise<WorkflowRunDetail> {
  const { data } = await apiClient.get<WorkflowRunDetail>(
    `/github/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/runs/${runId}`,
  );
  return data;
}

export async function fetchRunJobs(
  owner: string,
  repo: string,
  runId: number,
): Promise<JobsResponse> {
  const { data } = await apiClient.get<JobsResponse>(
    `/github/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/runs/${runId}/jobs`,
  );
  return data;
}

export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    return error.message || "Request failed.";
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "An unexpected error occurred.";
}
