import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import DemoBadge, { DemoWriteNotice } from "@/components/DemoBadge";

describe("DemoBadge", () => {
  it("shows the indicator in demo mode", () => {
    render(<DemoBadge source="demo" />);
    expect(screen.getByTestId("demo-badge")).toHaveTextContent(/demo mode/i);
  });

  it("renders nothing in live mode", () => {
    const { container } = render(<DemoBadge source="live" />);
    expect(container).toBeEmptyDOMElement();
  });

  it("write notice explains nothing is persisted in demo mode", () => {
    render(<DemoWriteNotice source="demo" />);
    expect(screen.getByTestId("demo-write-notice")).toHaveTextContent(
      /not persisted/i
    );
  });

  it("write notice is hidden in live mode", () => {
    const { container } = render(<DemoWriteNotice source="live" />);
    expect(container).toBeEmptyDOMElement();
  });
});
