import { apiClient } from "@/services/api";
import type {
  LLMSettingsResponse,
  LLMSettingsUpdateRequest,
  LLMTestRequest,
  LLMTestResponse,
} from "@/types/llm";

export async function fetchLLMSettings(): Promise<LLMSettingsResponse> {
  const { data } = await apiClient.get<LLMSettingsResponse>("/llm/settings");
  return data;
}

export async function updateLLMSettings(
  payload: LLMSettingsUpdateRequest,
): Promise<LLMSettingsResponse> {
  const { data } = await apiClient.put<LLMSettingsResponse>(
    "/llm/settings",
    payload,
  );
  return data;
}

export async function testLLMConnection(
  payload: LLMTestRequest,
): Promise<LLMTestResponse> {
  const { data } = await apiClient.post<LLMTestResponse>(
    "/llm/test",
    payload,
    { timeout: 30_000 },
  );
  return data;
}
