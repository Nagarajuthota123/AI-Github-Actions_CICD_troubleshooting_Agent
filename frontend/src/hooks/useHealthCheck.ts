"use client";

import { useQuery } from "@tanstack/react-query";

import { fetchHealthStatus } from "@/services/api";
import type { HealthResponse } from "@/types/health";

export function useHealthCheck() {
  return useQuery<HealthResponse>({
    queryKey: ["health"],
    queryFn: fetchHealthStatus,
    staleTime: 30_000,
  });
}
