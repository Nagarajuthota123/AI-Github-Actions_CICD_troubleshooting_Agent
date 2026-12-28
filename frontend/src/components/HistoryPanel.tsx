"use client";

import { useState } from "react";

import { ConclusionBadge } from "@/components/ConclusionBadge";
import {
  useDeleteHistory,
  useHistoryDetail,
  useHistoryList,
} from "@/hooks/useHistory";
import { formatFriendlyError, formatTimestamp } from "@/utils/errors";

export function HistoryPanel() {
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const historyQuery = useHistoryList();
  const detailQuery = useHistoryDetail(selectedId);
  const deleteMutation = useDeleteHistory();

  function handleDelete(id: number) {
    deleteMutation.mutate(id, {
      onSuccess: () => {
        if (selectedId === id) {
          setSelectedId(null);
        }
      },
    });
  }

  return (
    <aside
      id="investigation-history"
      className="rounded-2xl border border-slate-800 bg-[#111827] p-6 shadow-xl shadow-black/20"
    >
      <div className="flex items-center justify-between gap-2 border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-100">
            Investigation History
          </h2>
          <p className="mt-0.5 text-xs text-slate-400">
            {historyQuery.data
              ? `${historyQuery.data.total} saved record${historyQuery.data.total === 1 ? "" : "s"}`
              : "Stored in PostgreSQL"}
          </p>
        </div>

        <button
          type="button"
          onClick={() => historyQuery.refetch()}
          className="rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-700"
        >
          Refresh
        </button>
      </div>

      {historyQuery.isLoading && (
        <p className="mt-4 text-xs text-slate-400">
          Loading previous investigations...
        </p>
      )}

      {historyQuery.isError && (
        <p className="mt-4 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2.5 text-xs text-amber-200">
          {formatFriendlyError(historyQuery.error, "database")}
        </p>
      )}

      {!historyQuery.isLoading &&
        !historyQuery.isError &&
        historyQuery.data?.investigations.length === 0 && (
          <div className="mt-4 rounded-xl border border-dashed border-slate-700 bg-[#0b1120]/60 px-4 py-6 text-center">
            <p className="text-xs font-medium text-slate-300">
              No saved investigations yet
            </p>
            <p className="mt-1 text-[11px] text-slate-500">
              Investigate a workflow run to save its diagnosis here.
            </p>
          </div>
        )}

      {!historyQuery.isLoading &&
        historyQuery.data &&
        historyQuery.data.investigations.length > 0 && (
          <ul className="mt-4 space-y-2.5">
            {historyQuery.data.investigations.map((item) => {
              const isSelected = selectedId === item.id;
              return (
                <li
                  key={item.id}
                  className={`rounded-xl border p-3.5 transition ${
                    isSelected
                      ? "border-sky-500/60 bg-sky-500/[0.08]"
                      : "border-slate-800 bg-[#0b1120]/70 hover:border-slate-700"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        setSelectedId(isSelected ? null : item.id)
                      }
                      className="flex-1 text-left"
                    >
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-mono text-xs font-medium text-slate-200">
                          {item.repository.full_name}
                        </span>
                        <ConclusionBadge
                          status={item.status}
                          conclusion={item.status}
                        />
                      </div>

                      <p className="mt-1 text-xs font-medium text-slate-300">
                        {item.workflow_name}{" "}
                        <span className="font-mono text-slate-500">
                          #{item.run_id}
                        </span>
                      </p>

                      {item.diagnosis ? (
                        <p className="mt-1.5 line-clamp-2 text-xs text-rose-200/90">
                          {item.diagnosis.root_cause}
                        </p>
                      ) : (
                        <p className="mt-1.5 text-xs text-slate-500">
                          Evidence only (no AI diagnosis stored)
                        </p>
                      )}

                      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
                        <span>{formatTimestamp(item.created_at)}</span>
                        {item.diagnosis && (
                          <span className="rounded bg-slate-800 px-1.5 py-0.5 font-medium text-slate-300">
                            {item.diagnosis.confidence}% confidence
                          </span>
                        )}
                      </div>
                    </button>

                    <button
                      type="button"
                      onClick={() => handleDelete(item.id)}
                      disabled={deleteMutation.isPending}
                      aria-label={`Delete investigation ${item.id}`}
                      className="shrink-0 rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-400 transition hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-300 disabled:opacity-50"
                    >
                      Delete
                    </button>
                  </div>

                  {isSelected && detailQuery.isLoading && (
                    <p className="mt-3 border-t border-slate-800 pt-2.5 text-xs text-slate-400">
                      Loading details...
                    </p>
                  )}

                  {isSelected && detailQuery.isError && (
                    <p className="mt-3 border-t border-slate-800 pt-2.5 text-xs text-amber-300">
                      {formatFriendlyError(detailQuery.error, "database")}
                    </p>
                  )}

                  {isSelected && detailQuery.data?.id === item.id && (
                    <div className="mt-3 space-y-3 border-t border-slate-800 pt-3 text-xs">
                      {detailQuery.data.diagnosis && (
                        <>
                          <div>
                            <p className="font-semibold text-slate-300">
                              Explanation
                            </p>
                            <p className="mt-1 leading-relaxed text-slate-400">
                              {detailQuery.data.diagnosis.explanation}
                            </p>
                          </div>

                          {(detailQuery.data.diagnosis.failed_job ||
                            detailQuery.data.diagnosis.failed_step) && (
                            <p className="text-[11px] text-slate-400">
                              {detailQuery.data.diagnosis.failed_job && (
                                <>
                                  Job:{" "}
                                  <span className="font-mono text-slate-200">
                                    {detailQuery.data.diagnosis.failed_job}
                                  </span>
                                </>
                              )}
                              {detailQuery.data.diagnosis.failed_job &&
                                detailQuery.data.diagnosis.failed_step &&
                                " · "}
                              {detailQuery.data.diagnosis.failed_step && (
                                <>
                                  Step:{" "}
                                  <span className="font-mono text-slate-200">
                                    {detailQuery.data.diagnosis.failed_step}
                                  </span>
                                </>
                              )}
                            </p>
                          )}

                          {detailQuery.data.diagnosis.suggested_fix.length >
                            0 && (
                            <div>
                              <p className="font-semibold text-sky-400">
                                Suggested Fix
                              </p>
                              <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-300">
                                {detailQuery.data.diagnosis.suggested_fix.map(
                                  (fix, idx) => (
                                    <li key={idx}>{fix}</li>
                                  ),
                                )}
                              </ul>
                            </div>
                          )}

                          {detailQuery.data.diagnosis.prevention.length > 0 && (
                            <div>
                              <p className="font-semibold text-emerald-300">
                                Prevention
                              </p>
                              <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-300">
                                {detailQuery.data.diagnosis.prevention.map(
                                  (tip, idx) => (
                                    <li key={idx}>{tip}</li>
                                  ),
                                )}
                              </ul>
                            </div>
                          )}
                        </>
                      )}

                      {detailQuery.data.logs.length > 0 && (
                        <div>
                          <p className="font-semibold text-slate-300">
                            Stored Log Excerpts ({detailQuery.data.logs.length})
                          </p>
                          {detailQuery.data.logs.map((log) => (
                            <pre
                              key={log.id}
                              className="mt-1.5 max-h-40 overflow-auto rounded-lg border border-slate-800 bg-[#070b14] p-2.5 font-mono text-[11px] text-slate-200"
                            >
                              {log.log_excerpt}
                            </pre>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
    </aside>
  );
}
