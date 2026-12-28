"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  deleteHistoryItem,
  fetchHistory,
  fetchHistoryDetail,
} from "@/services/history";
import type {
  HistoryListResponse,
  InvestigationHistoryDetail,
} from "@/types/history";

export function useHistoryList() {
  return useQuery<HistoryListResponse>({
    queryKey: ["history"],
    queryFn: () => fetchHistory(20, 0),
    retry: 0,
    staleTime: 15_000,
  });
}

export function useHistoryDetail(investigationId: number | null) {
  return useQuery<InvestigationHistoryDetail>({
    queryKey: ["history", investigationId],
    queryFn: () => fetchHistoryDetail(investigationId!),
    enabled: investigationId !== null,
    retry: 0,
  });
}

export function useDeleteHistory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: deleteHistoryItem,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["history"] });
    },
  });
}
