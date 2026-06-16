import { describe, it, expect } from "vitest";
import {
  aggregateWindow,
  buildAlertsResponse,
  computeRolling,
  evaluateRulesMock,
  isErrorEvent,
  MOCK_ALERT_RULES,
  seedEvents,
  snapshotFrom,
  summarize,
} from "@/lib/mockData";
import type { AnalyticsEvent } from "@/types";

const NOW = 1_700_000_000;

function ev(partial: Partial<AnalyticsEvent>): AnalyticsEvent {
  return {
    event_name: "page_view",
    user_id: "u1",
    properties: {},
    timestamp: NOW,
    ...partial,
  };
}

describe("isErrorEvent", () => {
  it("flags error-named events", () => {
    expect(isErrorEvent(ev({ event_name: "api_error" }))).toBe(true);
    expect(isErrorEvent(ev({ event_name: "failure" }))).toBe(true);
  });
  it("flags events with an error status property", () => {
    expect(isErrorEvent(ev({ properties: { status: "error" } }))).toBe(true);
    expect(isErrorEvent(ev({ properties: { error: true } }))).toBe(true);
  });
  it("does not flag normal events", () => {
    expect(isErrorEvent(ev({ event_name: "click" }))).toBe(false);
  });
});

describe("aggregateWindow", () => {
  it("counts only events inside the window", () => {
    const events = [
      ev({ timestamp: NOW - 10, user_id: "a" }),
      ev({ timestamp: NOW - 30, user_id: "b" }),
      ev({ timestamp: NOW - 120, user_id: "c" }), // outside 60s window
    ];
    const w = aggregateWindow(events, NOW, 60);
    expect(w.count).toBe(2);
    expect(w.unique_users).toBe(2);
    expect(w.window_seconds).toBe(60);
  });

  it("computes error rate", () => {
    const events = [
      ev({ timestamp: NOW, event_name: "api_error", properties: { status: "error" } }),
      ev({ timestamp: NOW, event_name: "click" }),
    ];
    const w = aggregateWindow(events, NOW, 60);
    expect(w.error_count).toBe(1);
    expect(w.error_rate).toBeCloseTo(0.5, 5);
  });
});

describe("summarize", () => {
  it("returns an empty summary for no events", () => {
    expect(summarize([])).toEqual({
      total_events: 0,
      unique_users: 0,
      by_event_type: {},
      latest_timestamp: 0,
    });
  });

  it("aggregates totals and by-type counts", () => {
    const events = [
      ev({ event_name: "click", user_id: "a" }),
      ev({ event_name: "click", user_id: "b" }),
      ev({ event_name: "signup", user_id: "a" }),
    ];
    const s = summarize(events);
    expect(s.total_events).toBe(3);
    expect(s.unique_users).toBe(2);
    expect(s.by_event_type).toEqual({ click: 2, signup: 1 });
  });
});

describe("computeRolling / snapshotFrom", () => {
  it("produces 1m and 5m windows plus all-time", () => {
    const events = seedEvents(NOW, 100, 300);
    const rolling = computeRolling(events, NOW);
    expect(rolling.windows["1m"].window_seconds).toBe(60);
    expect(rolling.windows["5m"].window_seconds).toBe(300);
    expect(rolling.all_time.total_events).toBe(100);
  });

  it("snapshot mirrors the server _live_snapshot shape", () => {
    const events = seedEvents(NOW, 100, 300);
    const snap = snapshotFrom(events, NOW, 2);
    expect(snap).toHaveProperty("events_received");
    expect(snap).toHaveProperty("events_last_1m");
    expect(snap).toHaveProperty("error_rate_1m");
    expect(snap.connections).toBe(2);
  });
});

describe("alerts evaluation", () => {
  it("fires an error-rate rule when threshold exceeded", () => {
    const events = [
      ev({ timestamp: NOW, event_name: "api_error", properties: { status: "error" } }),
      ev({ timestamp: NOW, event_name: "api_error", properties: { status: "error" } }),
    ];
    const fired = evaluateRulesMock(MOCK_ALERT_RULES, events, NOW);
    const errorAlert = fired.find((f) => f.metric === "error_rate");
    expect(errorAlert).toBeDefined();
    expect(errorAlert?.severity).toBe("critical");
  });

  it("buildAlertsResponse always returns rules and non-empty history", () => {
    const res = buildAlertsResponse(MOCK_ALERT_RULES, [], NOW);
    expect(res.rules).toHaveLength(2);
    expect(res.recent_alerts.length).toBeGreaterThan(0);
  });
});
