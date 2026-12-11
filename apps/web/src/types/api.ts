export interface ApiErrorDetail {
  field?: string | null;
  message: string;
  type?: string | null;
}

export interface ApiErrorBody {
  code: string;
  message: string;
  request_id: string;
  details: ApiErrorDetail[];
}

export interface ApiErrorEnvelope {
  error: ApiErrorBody;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export type ReadinessCheckStatus = "ok" | "not_implemented" | "unavailable";

export interface ReadinessCheck {
  status: ReadinessCheckStatus;
  detail: string;
}

export interface ReadinessResponse {
  status: "ready" | "not_ready";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  checks: Record<string, ReadinessCheck>;
}

export interface ApiV1HealthResponse {
  status: "ok";
  api_version: "v1";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}
