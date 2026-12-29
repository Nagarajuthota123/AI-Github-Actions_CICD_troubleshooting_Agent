"use client";

import { useMemo, useState } from "react";

import { ConclusionBadge } from "@/components/ConclusionBadge";
import {
  useRepositories,
  useRunDetail,
  useRunJobs,
  useWorkflowRuns,
  useWorkflows,
} from "@/hooks/useGitHub";
import { formatFriendlyError, formatTimestamp } from "@/utils/errors";

export interface SelectedPipeline {
  fullName: string | null;
  workflowId: number | null;
  runId: number | null;
}

interface GitHubExplorerProps {
  selection: SelectedPipeline;
  onChange: (next: SelectedPipeline) => void;
}

const FAILED_CONCLUSIONS = new Set([
  "failure",
  "timed_out",
  "startup_failure",
  "action_required",
]);

function isFailedRun(conclusion: string | null): boolean {
  return Boolean(
    conclusion && FAILED_CONCLUSIONS.has(conclusion.toLowerCase()),
  );
}

function splitFullName(fullName: string | null): {
  owner: string | null;
  repo: string | null;
} {
  if (!fullName) {
    return { owner: null, repo: null };
  }
  const [owner, repo] = fullName.split("/");
  if (!owner || !repo) {
    return { owner: null, repo: null };
  }
  return { owner, repo };
}

