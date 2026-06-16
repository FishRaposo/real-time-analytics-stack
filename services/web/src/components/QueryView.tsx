"use client";

import { useState } from "react";
import { History, RotateCcw, Search } from "lucide-react";
import apiClient, { ApiError, isNetworkError } from "@/lib/api";
import {
  EVENT_TYPES,
  seedEvents,
} from "@/lib/mockData";
import DemoBadge, { DemoWriteNotice } from "@/components/DemoBadge";
import EventBadge from "@/components/EventBadge";
import { EmptyState, ErrorState, SkeletonRows } from "@/components/StateViews";
import { formatClock } from "@/lib/format";
import type { AnalyticsEvent, DataSource, EventQueryResponse } from "@/types";

interface Filters {
  eventName: string;
  userId: string;
  start: string; // datetime-local string
  end: string;
}

function toEpoch(local: string): number | undefined {
  if (!local) return undefined;
  const ms = new Date(local).getTime();
  return Number.isNaN(ms) ? undefined : ms / 1000;
}

/** Run the same filter the backend buffer query applies, against mock events. */
function demoQuery(filters: Filters): EventQueryResponse {
  const now = Date.now() / 1000;
  const start = toEpoch(filters.start);
  const end = toEpoch(filters.end);
  const all = seedEvents(now, 600, 900);
  const events = all.filter((e) => {
    if (e.event_name !== filters.eventName) return false;
    if (filters.userId && e.user_id !== filters.userId) return false;
    if (start != null && e.timestamp < start) return false;
    if (end != null && e.timestamp > end) return false;
    return true;
  });
  return { event_name: filters.eventName, count: events.length, events: events.slice(-1000) };
}

export default function QueryView() {
  const [filters, setFilters] = useState<Filters>({
    eventName: "page_view",
    userId: "",
    start: "",
    end: "",
  });
  const [result, setResult] = useState<EventQueryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [source, setSource] = useState<DataSource>("live");

  // Replay state.
  const [replaying, setReplaying] = useState(false);
  const [replayMsg, setReplayMsg] = useState<string | null>(null);
  const [replayDemo, setReplayDemo] = useState(false);

  const update = (patch: Partial<Filters>) => setFilters((f) => ({ ...f, ...patch }));

  async function runQuery(e?: React.FormEvent) {
    e?.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.queryEvents(filters.eventName, {
        userId: filters.userId || undefined,
        start: toEpoch(filters.start),
        end: toEpoch(filters.end),
      });
      setResult(res);
      setSource("live");
    } catch (err) {
      if (isNetworkError(err)) {
        setResult(demoQuery(filters));
        setSource("demo");
      } else if (err instanceof ApiError) {
        setError(`${err.message} (HTTP ${err.status})`);
      } else {
        setError(err instanceof Error ? err.message : "Query failed");
      }
    } finally {
      setLoading(false);
    }
  }

  async function runReplay() {
    setReplaying(true);
    setReplayMsg(null);
    setReplayDemo(false);
    try {
      const res = await apiClient.replay();
      setReplayMsg(
        `Replayed ${res.replayed} events from the durable log (${res.skipped} skipped).`
      );
    } catch (err) {
      if (isNetworkError(err)) {
        setReplayDemo(true);
        setReplayMsg("Replay simulated (demo) — re-hydrated 480 events from the demo log.");
      } else if (err instanceof ApiError) {
        setReplayMsg(`Replay failed: ${err.message} (HTTP ${err.status})`);
      } else {
        setReplayMsg(err instanceof Error ? err.message : "Replay failed");
      }
    } finally {
      setReplaying(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Historical Query</h1>
          <p className="text-sm text-slate-400">
            Filtered lookups via{" "}
            <code className="text-brand-400">GET /query/events/{"{type}"}</code>
          </p>
        </div>
        <div className="flex items-center gap-3">
          <DemoBadge source={source} />
          <button
            onClick={runReplay}
            disabled={replaying}
            className="btn-secondary"
            data-testid="replay-button"
          >
            <RotateCcw className="h-4 w-4" />
            {replaying ? "Replaying…" : "Replay log"}
          </button>
        </div>
      </div>

      {(replayMsg || replayDemo) && (
        <div className="card border-brand-900/60 bg-brand-950/20">
          <div className="flex items-center gap-2 text-sm text-brand-200">
            <History className="h-4 w-4" />
            {replayMsg}
          </div>
          {replayDemo && <DemoWriteNotice source="demo" />}
        </div>
      )}

      <form onSubmit={runQuery} className="card grid grid-cols-1 gap-4 md:grid-cols-4">
        <div>
          <label className="label" htmlFor="q-event">
            Event type
          </label>
          <select
            id="q-event"
            className="field"
            value={filters.eventName}
            onChange={(e) => update({ eventName: e.target.value })}
          >
            {EVENT_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="q-user">
            User ID
          </label>
          <input
            id="q-user"
            className="field"
            placeholder="any user"
            value={filters.userId}
            onChange={(e) => update({ userId: e.target.value })}
          />
        </div>
        <div>
          <label className="label" htmlFor="q-start">
            Start
          </label>
          <input
            id="q-start"
            type="datetime-local"
            className="field"
            value={filters.start}
            onChange={(e) => update({ start: e.target.value })}
          />
        </div>
        <div>
          <label className="label" htmlFor="q-end">
            End
          </label>
          <input
            id="q-end"
            type="datetime-local"
            className="field"
            value={filters.end}
            onChange={(e) => update({ end: e.target.value })}
          />
        </div>
        <div className="md:col-span-4">
          <button type="submit" className="btn-primary" disabled={loading}>
            <Search className="h-4 w-4" />
            {loading ? "Searching…" : "Run query"}
          </button>
        </div>
      </form>

      <div className="card">
        {loading ? (
          <SkeletonRows rows={6} />
        ) : error ? (
          <ErrorState message={error} onRetry={() => runQuery()} />
        ) : result == null ? (
          <EmptyState
            title="Run a query to see results"
            hint="Pick an event type and optional filters, then Run query."
            icon={<Search className="h-8 w-8" />}
          />
        ) : result.events.length === 0 ? (
          <EmptyState
            title="No matching events"
            hint={`No "${result.event_name}" events matched these filters.`}
          />
        ) : (
          <>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-200">
                {result.count} result{result.count === 1 ? "" : "s"}
              </h2>
              <EventBadge name={result.event_name} />
            </div>
            <div className="max-h-[32rem] overflow-y-auto">
              <table className="w-full text-left text-sm" data-testid="query-results">
                <thead className="sticky top-0 bg-slate-900">
                  <tr className="border-b border-slate-800 text-xs uppercase text-slate-500">
                    <th className="py-2 pr-3 font-medium">Time</th>
                    <th className="py-2 pr-3 font-medium">User</th>
                    <th className="py-2 font-medium">Properties</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {result.events
                    .slice()
                    .reverse()
                    .map((ev: AnalyticsEvent, i) => (
                      <tr key={`${ev.user_id}-${ev.timestamp}-${i}`} className="text-slate-300">
                        <td className="whitespace-nowrap py-2 pr-3 font-mono text-xs text-slate-400">
                          {formatClock(ev.timestamp)}
                        </td>
                        <td className="py-2 pr-3">{ev.user_id}</td>
                        <td className="py-2 font-mono text-xs text-slate-500">
                          {Object.keys(ev.properties || {}).length
                            ? JSON.stringify(ev.properties)
                            : "—"}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
