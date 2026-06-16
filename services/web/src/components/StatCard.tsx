"use client";

import type { ReactNode } from "react";
import clsx from "clsx";

export interface StatCardProps {
  label: string;
  value: ReactNode;
  icon?: ReactNode;
  sublabel?: string;
  accent?: "brand" | "green" | "red" | "amber" | "violet";
  pulse?: boolean;
}

const ACCENTS: Record<NonNullable<StatCardProps["accent"]>, string> = {
  brand: "text-brand-400",
  green: "text-green-400",
  red: "text-red-400",
  amber: "text-amber-400",
  violet: "text-violet-400",
};

export default function StatCard({
  label,
  value,
  icon,
  sublabel,
  accent = "brand",
  pulse = false,
}: StatCardProps) {
  return (
    <div className="card flex flex-col gap-2" data-testid="stat-card">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wide text-slate-400">
          {label}
        </span>
        <span className={clsx(ACCENTS[accent], pulse && "animate-pulse-dot")}>
          {icon}
        </span>
      </div>
      <span
        className={clsx("text-3xl font-bold tabular-nums", ACCENTS[accent])}
        data-testid="stat-value"
      >
        {value}
      </span>
      {sublabel && <span className="text-xs text-slate-500">{sublabel}</span>}
    </div>
  );
}
