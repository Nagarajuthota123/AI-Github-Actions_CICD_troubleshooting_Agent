import { apiClient } from "@/services/api";
import type {
  InvestigationRequest,
  InvestigationResponse,
} from "@/types/investigation";

export async function runInvestigation(
  payload: InvestigationRequest,
): Promise<InvestigationResponse> {
  const { data } = await apiClient.post<InvestigationResponse>(
    "/investigate",
    payload,
    { timeout: 150_000 },
  );
  return data;
}
