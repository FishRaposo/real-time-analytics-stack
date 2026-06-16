// Typed API client for the Real-Time Analytics Stack.
//
// Live-first with graceful demo fallback:
//   * On a network/connection failure (backend unreachable) the calling hook
//     falls back to bundled mock data and flips the UI into "Demo mode".
//   * A real HTTP 4xx/5xx is surfaced as an `ApiError` so error states are not
//     masked by mock data.
//
// Distinguishing the two is the whole game: `fetch` rejects (TypeError) when the
// host is unreachable — that is a NetworkError we treat as "go demo". A resolved
// response with !ok is an ApiError we re-throw.

import type {
  AlertsResponse,
  AlertRulePayload,
  CreateAlertResponse,
  EventPayload,
  EventQueryResponse,
  HealthCheck,
  PostEventResponse,
  RecentEventsResponse,
  ReplayResponse,
  RollingAggregates,
} from "@/types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

/** A real HTTP error response (4xx/5xx) — surface to the user, do not mask. */
export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** Backend unreachable (connection refused / DNS / offline) — trigger demo mode. */
export class NetworkError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NetworkError";
  }
}

export function isNetworkError(err: unknown): err is NetworkError {
  return err instanceof NetworkError;
}

class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  get base(): string {
    return this.baseUrl;
  }

  /** Build the ws://… URL for /ws/live from the HTTP base. */
  liveSocketUrl(): string {
    const wsBase = this.baseUrl.replace(/^http/i, "ws");
    return `${wsBase}/ws/live`;
  }

  private async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    let response: Response;
    try {
      response = await fetch(`${this.baseUrl}${path}`, {
        headers: { "Content-Type": "application/json", ...options.headers },
        ...options,
      });
    } catch (err) {
      // fetch only rejects on network-level failures, never on HTTP status.
      throw new NetworkError(
        err instanceof Error ? err.message : "Network request failed"
      );
    }

    if (!response.ok) {
      const body = await response
        .json()
        .catch(() => ({ detail: response.statusText }));
      const detail =
        typeof body?.detail === "string"
          ? body.detail
          : JSON.stringify(body?.detail ?? body) || `API error: ${response.status}`;
      throw new ApiError(detail, response.status);
    }

    // 204 / empty body tolerance.
    const text = await response.text();
    return (text ? JSON.parse(text) : {}) as T;
  }

  // ---- Query --------------------------------------------------------------- //

  getAggregates(): Promise<RollingAggregates> {
    return this.request<RollingAggregates>("/query/aggregates");
  }

  getRecent(limit = 100): Promise<RecentEventsResponse> {
    return this.request<RecentEventsResponse>(`/query/recent?limit=${limit}`);
  }

  queryEvents(
    eventName: string,
    opts: {
      userId?: string;
      start?: number;
      end?: number;
      limit?: number;
      source?: "buffer" | "store";
    } = {}
  ): Promise<EventQueryResponse> {
    const params = new URLSearchParams();
    if (opts.userId) params.set("user_id", opts.userId);
    if (opts.start != null) params.set("start", String(opts.start));
    if (opts.end != null) params.set("end", String(opts.end));
    if (opts.limit != null) params.set("limit", String(opts.limit));
    if (opts.source) params.set("source", opts.source);
    const qs = params.toString();
    return this.request<EventQueryResponse>(
      `/query/events/${encodeURIComponent(eventName)}${qs ? `?${qs}` : ""}`
    );
  }

  // ---- Ingestion ----------------------------------------------------------- //

  postEvent(payload: EventPayload): Promise<PostEventResponse> {
    return this.request<PostEventResponse>("/events", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  // ---- Alerts -------------------------------------------------------------- //

  getAlerts(limit = 100): Promise<AlertsResponse> {
    return this.request<AlertsResponse>(`/alerts?limit=${limit}`);
  }

  createAlert(payload: AlertRulePayload): Promise<CreateAlertResponse> {
    return this.request<CreateAlertResponse>("/alerts", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  // ---- Replay -------------------------------------------------------------- //

  replay(limit?: number): Promise<ReplayResponse> {
    return this.request<ReplayResponse>("/replay", {
      method: "POST",
      body: JSON.stringify(limit != null ? { limit } : {}),
    });
  }

  // ---- Observability ------------------------------------------------------- //

  health(): Promise<HealthCheck> {
    return this.request<HealthCheck>("/health");
  }
}

export const apiClient = new ApiClient(API_BASE);
export default apiClient;
