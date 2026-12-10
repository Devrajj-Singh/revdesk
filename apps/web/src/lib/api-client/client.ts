import { z } from "zod";

import { getPublicEnv } from "@/lib/validation/env";
import type { ApiErrorDetail, ApiErrorEnvelope } from "@/types/api";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;
  readonly details: ApiErrorDetail[];

  constructor(options: {
    message: string;
    status: number;
    code: string;
    requestId?: string;
    details?: ApiErrorDetail[];
  }) {
    super(options.message);
    this.name = "ApiClientError";
    this.status = options.status;
    this.code = options.code;
    this.requestId = options.requestId;
    this.details = options.details ?? [];
  }
}

export interface ApiRequestOptions<T> {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  headers?: Record<string, string>;
  accessToken?: string;
  workspaceId?: string;
  signal?: AbortSignal;
  schema?: z.ZodType<T>;
}

function isApiErrorEnvelope(payload: unknown): payload is ApiErrorEnvelope {
  if (typeof payload !== "object" || payload === null || !("error" in payload)) {
    return false;
  }
  const error = (payload as { error?: unknown }).error;
  return typeof error === "object" && error !== null && "code" in error && "message" in error;
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions<T> = {}): Promise<T> {
  const { NEXT_PUBLIC_API_BASE_URL } = getPublicEnv();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${NEXT_PUBLIC_API_BASE_URL}${normalizedPath}`;

  const headers: Record<string, string> = {
    Accept: "application/json",
    ...options.headers,
  };

  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  if (options.accessToken) {
    headers.Authorization = `Bearer ${options.accessToken}`;
  }

  if (options.workspaceId) {
    headers["X-Workspace-ID"] = options.workspaceId;
  }

  let response: Response;
  try {
    response = await fetch(url, {
      method: options.method ?? "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Unable to reach the RevDesk API server.";
    throw new ApiClientError({
      message,
      status: 0,
      code: "network_error",
    });
  }

  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");
  const payload: unknown = isJson ? await response.json().catch(() => null) : null;

  if (!response.ok) {
    if (isApiErrorEnvelope(payload)) {
      throw new ApiClientError({
        message: payload.error.message,
        status: response.status,
        code: payload.error.code,
        requestId: payload.error.request_id,
        details: payload.error.details ?? [],
      });
    }

    throw new ApiClientError({
      message: `API request failed with status ${response.status}`,
      status: response.status,
      code: "http_error",
      requestId: response.headers.get("x-request-id") ?? undefined,
    });
  }

  if (options.schema) {
    return options.schema.parse(payload);
  }

  return payload as T;
}
