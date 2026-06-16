import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import StatCard from "@/components/StatCard";
import { Activity } from "lucide-react";

describe("StatCard", () => {
  it("renders label and value", () => {
    render(<StatCard label="Events received" value="1.2k" icon={<Activity />} />);
    expect(screen.getByText("Events received")).toBeInTheDocument();
    expect(screen.getByTestId("stat-value")).toHaveTextContent("1.2k");
  });

  it("renders a sublabel when provided", () => {
    render(<StatCard label="Errors" value="3" sublabel="last 1m" accent="red" />);
    expect(screen.getByText("last 1m")).toBeInTheDocument();
  });
});
