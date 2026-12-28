"use client";

import { useState } from "react";

import type { DiagnosisResult } from "@/types/investigation";

interface DiagnosisPanelProps {
  diagnosis: DiagnosisResult;
}

const confidenceBadgeStyles: Record<
  DiagnosisResult["confidence_tier"],
  string
> = {
  high: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  medium: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  low: "border-slate-600 bg-slate-800 text-slate-300",
};

const confidenceBarStyles: Record<DiagnosisResult["confidence_tier"], string> =
  {
    high: "bg-emerald-400",
    medium: "bg-amber-400",
    low: "bg-slate-400",
  };

const certaintyLabels: Record<DiagnosisResult["cause_certainty"], string> = {
  confirmed: "Confirmed Root Cause",
  probable: "Probable Cause",
  unknown: "Unknown Cause",
};

export function DiagnosisPanel({ diagnosis }: DiagnosisPanelProps) {
  const [copied, setCopied] = useState(false);

  async function handleCopyConfig() {
    if (!diagnosis.corrected_configuration) {
      return;
    }
    try {
      await navigator.clipboard.writeText(diagnosis.corrected_configuration);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <section
      id="diagnosis-results"
      className="rounded-2xl border border-slate-700 bg-[#111827] p-6 shadow-xl shadow-black/25"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">
            AI Diagnosis
          </h2>
          <p className="mt-0.5 text-xs text-slate-400">
            {certaintyLabels[diagnosis.cause_certainty]}
            {diagnosis.model ? ` · Local Ollama (${diagnosis.model})` : ""}
          </p>
        </div>

        <span
          className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-semibold ${confidenceBadgeStyles[diagnosis.confidence_tier]}`}
        >
          {diagnosis.confidence}% confidence · {diagnosis.confidence_tier}
        </span>
      </div>

      {/* Confidence meter */}
      <div className="mt-4">
        <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
          <div
            className={`h-full rounded-full transition-all ${confidenceBarStyles[diagnosis.confidence_tier]}`}
            style={{ width: `${Math.max(0, Math.min(100, diagnosis.confidence))}%` }}
          />
        </div>
        <p className="mt-1.5 text-xs text-slate-400">
          {diagnosis.confidence_reason}
        </p>
      </div>

      {/* Root cause card */}
      <div className="mt-5 rounded-xl border border-rose-500/30 bg-rose-500/[0.08] p-4">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-rose-300">
          Root Cause
        </p>
        <p className="mt-1 text-base font-semibold text-slate-50">
          {diagnosis.root_cause}
        </p>
        <p className="mt-2 text-sm leading-relaxed text-slate-300">
          {diagnosis.explanation}
        </p>

        {(diagnosis.failed_job || diagnosis.failed_step) && (
          <div className="mt-3 flex flex-wrap gap-3 border-t border-rose-500/20 pt-3 text-xs text-slate-300">
            {diagnosis.failed_job && (
              <span>
                <span className="text-slate-400">Failed job:</span>{" "}
                <span className="font-mono text-rose-200">
                  {diagnosis.failed_job}
                </span>
              </span>
            )}
            {diagnosis.failed_step && (
              <span>
                <span className="text-slate-400">Failed step:</span>{" "}
                <span className="font-mono text-rose-200">
                  {diagnosis.failed_step}
                </span>
              </span>
            )}
          </div>
        )}
      </div>

      {/* Evidence & Fixes grid */}
      <div className="mt-5 grid gap-4 md:grid-cols-2">
        {diagnosis.evidence.length > 0 && (
          <div className="rounded-xl border border-slate-800 bg-[#0b1120] p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              Evidence
            </h3>
            <ul className="mt-2.5 list-disc space-y-1.5 pl-4 text-sm text-slate-300">
              {diagnosis.evidence.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          </div>
        )}

        {diagnosis.suggested_fix.length > 0 && (
          <div className="rounded-xl border border-slate-800 bg-[#0b1120] p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-sky-400">
              Suggested Fix
            </h3>
            <ol className="mt-2.5 list-decimal space-y-1.5 pl-4 text-sm text-slate-200">
              {diagnosis.suggested_fix.map((step, idx) => (
                <li key={idx}>{step}</li>
              ))}
            </ol>
          </div>
        )}
      </div>

      {/* Corrected configuration */}
      {diagnosis.corrected_configuration && (
        <div className="mt-5">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              Corrected Configuration
            </h3>
            <button
              type="button"
              onClick={handleCopyConfig}
              className="rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:bg-slate-700"
            >
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <pre className="mt-2 max-h-64 overflow-auto rounded-xl border border-slate-800 bg-[#070b14] p-4 font-mono text-xs leading-relaxed text-slate-200">
            {diagnosis.corrected_configuration}
          </pre>
        </div>
      )}

      {/* Prevention */}
      {diagnosis.prevention.length > 0 && (
        <div className="mt-5 rounded-xl border border-emerald-500/20 bg-emerald-500/[0.05] p-4">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-300">
            Prevention Recommendations
          </h3>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-slate-300">
            {diagnosis.prevention.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
