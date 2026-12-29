"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { DiagnosisPanel } from "@/components/DiagnosisPanel";
import {
  GitHubExplorer,
  type SelectedPipeline,
} from "@/components/GitHubExplorer";
import { HistoryPanel } from "@/components/HistoryPanel";
import { InvestigationPanel } from "@/components/InvestigationPanel";
import { InvestigationProgress } from "@/components/InvestigationProgress";
import { StatusBadge } from "@/components/StatusBadge";
import { useHealthCheck } from "@/hooks/useHealthCheck";
import { useLLMSettings } from "@/hooks/useLLMSettings";
import { runInvestigation } from "@/services/investigation";
import { formatFriendlyError } from "@/utils/errors";

export default function HomePage() {
  const queryClient = useQueryClient();
  const { data, isLoading, isError } = useHealthCheck();
  const llmSettingsQuery = useLLMSettings();
  const [selection, setSelection] = useState<SelectedPipeline>({
    fullName: null,
    workflowId: null,
    runId: null,
  });

  const investigationMutation = useMutation({
    mutationFn: runInvestigation,
    onSuccess: (response) => {
      queryClient.invalidateQueries({ queryKey: ["history"] });
      setTimeout(() => {
        const targetId = response.diagnosis
          ? "diagnosis-results"
          : "investigation-results";
        document
          .getElementById(targetId)
          ?.scrollIntoView({ behavior: "smooth" });
      }, 60);
    },
  });

  const isHealthy = data?.status === "healthy";
  const statusTone = isError
    ? "offline"
    : isLoading || !isHealthy
      ? "pending"
      : "ready";

  const statusLabel = isError
    ? "Backend Unreachable"
    : isLoading
      ? "Checking System..."
      : isHealthy
        ? "System Ready"
        : "System Initializing";

  function handleInvestigateClick() {
    if (!selection.fullName || !selection.runId) {
      document
        .getElementById("github-explorer")
        ?.scrollIntoView({ behavior: "smooth" });
      return;
    }

    const [owner, repo] = selection.fullName.split("/");
    if (!owner || !repo) {
      return;
    }

    investigationMutation.mutate({
      owner,
      repo,
      run_id: selection.runId,
    });
  }

  const progressPhase = investigationMutation.isPending
    ? "loading"
    : investigationMutation.isError
      ? "error"
      : investigationMutation.data?.status === "partial"
        ? "partial"
        : investigationMutation.data?.status === "success"
          ? "success"
          : null;

  return (
    <div className="min-h-screen bg-[#0b1120] text-slate-200">
      {/* Header */}
      <header className="border-b border-slate-800/90 bg-[#0d1424]/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-5">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
              AI CI/CD Troubleshooting Agent
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Understand and troubleshoot GitHub Actions pipeline failures with
              AI.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <StatusBadge label={statusLabel} tone={statusTone} />
            <Link
              href="/settings"
              className="rounded-lg border border-slate-700 bg-slate-800/80 px-3.5 py-2 text-xs font-medium text-slate-200 transition hover:bg-slate-700"
            >
              {llmSettingsQuery.data?.active
                ? `LLM: ${llmSettingsQuery.data.active.provider} / ${llmSettingsQuery.data.active.model}`
                : "LLM Settings"}
            </Link>
            <button
              type="button"
              onClick={handleInvestigateClick}
              disabled={investigationMutation.isPending || !selection.runId}
              className="inline-flex items-center justify-center rounded-lg bg-sky-500 px-5 py-2.5 text-sm font-semibold text-slate-950 shadow-sm transition hover:bg-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-400/50 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400"
            >
              {investigationMutation.isPending
                ? "Investigating..."
                : "Investigate Pipeline"}
            </button>
          </div>
        </div>
      </header>

      {/* Main Responsive Layout */}
      <main className="mx-auto grid max-w-7xl gap-6 px-6 py-8 lg:grid-cols-12">
        {/* Primary Troubleshooting Workspace */}
        <div className="space-y-6 lg:col-span-8">
          <GitHubExplorer
            selection={selection}
            onChange={(next) => {
              setSelection(next);
              if (
                next.fullName !== selection.fullName ||
                next.runId !== selection.runId
              ) {
                investigationMutation.reset();
              }
            }}
          />

          {/* Bottom inline action bar for convenience after picking a run */}
          {selection.runId && !investigationMutation.isPending && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-[#111827] px-5 py-3.5">
              <p className="text-xs text-slate-300">
                Ready to investigate{" "}
                <span className="font-mono font-medium text-sky-300">
                  {selection.fullName}
                </span>{" "}
                run{" "}
                <span className="font-mono font-medium text-sky-300">
                  #{selection.runId}
                </span>
              </p>
              <button
                type="button"
                onClick={handleInvestigateClick}
                className="rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-sky-400"
              >
                Investigate Pipeline
              </button>
            </div>
          )}

          {progressPhase && (
            <InvestigationProgress
              phase={progressPhase}
              errorMessage={
                investigationMutation.isError
                  ? formatFriendlyError(investigationMutation.error, "github")
                  : null
              }
            />
          )}

          {investigationMutation.data?.diagnosis && (
            <DiagnosisPanel diagnosis={investigationMutation.data.diagnosis} />
          )}

          {investigationMutation.data?.ai_error && (
            <section className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200">
              <p className="font-semibold text-amber-100">
                AI Reasoning Unavailable
              </p>
              <p className="mt-1">{investigationMutation.data.ai_error}</p>
              <p className="mt-1 text-amber-300/80">
                Collected GitHub Actions evidence is still displayed below.
              </p>
            </section>
          )}

          {investigationMutation.data?.investigation && (
            <InvestigationPanel
              evidence={investigationMutation.data.investigation}
            />
          )}
        </div>

        {/* Right History Column */}
        <div className="lg:col-span-4">
          <HistoryPanel />
        </div>
      </main>
    </div>
  );
}
