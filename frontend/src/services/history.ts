import { apiClient } from "@/services/api";
import type {
  DeleteHistoryResponse,
  HistoryListResponse,
  InvestigationHistoryDetail,
} from "@/types/history";

export async function fetchHistory(
  limit = 20,
  offset = 0,
): Promise<HistoryListResponse> {
  const { data } = await apiClient.get<HistoryListResponse>("/history", {
    params: { limit, offset },
  });
  return data;
}

export async function fetchHistoryDetail(
  investigationId: number,
): Promise<InvestigationHistoryDetail> {
  const { data } = await apiClient.get<InvestigationHistoryDetail>(
    `/history/${investigationId}`,
  );
  return data;
}

export async function deleteHistoryItem(
  investigationId: number,
): Promise<DeleteHistoryResponse> {
  const { data } = await apiClient.delete<DeleteHistoryResponse>(
    `/history/${investigationId}`,
  );
  return data;
}
