// Domain types mirroring the FastAPI Real-Time Analytics Stack response shapes.
// Source of truth: services/api/src/{schemas,aggregator,alerts,main}.py

/** A single analytics event as stored in the ring buffer / returned by queries. */
export interface AnalyticsEvent {
  event_name: string;
  user_id: string;
  properties: Record<string, unknown>;
  timestamp: number; // epoch seconds
  ingested_at?: number; // epoch seconds, stamped on push
}

/** Payload accepted by POST /events. */
export interface EventPayload {
  event_name: string;
  user_id: string;
  properties?: Record<string, unknown>;
  timestamp?: number;
}

export interface PostEventResponse {
  status: string;
  event: string;
}

/** One rolling window from the aggregator (aggregate_window). */
export interface WindowAggregate {
  window: string;
  window_seconds: number;
  count: number;
  unique_users: number;
  by_event_type: Record<string, number>;
  error_count: number;
  error_rate: number;
  events_per_second: number;
}

/** All-time summary (summarize). */
export interface AllTimeSummary {
  total_events: number;
  unique_users: number;
  by_event_type: Record<string, number>;
  latest_timestamp: number;
}

/** Response shape of GET /query/aggregates (compute_rolling_windows). */
export interface RollingAggregates {
  generated_at: number;
  windows: Record<string, WindowAggregate>;
  all_time: AllTimeSummary;
}

/** Response shape of GET /query/recent. */
export interface RecentEventsResponse {
  events: AnalyticsEvent[];
}

/** Response shape of GET /query/events/{event_name}. */
export interface EventQueryResponse {
  event_name: string;
  count: number;
  events: AnalyticsEvent[];
}

/** Alert rule (AlertRule.to_dict). */
export interface AlertRule {
  id: string;
  name: string;
  metric: AlertMetric;
  threshold: number;
  window_seconds: number;
  event_name: string | null;
  comparison: AlertComparison;
}

export type AlertMetric =
  | "event_rate"
  | "error_rate"
  | "event_count"
  | "unique_users";

export type AlertComparison = "gt" | "lt";

/** Payload accepted by POST /alerts. */
export interface AlertRulePayload {
  name: string;
  metric: AlertMetric;
  threshold: number;
  window_seconds?: number;
  event_name?: string | null;
  comparison?: AlertComparison;
}

/** A fired alert (evaluate_rule). */
export interface FiredAlert {
  rule_id: string;
  rule_name: string;
  metric: AlertMetric;
  value: number;
  threshold: number;
  comparison: AlertComparison;
  window_seconds: number;
  event_name: string | null;
  severity: "critical" | "warning";
  triggered_at: number;
  message: string;
}

/** Response shape of GET /alerts. */
export interface AlertsResponse {
  rules: AlertRule[];
  recent_alerts: FiredAlert[];
  active: FiredAlert[];
}

export interface CreateAlertResponse {
  status: string;
  rule: AlertRule;
}

/** Response shape of POST /replay. */
export interface ReplayResponse {
  status: string;
  replayed: number;
  skipped: number;
}

/** Live snapshot pushed over WS /ws/live (_live_snapshot). */
export interface LiveSnapshot {
  events_received: number;
  unique_users: number;
  events_last_1m: number;
  events_per_second: number;
  error_rate_1m: number;
  by_event_type: Record<string, number>;
  connections: number;
  timestamp: number;
}

/** Response shape of GET /health. */
export interface HealthCheck {
  status: string;
  service: string;
  dependencies?: Record<string, string>;
}

/** Whether the UI is serving live data or bundled demo data. */
export type DataSource = "live" | "demo";
