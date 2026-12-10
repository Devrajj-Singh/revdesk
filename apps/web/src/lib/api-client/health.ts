import { z } from "zod";

import { apiRequest } from "./client";
import type { ApiV1HealthResponse, HealthResponse, ReadinessResponse } from "@/types/api";

const healthResponseSchema = z.object({
  status: z.literal("ok"),
  service: z.string(),
  version: z.string(),
  environment: z.string(),
  timestamp: z.string(),
});

const readinessCheckSchema = z.object({
  status: z.enum(["ok", "not_implemented", "unavailable"]),
  detail: z.string(),
});

const readinessResponseSchema = z.object({
  status: z.enum(["ready", "not_ready"]),
  service: z.string(),
  version: z.string(),
  environment: z.string(),
  timestamp: z.string(),
  checks: z.record(z.string(), readinessCheckSchema),
});

const apiV1HealthResponseSchema = z.object({
  status: z.literal("ok"),
  api_version: z.literal("v1"),
  service: z.string(),
  version: z.string(),
  environment: z.string(),
  timestamp: z.string(),
});

export function fetchApiHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", {
    signal,
    schema: healthResponseSchema,
  });
}

export function fetchApiReadiness(signal?: AbortSignal): Promise<ReadinessResponse> {
  return apiRequest<ReadinessResponse>("/ready", {
    signal,
    schema: readinessResponseSchema,
  });
}

export function fetchApiV1Health(signal?: AbortSignal): Promise<ApiV1HealthResponse> {
  return apiRequest<ApiV1HealthResponse>("/api/v1/health", {
    signal,
    schema: apiV1HealthResponseSchema,
  });
}
