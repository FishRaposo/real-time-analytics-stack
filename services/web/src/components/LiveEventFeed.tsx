"use client";

import EventBadge from "@/components/EventBadge";
import { EmptyState } from "@/components/StateViews";
import { formatClock } from "@/lib/format";
import type { AnalyticsEvent } from "@/types";

/** Scrolling list of the most recent events, newest first. */
export default function LiveEventFeed({ events }: { events: AnalyticsEvent[] }) {
  if (!events.length) {
    return <EmptyState title="No events yet" hint="Incoming events stream in here live." />;
  }
  return (
    <ul
      className="max-h-[28rem] space-y-1.5 overflow-y-auto pr-1"
      data-testid="live-event-feed"
    >
      {events.map((e, i) => {
        const ts = e.timestamp || e.ingested_at || 0;
        const key = `${e.event_name}-${e.user_id}-${ts}-${i}`;
        return (
          <li
            key={key}
            className="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-sm animate-fade-in"
          >
            <div className="flex min-w-0 items-center gap-2">
              <EventBadge name={e.event_name} />
              <span className="truncate text-slate-400">{e.user_id}</span>
            </div>
            <span className="shrink-0 font-mono text-xs text-slate-500">
              {formatClock(ts)}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
