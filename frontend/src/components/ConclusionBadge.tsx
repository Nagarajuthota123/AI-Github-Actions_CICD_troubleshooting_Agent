interface ConclusionBadgeProps {
  status: string | null;
  conclusion: string | null;
}

export function ConclusionBadge({ status, conclusion }: ConclusionBadgeProps) {
  const value = (conclusion || status || "unknown").toLowerCase();

  let style = "border-slate-600/60 bg-slate-800 text-slate-300";
  if (value === "success") {
    style = "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
  } else if (
    value === "failure" ||
    value === "timed_out" ||
    value === "startup_failure" ||
    value === "action_required"
  ) {
    style = "border-rose-500/40 bg-rose-500/15 text-rose-300";
  } else if (
    value === "in_progress" ||
    value === "queued" ||
    value === "waiting"
  ) {
    style = "border-amber-500/30 bg-amber-500/10 text-amber-300";
  } else if (value === "cancelled" || value === "skipped") {
    style = "border-slate-700 bg-slate-800/60 text-slate-400";
  }

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium capitalize ${style}`}
    >
      {value.replace(/_/g, " ")}
    </span>
  );
}