export function GitHubExplorer({ selection, onChange }: GitHubExplorerProps) {
  const [runFilter, setRunFilter] = useState<"all" | "failed">("all");
  const { owner, repo } = splitFullName(selection.fullName);

  const reposQuery = useRepositories();
  const workflowsQuery = useWorkflows(owner, repo);
  const runsQuery = useWorkflowRuns(owner, repo, selection.workflowId);
  const runDetailQuery = useRunDetail(owner, repo, selection.runId);
  const jobsQuery = useRunJobs(owner, repo, selection.runId);

  const selectedWorkflow = useMemo(
    () =>
      workflowsQuery.data?.workflows.find(
        (workflow) => workflow.id === selection.workflowId,
      ) ?? null,
    [workflowsQuery.data, selection.workflowId],
  );

  const allRuns = runsQuery.data?.runs ?? [];
  const failedCount = useMemo(
    () => allRuns.filter((run) => isFailedRun(run.conclusion)).length,
    [allRuns],
  );

  // Show failed runs prominently at the top when viewing all runs.
  const displayedRuns = useMemo(() => {
    const filtered =
      runFilter === "failed"
        ? allRuns.filter((run) => isFailedRun(run.conclusion))
        : allRuns;

    return [...filtered].sort((a, b) => {
      const aFailed = isFailedRun(a.conclusion) ? 0 : 1;
      const bFailed = isFailedRun(b.conclusion) ? 0 : 1;
      if (aFailed !== bFailed) {
        return aFailed - bFailed;
      }
      return b.id - a.id;
    });
  }, [allRuns, runFilter]);

  const selectedRun = useMemo(
    () => allRuns.find((run) => run.id === selection.runId) ?? null,
    [allRuns, selection.runId],
  );

  return (
    <section
      id="github-explorer"
      className="rounded-2xl border border-slate-800 bg-[#111827] p-6 shadow-xl shadow-black/20"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-100">
            Pipeline Selection
          </h2>
          <p className="mt-0.5 text-xs text-slate-400">
            Connect to a repository, pick a workflow, and select a run to
            investigate.
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            reposQuery.refetch();
            if (owner && repo) {
              workflowsQuery.refetch();
              runsQuery.refetch();
            }
            if (owner && repo && selection.runId) {
              runDetailQuery.refetch();
              jobsQuery.refetch();
            }
          }}
          className="rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-700"
        >
          Refresh GitHub
        </button>
      </div>

      {/* Repository & Workflow selectors */}
      <div className="mt-5 grid gap-4 md:grid-cols-2">
        <div>
          <label
            htmlFor="repository-select"
            className="block text-xs font-semibold uppercase tracking-wide text-slate-400"
          >
            1. Repository
          </label>
          <select
            id="repository-select"
            value={selection.fullName ?? ""}
            onChange={(event) => {
              const value = event.target.value || null;
              setRunFilter("all");
              onChange({ fullName: value, workflowId: null, runId: null });
            }}
            disabled={reposQuery.isLoading || reposQuery.isError}
            className="mt-1.5 block w-full rounded-lg border border-slate-700 bg-[#0b1120] px-3 py-2.5 text-sm text-slate-100 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20 disabled:opacity-50"
          >
            <option value="">
              {reposQuery.isLoading
                ? "Loading repositories..."
                : "Select a repository"}
            </option>
            {reposQuery.data?.repositories.map((repository) => (
              <option key={repository.full_name} value={repository.full_name}>
                {repository.full_name}
                {repository.private ? " (Private)" : " (Public)"}
              </option>
            ))}
          </select>

          {reposQuery.isError && (
            <p className="mt-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
              {formatFriendlyError(reposQuery.error, "github")}
            </p>
          )}
        </div>

        <div>
          <label
            htmlFor="workflow-select"
            className="block text-xs font-semibold uppercase tracking-wide text-slate-400"
          >
            2. Workflow
          </label>
          <select
            id="workflow-select"
            value={selection.workflowId ?? ""}
            onChange={(event) => {
              const raw = event.target.value;
              onChange({
                fullName: selection.fullName,
                workflowId: raw ? Number(raw) : null,
                runId: null,
              });
            }}
            disabled={!owner || !repo || workflowsQuery.isLoading}
            className="mt-1.5 block w-full rounded-lg border border-slate-700 bg-[#0b1120] px-3 py-2.5 text-sm text-slate-100 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20 disabled:opacity-50"
          >
            <option value="">
              {!owner
                ? "Select a repository first"
                : workflowsQuery.isLoading
                  ? "Loading workflows..."
                  : "All workflows"}
            </option>
            {workflowsQuery.data?.workflows.map((workflow) => (
              <option key={workflow.id} value={workflow.id}>
                {workflow.name} ({workflow.state})
              </option>
            ))}
          </select>

          {selectedWorkflow && (
            <p className="mt-1.5 truncate font-mono text-[11px] text-slate-400">
              {selectedWorkflow.path}
            </p>
          )}

          {workflowsQuery.isError && (
            <p className="mt-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
              {formatFriendlyError(workflowsQuery.error, "github")}
            </p>
          )}
        </div>
      </div>

      {/* Workflow runs */}
      <div className="mt-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            3. Workflow Runs
          </h3>

          {owner && repo && !runsQuery.isLoading && (
            <div className="inline-flex items-center rounded-lg border border-slate-700 bg-[#0b1120] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setRunFilter("all")}
                className={`rounded-md px-2.5 py-1 font-medium transition ${
                  runFilter === "all"
                    ? "bg-slate-700 text-slate-100"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                All ({allRuns.length})
              </button>
              <button
                type="button"
                onClick={() => setRunFilter("failed")}
                className={`rounded-md px-2.5 py-1 font-medium transition ${
                  runFilter === "failed"
                    ? "bg-rose-500/25 text-rose-200"
                    : "text-slate-400 hover:text-rose-200"
                }`}
              >
                Failed ({failedCount})
              </button>
            </div>
          )}
        </div>

        {!owner || !repo ? (
          <p className="mt-3 rounded-xl border border-dashed border-slate-700 bg-[#0b1120]/60 px-4 py-6 text-center text-xs text-slate-400">
            Select a GitHub repository above to view recent workflow runs.
          </p>
        ) : runsQuery.isLoading ? (
          <p className="mt-3 rounded-xl border border-slate-800 bg-[#0b1120]/60 px-4 py-6 text-center text-xs text-slate-400">
            Loading workflow runs...
          </p>
        ) : runsQuery.isError ? (
          <p className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
            {formatFriendlyError(runsQuery.error, "github")}
          </p>
        ) : displayedRuns.length === 0 ? (
          <div className="mt-3 rounded-xl border border-dashed border-slate-700 bg-[#0b1120]/60 px-4 py-6 text-center">
            <p className="text-sm font-medium text-slate-200">
              {runFilter === "failed"
                ? "No failed workflow runs found"
                : "No workflow runs found"}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {runFilter === "failed"
                ? "All retrieved runs passed or are still running. Switch to All to inspect them."
                : "This repository or workflow does not have any workflow runs yet."}
            </p>
          </div>
        ) : (
          <div className="mt-3 max-h-80 space-y-2 overflow-y-auto pr-1">
            {displayedRuns.map((run) => {
              const failed = isFailedRun(run.conclusion);
              const selected = selection.runId === run.id;

              return (
                <div
                  key={run.id}
                  className={`rounded-xl border border-l-4 p-3.5 transition ${
                    selected
                      ? "border-sky-500/70 border-l-sky-400 bg-sky-500/10"
                      : failed
                        ? "border-rose-500/30 border-l-rose-500 bg-rose-500/[0.06] hover:border-rose-400/50"
                        : "border-slate-800 border-l-slate-600 bg-[#0b1120]/70 hover:border-slate-700"
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        onChange({
                          fullName: selection.fullName,
                          workflowId: selection.workflowId,
                          runId: run.id,
                        })
                      }
                      className="flex-1 text-left"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        {run.run_number != null && (
                          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs font-semibold text-sky-300">
                            Build #{run.run_number}
                          </span>
                        )}
                        <span className="text-sm font-medium text-slate-100">
                          {run.name}
                        </span>
                        <ConclusionBadge
                          status={run.status}
                          conclusion={run.conclusion}
                        />
                        <span className="font-mono text-[11px] text-slate-500">
                          Run ID: {run.id}
                        </span>
                      </div>

                      <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-400">
                        <span>
                          Branch:{" "}
                          <span className="font-mono text-slate-300">
                            {run.branch || "—"}
                          </span>
                        </span>
                        <span>
                          Status:{" "}
                          <span className="capitalize text-slate-300">
                            {(run.status || "unknown").replace(/_/g, " ")}
                          </span>
                        </span>
                        {selected && runDetailQuery.data?.created_at && (
                          <span>
                            Created:{" "}
                            <span className="text-slate-300">
                              {formatTimestamp(runDetailQuery.data.created_at)}
                            </span>
                          </span>
                        )}
                      </div>
                    </button>

                    {run.html_url && (
                      <a
                        href={run.html_url}
                        target="_blank"
                        rel="noreferrer"
                        className="shrink-0 rounded-md border border-slate-700 px-2.5 py-1 text-[11px] font-medium text-slate-300 transition hover:bg-slate-800 hover:text-white"
                      >
                        GitHub ↗
                      </a>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Selected Run Jobs preview */}
      {selectedRun && (
        <div className="mt-5 rounded-xl border border-slate-800 bg-[#0b1120] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                Selected Run Jobs —{" "}
                {selectedRun.run_number != null
                  ? `Build #${selectedRun.run_number} (Run ID: ${selectedRun.id})`
                  : `#${selectedRun.id}`}
              </h4>
              {runDetailQuery.data?.created_at && (
                <p className="mt-0.5 text-[11px] text-slate-500">
                  Created {formatTimestamp(runDetailQuery.data.created_at)}
                  {runDetailQuery.data.head_sha
                    ? ` · Commit ${runDetailQuery.data.head_sha.slice(0, 7)}`
                    : ""}
                </p>
              )}
            </div>
            <ConclusionBadge
              status={selectedRun.status}
              conclusion={selectedRun.conclusion}
            />
          </div>

          {jobsQuery.isLoading && (
            <p className="mt-2 text-xs text-slate-400">Loading jobs...</p>
          )}
          {jobsQuery.isError && (
            <p className="mt-2 text-xs text-amber-300">
              {formatFriendlyError(jobsQuery.error, "github")}
            </p>
          )}
          {!jobsQuery.isLoading &&
            !jobsQuery.isError &&
            jobsQuery.data &&
            jobsQuery.data.jobs.length > 0 && (
              <ul className="mt-3 grid gap-2 sm:grid-cols-2">
                {jobsQuery.data.jobs.map((job) => (
                  <li
                    key={job.id}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-800 bg-[#111827] px-3 py-2 text-xs"
                  >
                    <span className="truncate font-medium text-slate-200">
                      {job.name}
                    </span>
                    <ConclusionBadge
                      status={job.status}
                      conclusion={job.conclusion}
                    />
                  </li>
                ))}
              </ul>
            )}
        </div>
      )}
    </section>
  );
}
