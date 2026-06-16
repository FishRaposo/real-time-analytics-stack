"use client";

import { colorForType } from "@/lib/format";

/** A small colored pill for an event-type name. */
export default function EventBadge({ name }: { name: string }) {
  const color = colorForType(name);
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-medium"
      style={{ color, backgroundColor: `${color}1a` }}
    >
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{ backgroundColor: color }}
        aria-hidden
      />
      {name}
    </span>
  );
}
