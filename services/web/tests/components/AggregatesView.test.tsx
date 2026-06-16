import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import AggregatesView from "@/components/AggregatesView";

describe("AggregatesView (demo mode, no backend)", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders rolling windows from bundled demo data", async () => {
    render(<AggregatesView />);
    await waitFor(() => {
      expect(screen.getByTestId("demo-badge")).toBeInTheDocument();
    });
    expect(screen.getByText(/1-minute window/i)).toBeInTheDocument();
    expect(screen.getByText(/5-minute window/i)).toBeInTheDocument();
    // Stat cards present.
    expect(screen.getByText(/total events/i)).toBeInTheDocument();
  });

  it("surfaces a real HTTP error instead of masking it with demo data", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "server exploded" }), { status: 500 })
      )
    );
    render(<AggregatesView />);
    await waitFor(() => {
      expect(screen.getByText(/server exploded/i)).toBeInTheDocument();
    });
    expect(screen.queryByTestId("demo-badge")).not.toBeInTheDocument();
  });
});
