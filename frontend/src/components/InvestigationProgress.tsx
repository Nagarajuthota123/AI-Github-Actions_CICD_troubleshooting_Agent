"use client";

export interface InvestigationProgressProps {
  phase: "loading" | "success" | "partial" | "error";
  errorMessage?: string | null;
}

const STEPS = [
  "Fetching workflow information",
  "Inspecting jobs",
  "Detecting failed steps",
  "Collecting logs",
  "Inspecting workflow YAML",
  "Sending evidence to Ollama",
  "Generating root cause",
];

type StepState = "done" | "active" | "warning" | "skipped" | "pending";

function getStepState(
  index: number,
  phase: InvestigationProgressProps["phase"],
): StepState {
  if (phase === "success") {
    return "done";
  }
  if (phase === "partial") {
    if (index <= 4) {
      return "done";
    }
    if (index === 5) {
      return "warning";
    }
    return "skipped";
  }
  if (phase === "error") {
    return index === 0 ? "warning" : "pending";
  }
  // Honest single-request loading state (backend does not stream events).
  return "active";
}

export function InvestigationProgress({
  phase,
  errorMessage,
}: InvestigationProgressProps) {
  return (
    <section
      aria-live="polite"
      className="rounded-2xl border border-slate-800 bg-[#111827] p-6 shadow-xl shadow-black/20"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
        <h2 className="text-sm font-semibold text-slate-100">
          Investigation Progress
        </h2>
        <span className="text-[11px] text-slate-400">
          {phase === "loading"
            ? "Request in progress (not real-time streaming)"
            : phase === "success"
              ? "All stages completed"
              : phase === "partial"
                ? "Evidence collected · AI step unavailable"
                : "Investigation failed"}
        </span>
      </div>

      <ul className="mt-4 grid gap-2 sm:grid-cols-2">
        {STEPS.map((label, index) => {
          const state = getStepState(index, phase);
          return (
            <li
              key={label}
              className={`flex items-center gap-2.5 rounded-lg border px-3 py-2 text-xs ${
                state === "done"
                  ? "border-emerald-500/25 bg-emerald-500/10 text-emerald-200"
                  : state === "warning"
                    ? "border-amber-500/30 bg-amber-500/10 text-amber-200"
                    : state === "active"
                      ? "border-sky-500/25 bg-sky-500/10 text-sky-200"
                      : "border-slate-800 bg-[#0b1120]/60 text-slate-500"
              }`}
            >
              <span
                className="flex h-4 w-4 shrink-0 items-center justify-center text-xs font-bold"
                aria-hidden="true"
              >
                {state === "done" ? (
                  "✓"
                ) : state === "warning" ? (
                  "!"
                ) : state === "active" ? (
                  <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-sky-400" />
                ) : (
                  "–"
                )}
              </span>
              <span>{label}</span>
            </li>
          );
        })}
      </ul>

      {errorMessage && (
        <p className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
          {errorMessage}
        </p>
      )}
    </section>
  );
}
