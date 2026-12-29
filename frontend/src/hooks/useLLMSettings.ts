"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  fetchLLMSettings,
  testLLMConnection,
  updateLLMSettings,
} from "@/services/llm";
import type { LLMSettingsResponse } from "@/types/llm";

export function useLLMSettings() {
  return useQuery<LLMSettingsResponse>({
    queryKey: ["llm", "settings"],
    queryFn: fetchLLMSettings,
    staleTime: 30_000,
    retry: 0,
  });
}

export function useUpdateLLMSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: updateLLMSettings,
    onSuccess: (data) => {
      queryClient.setQueryData(["llm", "settings"], data);
    },
  });
}

export function useTestLLMConnection() {
  return useMutation({
    mutationFn: testLLMConnection,
  });
}
