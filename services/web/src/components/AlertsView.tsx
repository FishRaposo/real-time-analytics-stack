"use client";

import { useState } from "react";
import { Bell, BellRing, Plus, ShieldAlert } from "lucide-react";
import apiClient, { ApiError, isNetworkError } from "@/lib/api";
import { useApiData } from "@/lib/useApiData";
import {
  buildAlertsResponse,
  MOCK_ALERT_RULES,
  seedEvents,
} from "@/lib/mockData";
import DemoBadge, { DemoWriteNotice } from "@/components/DemoBadge";
import EventBadge from "@/components/EventBadge";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { formatRelative } from "@/lib/format";
import type {
  AlertComparison,
  AlertMetric,
  AlertRule,
  AlertRulePayload,
  AlertsResponse,
  FiredAlert,
} from "@/types";

const METRICS: { value: AlertMetric; label: string }[] = [
  { value: "event_rate", label: "Event rate (events/sec)" },
  { value: "error_rate", label: "Error rate (0–1)" },
  { value: "event_count", label: "Event count" },
  { value: "unique_users", label: "Unique users" },
];

function SeverityPill({ severity }: { severity: FiredAlert["severity"] }) {
  const styles =
    severity === "critical"
      ? "border-red-500/40 bg-red-500/10 text-red-300"
      : "border-amber-500/40 bg-amber-500/10 text-amber-300";
  return (
    <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${styles}`}>
      {severity}
    </span>
  );
}

export default function AlertsView() {
  const { data, loading, error, source, refetch } = useApiData<AlertsResponse>(
    () => apiClient.getAlerts(),
    () => buildAlertsResponse(MOCK_ALERT_RULES, seedEvents(Date.now() / 1000), Date.now() / 1000)
  );

  // Create-rule form state.
  const [form, setForm] = useState<AlertRulePayload>({
    name: "",
    metric: "error_rate",
    threshold: 0.25,
    window_seconds: 60,
    comparison: "gt",
    event_name: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [submitMsg, setSubmitMsg] = useState<string | null>(null);
  const [submitErr, setSubmitErr] = useState<string | null>(null);
  const [demoWrite, setDemoWrite] = useState(false);

  const update = (patch: Partial<AlertRulePayload>) =>
    setForm((f) => ({ ...f, ...patch }));

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setSubmitMsg(null);
    setSubmitErr(null);
    setDemoWrite(false);

    const payload: AlertRulePayload = {
      name: form.name.trim(),
      metric: form.metric,
      threshold: Number(form.threshold),
      window_seconds: Number(form.window_seconds) || 60,
      comparison: form.comparison,
      event_name: form.event_name?.trim() ? form.event_name.trim() : null,
    };

    try {
      const res = await apiClient.createAlert(payload);
      setSubmitMsg(`Rule "${res.rule.name}" created.`);
      refetch();
    } catch (err) {
      if (isNetworkError(err)) {
        // Demo mode: simulate success locally without persisting.
        setDemoWrite(true);
        setSubmitMsg(`Rule "${payload.name}" registered (demo).`);
      } else if (err instanceof ApiError) {
        setSubmitErr(`${err.message} (HTTP ${err.status})`);
      } else {
        setSubmitErr(err instanceof Error ? err.message : "Failed to create rule");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Alerts</h1>
          <p className="text-sm text-slate-400">
            Threshold rules from <code className="text-brand-400">GET/POST /alerts</code>
          </p>
        </div>
        <DemoBadge source={source} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Rules + recent alerts */}
        <div className="space-y-6 lg:col-span-2">
          {loading && !data ? (
            <LoadingState label="Loading alert rules…" />
          ) : error ? (
            <ErrorState message={error} onRetry={refetch} />
          ) : data ? (
            <>
              {data.active.length > 0 && (
                <div className="card border-red-900/60 bg-red-950/20">
                  <div className="mb-3 flex items-center gap-2 text-red-300">
                    <BellRing className="h-4 w-4" />
                    <h2 className="text-sm font-semibold">
                      Active alerts ({data.active.length})
                    </h2>
                  </div>
                  <ul className="space-y-2" data-testid="active-alerts">
                    {data.active.map((a, i) => (
                      <li
                        key={`${a.rule_id}-${i}`}
                        className="flex items-center justify-between gap-2 rounded-lg bg-slate-950/60 px-3 py-2 text-sm"
                      >
                        <span className="text-slate-200">{a.message}</span>
                        <SeverityPill severity={a.severity} />
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="card">
                <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-200">
                  <ShieldAlert className="h-4 w-4 text-brand-400" /> Rules
                </h2>
                {data.rules.length === 0 ? (
                  <EmptyState title="No rules registered" />
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm" data-testid="rules-table">
                      <thead>
                        <tr className="border-b border-slate-800 text-xs uppercase text-slate-500">
                          <th className="py-2 pr-3 font-medium">Name</th>
                          <th className="py-2 pr-3 font-medium">Metric</th>
                          <th className="py-2 pr-3 font-medium">Condition</th>
                          <th className="py-2 pr-3 font-medium">Window</th>
                          <th className="py-2 font-medium">Scope</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/70">
                        {data.rules.map((r: AlertRule) => (
                          <tr key={r.id} className="text-slate-300">
                            <td className="py-2 pr-3 font-medium text-slate-100">
                              {r.name}
                            </td>
                            <td className="py-2 pr-3">{r.metric}</td>
                            <td className="py-2 pr-3 font-mono text-xs">
                              {r.comparison === "gt" ? ">" : "<"} {r.threshold}
                            </td>
                            <td className="py-2 pr-3">{r.window_seconds}s</td>
                            <td className="py-2">
                              {r.event_name ? (
                                <EventBadge name={r.event_name} />
                              ) : (
                                <span className="text-slate-500">all events</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <div className="card">
                <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-200">
                  <Bell className="h-4 w-4 text-amber-400" /> Recent alerts
                </h2>
                {data.recent_alerts.length === 0 ? (
                  <EmptyState title="No alerts fired" hint="Recently fired alerts show here." />
                ) : (
                  <ul className="space-y-2" data-testid="recent-alerts">
                    {data.recent_alerts
                      .slice()
                      .reverse()
                      .map((a, i) => (
                        <li
                          key={`${a.rule_id}-${a.triggered_at}-${i}`}
                          className="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-sm"
                        >
                          <div className="min-w-0">
                            <div className="truncate text-slate-200">{a.rule_name}</div>
                            <div className="truncate text-xs text-slate-500">
                              {a.message}
                            </div>
                          </div>
                          <div className="flex shrink-0 items-center gap-2">
                            <SeverityPill severity={a.severity} />
                            <span className="text-xs text-slate-500">
                              {formatRelative(a.triggered_at)}
                            </span>
                          </div>
                        </li>
                      ))}
                  </ul>
                )}
              </div>
            </>
          ) : null}
        </div>

        {/* Create-rule form */}
        <div className="card h-fit">
          <h2 className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-200">
            <Plus className="h-4 w-4 text-brand-400" /> New alert rule
          </h2>
          <form onSubmit={onSubmit} className="space-y-3" data-testid="create-rule-form">
            <div>
              <label className="label" htmlFor="rule-name">
                Name
              </label>
              <input
                id="rule-name"
                className="field"
                required
                placeholder="High error rate"
                value={form.name}
                onChange={(e) => update({ name: e.target.value })}
              />
            </div>
            <div>
              <label className="label" htmlFor="rule-metric">
                Metric
              </label>
              <select
                id="rule-metric"
                className="field"
                value={form.metric}
                onChange={(e) => update({ metric: e.target.value as AlertMetric })}
              >
                {METRICS.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label" htmlFor="rule-comparison">
                  Comparison
                </label>
                <select
                  id="rule-comparison"
                  className="field"
                  value={form.comparison}
                  onChange={(e) =>
                    update({ comparison: e.target.value as AlertComparison })
                  }
                >
                  <option value="gt">greater than</option>
                  <option value="lt">less than</option>
                </select>
              </div>
              <div>
                <label className="label" htmlFor="rule-threshold">
                  Threshold
                </label>
                <input
                  id="rule-threshold"
                  className="field"
                  type="number"
                  step="any"
                  min="0"
                  required
                  value={form.threshold}
                  onChange={(e) => update({ threshold: Number(e.target.value) })}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label" htmlFor="rule-window">
                  Window (s)
                </label>
                <input
                  id="rule-window"
                  className="field"
                  type="number"
                  min="1"
                  max="3600"
                  value={form.window_seconds}
                  onChange={(e) => update({ window_seconds: Number(e.target.value) })}
                />
              </div>
              <div>
                <label className="label" htmlFor="rule-event">
                  Event (optional)
                </label>
                <input
                  id="rule-event"
                  className="field"
                  placeholder="all events"
                  value={form.event_name ?? ""}
                  onChange={(e) => update({ event_name: e.target.value })}
                />
              </div>
            </div>
            <button type="submit" className="btn-primary w-full" disabled={submitting}>
              {submitting ? "Creating…" : "Create rule"}
            </button>
            {submitMsg && (
              <p className="rounded-lg border border-green-500/30 bg-green-500/10 px-3 py-2 text-xs text-green-300">
                {submitMsg}
              </p>
            )}
            {submitErr && (
              <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">
                {submitErr}
              </p>
            )}
            {demoWrite && <DemoWriteNotice source="demo" />}
          </form>
        </div>
      </div>
    </div>
  );
}
