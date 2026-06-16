"use client";

import { FlaskConical } from "lucide-react";
import type { DataSource } from "@/types";

/**
 * Visible indicator that the UI is serving bundled mock data because the
 * backend was unreachable. Renders nothing in live mode.
 */
export default function DemoBadge({
  source,
  className = "",
}: {
  source: DataSource;
  className?: string;
}) {
  if (source !== "demo") return null;
  return (
    <span
      data-testid="demo-badge"
      title="Backend unreachable — showing bundled demo data. Nothing is persisted."
      className={`inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-xs font-medium text-amber-300 ${className}`}
    >
      <FlaskConical className="h-3.5 w-3.5" />
      Demo mode
    </span>
  );
}

/** Inline notice for write actions while in demo mode. */
export function DemoWriteNotice({ source }: { source: DataSource }) {
  if (source !== "demo") return null;
  return (
    <p
      data-testid="demo-write-notice"
      className="mt-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-300"
    >
      Demo mode — this action is simulated locally and not persisted to a backend.
    </p>
  );
}
