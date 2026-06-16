import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import AlertsView from "@/components/AlertsView";

// Simulate "no backend": fetch always rejects -> demo fallback path.
describe("AlertsView (demo mode, no backend)", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("falls back to bundled rules and shows the Demo mode badge", async () => {
    render(<AlertsView />);
    await waitFor(() => {
      expect(screen.getByTestId("demo-badge")).toBeInTheDocument();
    });
    const rulesTable = screen.getByTestId("rules-table");
    expect(rulesTable).toBeInTheDocument();
    // Seeded default rules from the API are mirrored in mock data. Scope the
    // lookup to the rules table since names also appear in alert messages.
    const { getByText } = within(rulesTable);
    expect(getByText("High error rate")).toBeInTheDocument();
    expect(getByText("Event rate spike")).toBeInTheDocument();
  });

  it("renders the create-rule form", async () => {
    render(<AlertsView />);
    await waitFor(() => expect(screen.getByTestId("create-rule-form")).toBeInTheDocument());
    expect(screen.getByLabelText(/name/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /create rule/i })).toBeInTheDocument();
  });
});
