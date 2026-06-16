import { test, expect } from "@playwright/test";

// Smoke test over the demo-mode UI. No backend is required: with nothing on
// :8000 the app falls back to the client-side simulator and demo data, so each
// view should still render its core surface.

test("live dashboard renders and enters demo mode", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle(/Real-Time Analytics/i);
  await expect(page.getByTestId("live-dashboard")).toBeVisible();
  // With no backend, the connection status should show the simulated stream.
  await expect(page.getByTestId("connection-status")).toBeVisible();
  // Stat cards render.
  await expect(page.getByTestId("stat-card").first()).toBeVisible();
});

test("navigation reaches every view", async ({ page }) => {
  await page.goto("/aggregates");
  await expect(page.getByRole("heading", { name: /rolling aggregates/i })).toBeVisible();
  await expect(page.getByTestId("demo-badge")).toBeVisible();

  await page.goto("/alerts");
  await expect(page.getByRole("heading", { name: /alerts/i })).toBeVisible();
  await expect(page.getByTestId("create-rule-form")).toBeVisible();

  await page.goto("/query");
  await expect(page.getByRole("heading", { name: /historical query/i })).toBeVisible();
  await expect(page.getByTestId("replay-button")).toBeVisible();

  await page.goto("/emit");
  await expect(page.getByRole("heading", { name: /emit event/i })).toBeVisible();
  await expect(page.getByTestId("emit-form")).toBeVisible();
});

test("running a query in demo mode returns results", async ({ page }) => {
  await page.goto("/query");
  await page.getByRole("button", { name: /run query/i }).click();
  // Either results table or an empty-state message appears.
  await expect(
    page.getByTestId("query-results").or(page.getByText(/no matching events/i))
  ).toBeVisible();
});
