// Small formatting helpers shared across views.

export function formatNumber(n: number): string {
  if (!Number.isFinite(n)) return "0";
  if (Math.abs(n) >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (Math.abs(n) >= 1_000) return `${(n / 1_000).toFixed(1)}k`;
  return String(n);
}

export function formatPercent(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`;
}

export function formatRate(eps: number): string {
  return `${eps.toFixed(2)}/s`;
}

/** epoch seconds -> "14:32:07" local time. */
export function formatClock(epochSeconds: number): string {
  if (!epochSeconds) return "—";
  return new Date(epochSeconds * 1000).toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

/** epoch seconds -> "3s ago". */
export function formatRelative(epochSeconds: number, now = Date.now() / 1000): string {
  if (!epochSeconds) return "—";
  const diff = Math.max(0, Math.round(now - epochSeconds));
  if (diff < 1) return "just now";
  if (diff < 60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.round(diff / 60)}m ago`;
  return `${Math.round(diff / 3600)}h ago`;
}

/** Stable-ish color per event type for charts/legends. */
export const EVENT_COLORS: Record<string, string> = {
  page_view: "#06b6d4",
  click: "#6366f1",
  signup: "#22c55e",
  purchase: "#f59e0b",
  add_to_cart: "#a855f7",
  search: "#14b8a6",
  video_play: "#ec4899",
  api_error: "#ef4444",
  login: "#3b82f6",
  logout: "#64748b",
};

const PALETTE = [
  "#06b6d4",
  "#6366f1",
  "#22c55e",
  "#f59e0b",
  "#a855f7",
  "#14b8a6",
  "#ec4899",
  "#ef4444",
  "#3b82f6",
  "#64748b",
];

export function colorForType(name: string, index = 0): string {
  return EVENT_COLORS[name] || PALETTE[index % PALETTE.length];
}
