"use client";

import { Activity, AlertTriangle, Users, Zap } from "lucide-react";
import StatCard from "@/components/StatCard";
import DemoBadge from "@/components/DemoBadge";
import LiveEventFeed from "@/components/LiveEventFeed";
import EventsOverTimeChart from "@/components/EventsOverTimeChart";
import EventsByTypeChart from "@/components/EventsByTypeChart";
import { useLiveStream } from "@/lib/useLiveStream";
import { formatNumber, formatPercent, formatRate } from "@/lib/format";

/** The headline real-time view: live cards, charts, and event feed. */
export default function LiveDashboard() {
  const { source, connected, snapshot, feed, series, rolling } = useLiveStream();

  const byType = snapshot?.by_event_type ?? rolling?.all_time.by_event_type ?? {};
  const errorRate = snapshot?.error_rate_1m ?? 0;
  const errorAccent = errorRate >= 0.25 ? "red" : errorRate >= 0.1 ? "amber" : "green";

  return (
    <div className="space-y-6" data-testid="live-dashboard">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Live Dashboard</h1>
          <p className="text-sm text-slate-400">
            Real-time event stream over <code className="text-brand-400">/ws/live</code>
          </p>
        </div>
        <div className="flex items-center gap-3">
          <DemoBadge source={source} />
          <span
            data-testid="connection-status"
            className="inline-flex items-center gap-2 rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs font-medium text-slate-300"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                connected ? "bg-green-400 animate-pulse-dot" : "bg-amber-400 animate-pulse-dot"
              }`}
            />
            {connected ? "Connected" : source === "demo" ? "Simulated stream" : "Connecting…"}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label="Events received"
          value={formatNumber(snapshot?.events_received ?? 0)}
          icon={<Activity className="h-4 w-4" />}
          sublabel={`${formatNumber(snapshot?.events_last_1m ?? 0)} in last 1m`}
          accent="brand"
          pulse
        />
        <StatCard
          label="Unique users"
          value={formatNumber(snapshot?.unique_users ?? 0)}
          icon={<Users className="h-4 w-4" />}
          accent="violet"
        />
        <StatCard
          label="Events / sec"
          value={formatRate(snapshot?.events_per_second ?? 0)}
          icon={<Zap className="h-4 w-4" />}
          sublabel="1-minute window"
          accent="amber"
        />
        <StatCard
          label="Error rate"
          value={formatPercent(errorRate)}
          icon={<AlertTriangle className="h-4 w-4" />}
          sublabel="1-minute window"
          accent={errorAccent}
          pulse={errorRate >= 0.25}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="card lg:col-span-2">
          <h2 className="mb-4 text-sm font-semibold text-slate-200">
            Events over time
          </h2>
          <EventsOverTimeChart data={series} />
        </div>
        <div className="card">
          <h2 className="mb-4 text-sm font-semibold text-slate-200">Live feed</h2>
          <LiveEventFeed events={feed} />
        </div>
      </div>

      <div className="card">
        <h2 className="mb-4 text-sm font-semibold text-slate-200">Events by type</h2>
        <EventsByTypeChart byType={byType} />
      </div>
    </div>
  );
}
