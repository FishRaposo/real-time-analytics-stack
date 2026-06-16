// Bundled mock data + a client-side event-stream simulator so every view is
// fully explorable with NO backend running. The simulator mirrors the server's
// aggregation logic (services/api/src/aggregator.py) so demo numbers are
// internally consistent with what the live API would return.

import type {
  AlertRule,
  AlertsResponse,
  AnalyticsEvent,
  FiredAlert,
  LiveSnapshot,
  RollingAggregates,
  WindowAggregate,
} from "@/types";

export const EVENT_TYPES = [
  "page_view",
  "click",
  "signup",
  "purchase",
  "add_to_cart",
  "search",
  "video_play",
  "api_error",
  "login",
  "logout",
] as const;

const USERS = Array.from({ length: 24 }, (_, i) => `user_${100 + i}`);
const PAGES = ["/home", "/pricing", "/docs", "/blog", "/checkout", "/dashboard"];

// Deterministic PRNG so server/client render and tests stay stable.
function mulberry32(seed: number): () => number {
  let a = seed;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const pick = <T,>(rng: () => number, arr: readonly T[]): T =>
  arr[Math.floor(rng() * arr.length)];

/** Is this event an error? Mirrors aggregator._is_error. */
export function isErrorEvent(e: AnalyticsEvent): boolean {
  const name = String(e.event_name || "").toLowerCase();
  if (name.includes("error") || ["exception", "failure", "failed"].includes(name)) {
    return true;
  }
  const props = e.properties || {};
  return Boolean((props as any).error) || (props as any).status === "error";
}

/** Generate a realistic event at a given epoch-seconds timestamp. */
export function makeEvent(rng: () => number, timestamp: number): AnalyticsEvent {
  const event_name = pick(rng, EVENT_TYPES);
  const user_id = pick(rng, USERS);
  const properties: Record<string, unknown> = {};
  if (event_name === "page_view") properties.page = pick(rng, PAGES);
  if (event_name === "purchase") properties.amount = Math.round(rng() * 400) + 5;
  if (event_name === "api_error") {
    properties.status = "error";
    properties.code = pick(rng, [500, 502, 503, 429]);
  }
  if (event_name === "search") properties.term = pick(rng, ["shoes", "laptop", "coffee", "books"]);
  return { event_name, user_id, properties, timestamp, ingested_at: timestamp };
}

/**
 * Build a seeded backlog of events spread over the last `spanSeconds` seconds.
 * Generated relative to `now` so rolling windows always have fresh data.
 */
export function seedEvents(now: number, count = 480, spanSeconds = 600): AnalyticsEvent[] {
  const rng = mulberry32(0x51ed);
  const events: AnalyticsEvent[] = [];
  for (let i = 0; i < count; i++) {
    // Weight more events toward the recent past for a lively 1m window.
    const skew = Math.pow(rng(), 0.6);
    const ts = now - skew * spanSeconds;
    events.push(makeEvent(rng, Math.round(ts * 1000) / 1000));
  }
  events.sort((a, b) => a.timestamp - b.timestamp);
  return events;
}

// ---- Aggregation (ports of services/api/src/aggregator.py) ---------------- //

export function aggregateWindow(
  events: AnalyticsEvent[],
  now: number,
  windowSeconds: number
): WindowAggregate {
  const cutoff = now - windowSeconds;
  const windowed = events.filter((e) => {
    const t = e.timestamp || e.ingested_at || 0;
    return cutoff <= t && t <= now;
  });
  const byType: Record<string, number> = {};
  const users = new Set<string>();
  let errorCount = 0;
  for (const e of windowed) {
    byType[e.event_name] = (byType[e.event_name] || 0) + 1;
    users.add(e.user_id);
    if (isErrorEvent(e)) errorCount += 1;
  }
  const count = windowed.length;
  return {
    window: `${windowSeconds}s`,
    window_seconds: windowSeconds,
    count,
    unique_users: users.size,
    by_event_type: byType,
    error_count: errorCount,
    error_rate: count ? Number((errorCount / count).toFixed(6)) : 0,
    events_per_second: Number((count / windowSeconds).toFixed(6)),
  };
}

export function summarize(events: AnalyticsEvent[]) {
  const total = events.length;
  if (total === 0) {
    return { total_events: 0, unique_users: 0, by_event_type: {}, latest_timestamp: 0 };
  }
  const byType: Record<string, number> = {};
  const users = new Set<string>();
  let latest = 0;
  for (const e of events) {
    byType[e.event_name] = (byType[e.event_name] || 0) + 1;
    users.add(e.user_id);
    latest = Math.max(latest, e.timestamp || e.ingested_at || 0);
  }
  return {
    total_events: total,
    unique_users: users.size,
    by_event_type: byType,
    latest_timestamp: latest,
  };
}

export function computeRolling(events: AnalyticsEvent[], now: number): RollingAggregates {
  return {
    generated_at: now,
    windows: {
      "1m": aggregateWindow(events, now, 60),
      "5m": aggregateWindow(events, now, 300),
    },
    all_time: summarize(events),
  };
}

export function snapshotFrom(events: AnalyticsEvent[], now: number, connections = 1): LiveSnapshot {
  const rolling = computeRolling(events, now);
  const oneMinute = rolling.windows["1m"];
  const summary = rolling.all_time;
  return {
    events_received: summary.total_events,
    unique_users: summary.unique_users,
    events_last_1m: oneMinute.count,
    events_per_second: oneMinute.events_per_second,
    error_rate_1m: oneMinute.error_rate,
    by_event_type: summary.by_event_type,
    connections,
    timestamp: now,
  };
}

// ---- Default alert rules (ports of alerts.seed_default_rules) -------------- //

export const MOCK_ALERT_RULES: AlertRule[] = [
  {
    id: "rule-error-rate",
    name: "High error rate",
    metric: "error_rate",
    threshold: 0.25,
    window_seconds: 60,
    event_name: null,
    comparison: "gt",
  },
  {
    id: "rule-event-spike",
    name: "Event rate spike",
    metric: "event_rate",
    threshold: 50,
    window_seconds: 60,
    event_name: null,
    comparison: "gt",
  },
];

export function evaluateRulesMock(
  rules: AlertRule[],
  events: AnalyticsEvent[],
  now: number
): FiredAlert[] {
  const fired: FiredAlert[] = [];
  for (const rule of rules) {
    const scoped = rule.event_name
      ? events.filter((e) => e.event_name === rule.event_name)
      : events;
    const window = aggregateWindow(scoped, now, rule.window_seconds);
    let value = 0;
    if (rule.metric === "event_rate") value = window.events_per_second;
    else if (rule.metric === "error_rate") value = window.error_rate;
    else if (rule.metric === "event_count") value = window.count;
    else if (rule.metric === "unique_users") value = window.unique_users;
    const fires =
      rule.comparison === "gt" ? value > rule.threshold : value < rule.threshold;
    if (!fires) continue;
    const severity = rule.metric === "error_rate" ? "critical" : "warning";
    fired.push({
      rule_id: rule.id,
      rule_name: rule.name,
      metric: rule.metric,
      value: Number(value.toFixed(6)),
      threshold: rule.threshold,
      comparison: rule.comparison,
      window_seconds: rule.window_seconds,
      event_name: rule.event_name,
      severity,
      triggered_at: now,
      message: `${rule.name}: ${rule.metric}=${Number(value.toFixed(6))} ${rule.comparison} threshold ${rule.threshold} over ${rule.window_seconds}s window`,
    });
  }
  return fired;
}

export function buildAlertsResponse(
  rules: AlertRule[],
  events: AnalyticsEvent[],
  now: number
): AlertsResponse {
  const active = evaluateRulesMock(rules, events, now);
  // Seed a couple of historical alerts so the panel is never empty in demo mode.
  const recent: FiredAlert[] = [...active];
  if (recent.length === 0) {
    recent.push({
      rule_id: "rule-error-rate",
      rule_name: "High error rate",
      metric: "error_rate",
      value: 0.31,
      threshold: 0.25,
      comparison: "gt",
      window_seconds: 60,
      event_name: null,
      severity: "critical",
      triggered_at: now - 142,
      message:
        "High error rate: error_rate=0.31 gt threshold 0.25 over 60s window",
    });
  }
  return { rules, recent_alerts: recent.slice(-100), active };
}
