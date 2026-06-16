import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import LiveEventFeed from "@/components/LiveEventFeed";
import type { AnalyticsEvent } from "@/types";

const events: AnalyticsEvent[] = [
  { event_name: "page_view", user_id: "user_100", properties: {}, timestamp: 1_700_000_000 },
  { event_name: "api_error", user_id: "user_101", properties: { status: "error" }, timestamp: 1_700_000_010 },
];

describe("LiveEventFeed", () => {
  it("renders one row per event with the user id", () => {
    render(<LiveEventFeed events={events} />);
    const feed = screen.getByTestId("live-event-feed");
    expect(feed.querySelectorAll("li")).toHaveLength(2);
    expect(screen.getByText("user_100")).toBeInTheDocument();
    expect(screen.getByText("user_101")).toBeInTheDocument();
  });

  it("shows an empty state with no events", () => {
    render(<LiveEventFeed events={[]} />);
    expect(screen.getByText(/no events yet/i)).toBeInTheDocument();
  });
});
