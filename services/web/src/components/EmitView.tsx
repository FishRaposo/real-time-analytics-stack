"use client";

import { useState } from "react";
import { CheckCircle2, Send } from "lucide-react";
import apiClient, { ApiError, isNetworkError } from "@/lib/api";
import { EVENT_TYPES } from "@/lib/mockData";
import DemoBadge, { DemoWriteNotice } from "@/components/DemoBadge";
import EventBadge from "@/components/EventBadge";
import { formatClock } from "@/lib/format";
import type { DataSource, EventPayload } from "@/types";

interface SentItem {
  event_name: string;
  user_id: string;
  at: number;
  demo: boolean;
}

export default function EmitView() {
  const [eventName, setEventName] = useState<string>("page_view");
  const [userId, setUserId] = useState<string>("user_100");
  const [propsText, setPropsText] = useState<string>('{"page": "/home"}');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [source, setSource] = useState<DataSource>("live");
  const [demoWrite, setDemoWrite] = useState(false);
  const [sent, setSent] = useState<SentItem[]>([]);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setDemoWrite(false);

    let properties: Record<string, unknown> = {};
    if (propsText.trim()) {
      try {
        const parsed = JSON.parse(propsText);
        if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
          properties = parsed;
        } else {
          setError("Properties must be a JSON object.");
          return;
        }
      } catch {
        setError("Properties must be valid JSON.");
        return;
      }
    }

    const payload: EventPayload = {
      event_name: eventName.trim(),
      user_id: userId.trim(),
      properties,
    };

    setSubmitting(true);
    try {
      await apiClient.postEvent(payload);
      setSource("live");
      setSent((s) =>
        [{ event_name: payload.event_name, user_id: payload.user_id, at: Date.now() / 1000, demo: false }, ...s].slice(0, 15)
      );
    } catch (err) {
      if (isNetworkError(err)) {
        setSource("demo");
        setDemoWrite(true);
        setSent((s) =>
          [{ event_name: payload.event_name, user_id: payload.user_id, at: Date.now() / 1000, demo: true }, ...s].slice(0, 15)
        );
      } else if (err instanceof ApiError) {
        setError(`${err.message} (HTTP ${err.status})`);
      } else {
        setError(err instanceof Error ? err.message : "Failed to emit event");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Emit Event</h1>
          <p className="text-sm text-slate-400">
            Ingest a single event via <code className="text-brand-400">POST /events</code>
          </p>
        </div>
        <DemoBadge source={source} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form onSubmit={onSubmit} className="card space-y-4" data-testid="emit-form">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="emit-name">
                Event name
              </label>
              <input
                id="emit-name"
                className="field"
                required
                list="event-types"
                value={eventName}
                onChange={(e) => setEventName(e.target.value)}
              />
              <datalist id="event-types">
                {EVENT_TYPES.map((t) => (
                  <option key={t} value={t} />
                ))}
              </datalist>
            </div>
            <div>
              <label className="label" htmlFor="emit-user">
                User ID
              </label>
              <input
                id="emit-user"
                className="field"
                required
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
              />
            </div>
          </div>
          <div>
            <label className="label" htmlFor="emit-props">
              Properties (JSON)
            </label>
            <textarea
              id="emit-props"
              className="field h-28 font-mono text-xs"
              value={propsText}
              onChange={(e) => setPropsText(e.target.value)}
              spellCheck={false}
            />
            <p className="mt-1 text-xs text-slate-500">
              Reserved PII keys (password, ssn, credit_card) are rejected by the API.
            </p>
          </div>
          <button type="submit" className="btn-primary w-full" disabled={submitting}>
            <Send className="h-4 w-4" />
            {submitting ? "Sending…" : "Emit event"}
          </button>
          {error && (
            <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">
              {error}
            </p>
          )}
          {demoWrite && <DemoWriteNotice source="demo" />}
        </form>

        <div className="card">
          <h2 className="mb-3 text-sm font-semibold text-slate-200">Recently emitted</h2>
          {sent.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              Events you emit appear here.
            </p>
          ) : (
            <ul className="space-y-2" data-testid="emitted-list">
              {sent.map((item, i) => (
                <li
                  key={`${item.event_name}-${item.at}-${i}`}
                  className="flex items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-sm"
                >
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="h-4 w-4 text-green-400" />
                    <EventBadge name={item.event_name} />
                    <span className="text-slate-400">{item.user_id}</span>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-500">
                    {item.demo && (
                      <span className="rounded bg-amber-500/10 px-1.5 py-0.5 text-amber-300">
                        demo
                      </span>
                    )}
                    {formatClock(item.at)}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
