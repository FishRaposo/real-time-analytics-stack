"use client";

// useLiveStream — the real-time engine behind the Live dashboard.
//
// Live-first: opens a WebSocket to /ws/live and consumes server snapshots,
// while polling /query/recent for the live event feed. If the socket cannot be
// established (no backend), it transparently falls back to a fully client-side
// simulator that mints events on an interval and recomputes snapshots locally,
// so the dashboard is alive and explorable with nothing running.

import { useCallback, useEffect, useRef, useState } from "react";
import apiClient from "@/lib/api";
import {
  computeRolling,
  makeEvent,
  seedEvents,
  snapshotFrom,
} from "@/lib/mockData";
import type {
  AnalyticsEvent,
  DataSource,
  LiveSnapshot,
  RollingAggregates,
} from "@/types";

const MAX_FEED = 80;
const MAX_SERIES = 60; // points kept in the events-over-time series
const SIM_INTERVAL_MS = 1200;
const WS_OPEN_TIMEOUT_MS = 2500;

export interface TimePoint {
  t: number; // epoch seconds (bucket)
  label: string;
  count: number;
  errors: number;
}

export interface LiveState {
  source: DataSource;
  connected: boolean;
  snapshot: LiveSnapshot | null;
  feed: AnalyticsEvent[];
  series: TimePoint[];
  rolling: RollingAggregates | null;
  error: string | null;
}

function bucketLabel(epoch: number): string {
  return new Date(epoch * 1000).toLocaleTimeString(undefined, {
    minute: "2-digit",
    second: "2-digit",
  });
}

export function useLiveStream(): LiveState {
  const [source, setSource] = useState<DataSource>("live");
  const [connected, setConnected] = useState(false);
  const [snapshot, setSnapshot] = useState<LiveSnapshot | null>(null);
  const [feed, setFeed] = useState<AnalyticsEvent[]>([]);
  const [series, setSeries] = useState<TimePoint[]>([]);
  const [rolling, setRolling] = useState<RollingAggregates | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Mutable simulation buffer (only used in demo mode).
  const simEvents = useRef<AnalyticsEvent[]>([]);
  const simRng = useRef<() => number>(() => Math.random());

  const pushSeriesPoint = useCallback((count: number, errors: number) => {
    const now = Math.floor(Date.now() / 1000);
    setSeries((prev) => {
      const point: TimePoint = {
        t: now,
        label: bucketLabel(now),
        count,
        errors,
      };
      const next = [...prev, point];
      return next.slice(-MAX_SERIES);
    });
  }, []);

  // ---- Demo-mode simulator ------------------------------------------------- //
  const startSimulator = useCallback(() => {
    setSource("demo");
    setConnected(false);
    const now = Date.now() / 1000;
    simEvents.current = seedEvents(now);
    // Prime the series with the last ~30 one-second buckets.
    const primed: TimePoint[] = [];
    for (let i = 29; i >= 0; i--) {
      const t = Math.floor(now) - i;
      const inBucket = simEvents.current.filter(
        (e) => Math.floor(e.timestamp) === t
      );
      primed.push({
        t,
        label: bucketLabel(t),
        count: inBucket.length,
        errors: inBucket.filter((e) =>
          String(e.event_name).includes("error")
        ).length,
      });
    }
    setSeries(primed);
    setFeed(simEvents.current.slice(-MAX_FEED).reverse());
    setRolling(computeRolling(simEvents.current, now));
    setSnapshot(snapshotFrom(simEvents.current, now, 0));

    const id = setInterval(() => {
      const t = Date.now() / 1000;
      const burst = 1 + Math.floor(simRng.current() * 5);
      const fresh: AnalyticsEvent[] = [];
      for (let i = 0; i < burst; i++) {
        fresh.push(makeEvent(simRng.current, t));
      }
      simEvents.current = [...simEvents.current, ...fresh].slice(-1000);
      setFeed((prev) => [...fresh.reverse(), ...prev].slice(0, MAX_FEED));
      setRolling(computeRolling(simEvents.current, t));
      setSnapshot(snapshotFrom(simEvents.current, t, 0));
      pushSeriesPoint(
        fresh.length,
        fresh.filter((e) => String(e.event_name).includes("error")).length
      );
    }, SIM_INTERVAL_MS);

    return () => clearInterval(id);
  }, [pushSeriesPoint]);

  useEffect(() => {
    let cancelled = false;
    let ws: WebSocket | null = null;
    let pollId: ReturnType<typeof setInterval> | null = null;
    let stopSim: (() => void) | null = null;
    let openTimer: ReturnType<typeof setTimeout> | null = null;
    let lastTotal = 0;

    const goDemo = () => {
      if (cancelled) return;
      if (pollId) clearInterval(pollId);
      if (ws) {
        ws.onclose = null;
        ws.onerror = null;
        try {
          ws.close();
        } catch {
          /* noop */
        }
      }
      stopSim = startSimulator();
    };

    try {
      ws = new WebSocket(apiClient.liveSocketUrl());
    } catch {
      goDemo();
      return () => {
        cancelled = true;
        if (stopSim) stopSim();
      };
    }

    // If the socket doesn't open in time, assume no backend -> demo.
    openTimer = setTimeout(() => {
      if (!cancelled && ws && ws.readyState !== WebSocket.OPEN) {
        goDemo();
      }
    }, WS_OPEN_TIMEOUT_MS);

    ws.onopen = () => {
      if (cancelled) return;
      if (openTimer) clearTimeout(openTimer);
      setSource("live");
      setConnected(true);
      setError(null);
      // Ask for periodic snapshots; any client message triggers a push.
      const ping = () => ws && ws.readyState === WebSocket.OPEN && ws.send("tick");
      ping();
      pollId = setInterval(async () => {
        ping();
        try {
          const recent = await apiClient.getRecent(MAX_FEED);
          if (cancelled) return;
          const events = recent.events.slice().reverse();
          setFeed(events);
        } catch {
          /* feed is best-effort; snapshot still drives the cards */
        }
      }, 2000);
    };

    ws.onmessage = (ev) => {
      if (cancelled) return;
      try {
        const snap = JSON.parse(ev.data) as LiveSnapshot;
        setSnapshot(snap);
        const delta = Math.max(0, snap.events_received - lastTotal);
        lastTotal = snap.events_received;
        const errors = Math.round(delta * (snap.error_rate_1m || 0));
        pushSeriesPoint(delta, errors);
      } catch {
        /* ignore malformed frames */
      }
    };

    ws.onerror = () => {
      // Errors during/after connect -> fall back to demo so the UI stays live.
      if (!connected) goDemo();
    };

    ws.onclose = () => {
      if (cancelled) return;
      if (!connected) goDemo();
      else setConnected(false);
    };

    return () => {
      cancelled = true;
      if (openTimer) clearTimeout(openTimer);
      if (pollId) clearInterval(pollId);
      if (stopSim) stopSim();
      if (ws) {
        ws.onclose = null;
        ws.onerror = null;
        try {
          ws.close();
        } catch {
          /* noop */
        }
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [startSimulator, pushSeriesPoint]);

  return { source, connected, snapshot, feed, series, rolling, error };
}
