import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { ApiError, NetworkError, isNetworkError, apiClient } from "@/lib/api";

describe("api client error semantics", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("throws NetworkError when fetch rejects (backend unreachable)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch"))
    );
    await expect(apiClient.getAggregates()).rejects.toBeInstanceOf(NetworkError);
  });

  it("throws ApiError on a real HTTP 4xx/5xx", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "boom" }), { status: 500 })
      )
    );
    const err = await apiClient.getAlerts().catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(500);
    expect(isNetworkError(err)).toBe(false);
  });

  it("parses a successful JSON body", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ status: "replayed", replayed: 5, skipped: 0 }), {
          status: 200,
        })
      )
    );
    const res = await apiClient.replay();
    expect(res.replayed).toBe(5);
  });

  it("derives a ws:// url from the http base", () => {
    expect(apiClient.liveSocketUrl()).toMatch(/^ws:\/\/.*\/ws\/live$/);
  });
});
