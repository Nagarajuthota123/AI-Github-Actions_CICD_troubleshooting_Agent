"use client";

import { useQuery } from "@tanstack/react-query";

import {
  fetchRepositories,
  fetchRunDetail,
  fetchRunJobs,
  fetchWorkflowRuns,
  fetchWorkflows,
} from "@/services/github";
import type {
  JobsResponse,
  RepositoriesResponse,
  WorkflowRunDetail,
  WorkflowRunsResponse,
  WorkflowsResponse,
} from "@/types/github";

export function useRepositories() {
  return useQuery<RepositoriesResponse>({
    queryKey: ["github", "repositories"],
    queryFn: fetchRepositories,
    staleTime: 60_000,
    retry: 0,
  });
}

export function useWorkflows(owner: string | null, repo: string | null) {
  return useQuery<WorkflowsResponse>({
    queryKey: ["github", "workflows", owner, repo],
    queryFn: () => fetchWorkflows(owner!, repo!),
    enabled: Boolean(owner && repo),
    staleTime: 60_000,
    retry: 0,
  });
}

export function useWorkflowRuns(
  owner: string | null,
  repo: string | null,
  workflowId: number | null,
) {
  return useQuery<WorkflowRunsResponse>({
    queryKey: ["github", "runs", owner, repo, workflowId ?? "all"],
    queryFn: () => fetchWorkflowRuns(owner!, repo!, workflowId ?? undefined),
    enabled: Boolean(owner && repo),
    staleTime: 30_000,
    retry: 0,
  });
}

export function useRunDetail(
  owner: string | null,
  repo: string | null,
  runId: number | null,
) {
  return useQuery<WorkflowRunDetail>({
    queryKey: ["github", "run-detail", owner, repo, runId],
    queryFn: () => fetchRunDetail(owner!, repo!, runId!),
    enabled: Boolean(owner && repo && runId),
    staleTime: 60_000,
    retry: 0,
  });
}

export function useRunJobs(
  owner: string | null,
  repo: string | null,
  runId: number | null,
) {
  return useQuery<JobsResponse>({
    queryKey: ["github", "jobs", owner, repo, runId],
    queryFn: () => fetchRunJobs(owner!, repo!, runId!),
    enabled: Boolean(owner && repo && runId),
    staleTime: 30_000,
    retry: 0,
  });
}
