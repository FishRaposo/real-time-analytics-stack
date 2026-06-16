"use client";

import { RefreshCw } from "lucide-react";
import apiClient from "@/lib/api";
import { useApiData } from "@/lib/useApiData";
import { computeRolling, seedEvents } from "@/lib/mockData";
import DemoBadge from "@/components/DemoBadge";
import StatCard from "@/components/StatCard";
import EventsByTypeChart from "@/components/EventsByTypeChart";
import { ErrorState, LoadingState } from "@/components/StateViews";
import { formatNumber, formatPercent, formatRate } from "@/lib/format";
import type { RollingAggregates, WindowAggregate } from "@/types";

function WindowCard({ label, w }: { label: string; w: WindowAggregate }) {
  return (
    <div className="card space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-200">{label} window</h3>
        <span className="text-xs text-slate-500">{w.window}</span>
      </div>
      <div className="grid grid-cols-2 gap-3 text-sm">
        <Metric label="Events" value={formatNumber(w.count)} />
        <Metric label="Unique users" value={formatNumber(w.unique_users)} />
        <Metric label="Events / sec" value={formatRate(w.events_per_second)} />
        <Metric
          label="Error rate"
          value={formatPercent(w.error_rate)}
          danger={w.error_rate >= 0.25}
        />
      </div>
    </div>
  );
}

function Metric({
  label,
  value,
  danger,
}: {
  label: string;
  value: string;
  danger?: boolean;
}) {
  return (
    <div className="rounded-lg bg-slate-950/60 px-3 py-2">
      <div className="text-xs text-slate-500">{label}</div>
      <div
        className={`text-lg font-semibold tabular-nums ${
          danger ? "text-red-400" : "text-slate-100"
        }`}
      >
        {value}
      </div>
    </div>
  );
}

export default function AggregatesView() {
  const { data, loading, error, source, refetch } = useApiData<RollingAggregates>(
    () => apiClient.getAggregates(),
    () => computeRolling(seedEvents(Date.now() / 1000), Date.now() / 1000)
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Rolling Aggregates</h1>
          <p className="text-sm text-slate-400">
            1m / 5m windows from <code className="text-brand-400">GET /query/aggregates</code>
          </p>
        </div>
        <div className="flex items-center gap-3">
          <DemoBadge source={source} />
          <button onClick={refetch} className="btn-secondary" data-testid="refresh-aggregates">
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </div>

      {loading && !data ? (
        <LoadingState label="Computing aggregates…" />
      ) : error ? (
        <ErrorState message={error} onRetry={refetch} />
      ) : data ? (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard
              label="Total events"
              value={formatNumber(data.all_time.total_events)}
              accent="brand"
            />
            <StatCard
              label="Unique users (all-time)"
              value={formatNumber(data.all_time.unique_users)}
              accent="violet"
            />
            <StatCard
              label="Event types"
              value={formatNumber(Object.keys(data.all_time.by_event_type).length)}
              accent="amber"
            />
            <StatCard
              label="1m events/sec"
              value={formatRate(data.windows["1m"]?.events_per_second ?? 0)}
              accent="green"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {data.windows["1m"] && <WindowCard label="1-minute" w={data.windows["1m"]} />}
            {data.windows["5m"] && <WindowCard label="5-minute" w={data.windows["5m"]} />}
          </div>

          <div className="card">
            <h2 className="mb-4 text-sm font-semibold text-slate-200">
              All-time events by type
            </h2>
            <EventsByTypeChart byType={data.all_time.by_event_type} />
          </div>
        </>
      ) : null}
    </div>
  );
}
