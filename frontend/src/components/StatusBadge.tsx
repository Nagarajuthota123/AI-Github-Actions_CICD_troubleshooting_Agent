interface StatusBadgeProps {
  label: string;
  tone?: "ready" | "pending" | "offline";
}

const toneClasses: Record<NonNullable<StatusBadgeProps["tone"]>, string> = {
  ready: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  pending: "border-slate-600/60 bg-slate-800/80 text-slate-300",
  offline: "border-amber-500/30 bg-amber-500/10 text-amber-300",
};

const dotClasses: Record<NonNullable<StatusBadgeProps["tone"]>, string> = {
  ready: "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.65)]",
  pending: "bg-slate-400",
  offline: "bg-amber-400",
};

export function StatusBadge({ label, tone = "ready" }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${toneClasses[tone]}`}
    >
      <span
        className={`h-2 w-2 rounded-full ${dotClasses[tone]}`}
        aria-hidden="true"
      />
      <span>{label}</span>
    </span>
  );
}
