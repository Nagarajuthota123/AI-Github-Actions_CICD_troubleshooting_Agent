"use client";

import { useState } from "react";

import { ConclusionBadge } from "@/components/ConclusionBadge";
import type { InvestigationEvidence } from "@/types/investigation";

interface InvestigationPanelProps {
  evidence: InvestigationEvidence;
}

export function InvestigationPanel({ evidence }: InvestigationPanelProps) {
  const [showRawYaml, setShowRawYaml] = useState(false);

  const summary = evidence.job_summary;
  const runner = evidence.runner_information;
  const wf = evidence.workflow_metadata;

  const isEmptyResult =
    evidence.failed_jobs.length === 0 &&
    evidence.failed_steps.length === 0 &&
    evidence.logs.length === 0 &&
    evidence.extracted_errors.length === 0;

  return (
    <section
      id="investigation-results"
      className="rounded-2xl border border-slate-800 bg-[#111827] p-6 shadow-xl shadow-black/20"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-100">
            Collected Evidence
          </h2>
          <p className="mt-0.5 text-xs text-slate-400">
            {evidence.repository_full_name} · {evidence.workflow} (#
            {evidence.run_id})
          </p>
        </div>

        <ConclusionBadge
          status={evidence.run_status}
          conclusion={evidence.run_conclusion}
        />
      </div>

      {evidence.warnings.length > 0 && (
        <div className="mt-4 space-y-1 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
          {evidence.warnings.map((warning, index) => (
            <p key={index}>{warning}</p>
          ))}
        </div>
      )}

      {/* Job counts */}
      <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-5">
        {[
          { label: "Failed", count: summary.failed_jobs.length, tone: "text-rose-300" },
          { label: "Passed", count: summary.successful_jobs.length, tone: "text-emerald-300" },
          { label: "Cancelled", count: summary.cancelled_jobs.length, tone: "text-slate-300" },
          { label: "Skipped", count: summary.skipped_jobs.length, tone: "text-slate-400" },
          { label: "In Progress", count: summary.in_progress_jobs.length, tone: "text-amber-300" },
        ].map((item) => (
          <div
            key={item.label}
            className="rounded-lg border border-slate-800 bg-[#0b1120] px-3 py-2 text-center"
          >
            <div className={`text-lg font-semibold ${item.tone}`}>
              {item.count}
            </div>
            <div className="text-[11px] text-slate-400">{item.label}</div>
          </div>
        ))}
      </div>

      {isEmptyResult && (
        <div className="mt-4 rounded-xl border border-dashed border-slate-700 bg-[#0b1120]/60 px-4 py-5 text-center">
          <p className="text-sm font-medium text-slate-200">
            No failure evidence found in this run
          </p>
          <p className="mt-1 text-xs text-slate-400">
            This workflow run did not report failed jobs, failed steps, or error
            logs. Select a failed run to collect troubleshooting evidence.
          </p>
        </div>
      )}

      {/* Runner info */}
      <div className="mt-5 rounded-xl border border-slate-800 bg-[#0b1120] p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
          Runner Environment
        </h3>
        <dl className="mt-2.5 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
          <div>
            <dt className="text-[11px] text-slate-500">OS</dt>
            <dd className="font-medium text-slate-200">{runner.runner_os}</dd>
          </div>
          <div>
            <dt className="text-[11px] text-slate-500">Runner</dt>
            <dd className="truncate font-medium text-slate-200">
              {runner.runner_name || "—"}
            </dd>
          </div>
          <div>
            <dt className="text-[11px] text-slate-500">Duration</dt>
            <dd className="font-medium text-slate-200">
              {runner.total_duration || "—"}
            </dd>
          </div>
          <div>
            <dt className="text-[11px] text-slate-500">Status</dt>
            <dd className="font-medium capitalize text-slate-200">
              {runner.execution_status.replace(/_/g, " ")}
            </dd>
          </div>
        </dl>
      </div>

      {/* Failed steps */}
      {evidence.failed_steps.length > 0 && (
        <div className="mt-5">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Failed Steps ({evidence.failed_steps.length})
          </h3>
          <ul className="mt-2 space-y-2">
            {evidence.failed_steps.map((step) => (
              <li
                key={`${step.job_id}-${step.step_number}`}
                className="rounded-lg border border-rose-500/30 bg-rose-500/[0.06] p-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-medium text-slate-100">
                    {step.job_name} · Step {step.step_number}: {step.step_name}
                  </span>
                  <ConclusionBadge status={null} conclusion={step.conclusion} />
                </div>
                {step.failure_message && (
                  <p className="mt-1.5 font-mono text-xs text-rose-300">
                    {step.failure_message}
                  </p>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Sanitized log excerpts */}
      {evidence.logs.length > 0 && (
        <div className="mt-5">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Sanitized Log Excerpts
          </h3>
          <div className="mt-2 space-y-3">
            {evidence.logs.map((jobLog) => (
              <div
                key={jobLog.job_id}
                className="overflow-hidden rounded-xl border border-slate-800"
              >
                <div className="flex items-center justify-between bg-slate-800/80 px-3 py-2 text-xs font-medium text-slate-200">
                  <span>{jobLog.job_name}</span>
                  <span className="text-slate-400">
                    {jobLog.total_lines} lines
                    {jobLog.truncated ? " (focused excerpt)" : ""}
                  </span>
                </div>
                <pre className="max-h-64 overflow-auto bg-[#070b14] p-3 font-mono text-xs leading-relaxed text-slate-200">
                  {jobLog.log_excerpt || "No log output available."}
                </pre>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Workflow YAML summary */}
      {wf && (
        <div className="mt-5 rounded-xl border border-slate-800 bg-[#0b1120] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                Workflow YAML Summary
              </h3>
              <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                {wf.path}
              </p>
            </div>
            {evidence.workflow_yaml && (
              <button
                type="button"
                onClick={() => setShowRawYaml((prev) => !prev)}
                className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:bg-slate-700"
              >
                {showRawYaml ? "Hide YAML" : "View Sanitized YAML"}
              </button>
            )}
          </div>

          <div className="mt-3 grid gap-2.5 text-xs sm:grid-cols-2">
            <div>
              <span className="font-medium text-slate-400">Triggers:</span>{" "}
              <span className="text-slate-200">
                {wf.triggers.length > 0 ? wf.triggers.join(", ") : "—"}
              </span>
            </div>
            <div>
              <span className="font-medium text-slate-400">Actions:</span>{" "}
              <span className="font-mono text-slate-300">
                {wf.actions_used.length > 0 ? wf.actions_used.join(", ") : "—"}
              </span>
            </div>
            <div>
              <span className="font-medium text-slate-400">Env Refs:</span>{" "}
              <span className="font-mono text-slate-300">
                {wf.env_var_references.length > 0
                  ? wf.env_var_references.join(", ")
                  : "—"}
              </span>
            </div>
            <div>
              <span className="font-medium text-slate-400">Secret Refs:</span>{" "}
              <span className="font-mono text-slate-300">
                {wf.secret_references.length > 0
                  ? wf.secret_references.join(", ")
                  : "—"}
              </span>
            </div>
          </div>

          {showRawYaml && evidence.workflow_yaml && (
            <pre className="mt-3 max-h-72 overflow-auto rounded-lg border border-slate-800 bg-[#070b14] p-3 font-mono text-xs text-slate-200">
              {evidence.workflow_yaml}
            </pre>
          )}
        </div>
      )}
    </section>
  );
}
