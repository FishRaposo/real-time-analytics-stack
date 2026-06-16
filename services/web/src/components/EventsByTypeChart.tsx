"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { colorForType } from "@/lib/format";
import { EmptyState } from "@/components/StateViews";

/** Horizontal-ish bar chart of event counts grouped by type. */
export default function EventsByTypeChart({
  byType,
}: {
  byType: Record<string, number>;
}) {
  const data = Object.entries(byType)
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 12);

  if (!data.length) {
    return <EmptyState title="No events by type yet" />;
  }

  return (
    <div className="h-64 w-full" data-testid="events-by-type-chart">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
          <XAxis
            dataKey="name"
            tick={{ fill: "#64748b", fontSize: 10 }}
            interval={0}
            angle={-30}
            textAnchor="end"
            height={64}
            stroke="#334155"
          />
          <YAxis
            allowDecimals={false}
            tick={{ fill: "#64748b", fontSize: 11 }}
            stroke="#334155"
            width={36}
          />
          <Tooltip
            cursor={{ fill: "#1e293b55" }}
            contentStyle={{
              background: "#0f172a",
              border: "1px solid #1e293b",
              borderRadius: 8,
              color: "#e2e8f0",
              fontSize: 12,
            }}
          />
          <Bar dataKey="count" radius={[4, 4, 0, 0]} isAnimationActive={false}>
            {data.map((entry, i) => (
              <Cell key={entry.name} fill={colorForType(entry.name, i)} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
