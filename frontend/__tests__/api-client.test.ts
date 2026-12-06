import { afterEach, describe, expect, it, vi } from "vitest";
import { apiClient, ApiError } from "@/lib/api-client";

describe("apiClient foundation", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("includes credentials and throws typed ApiError on non-OK responses", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Invalid email or password." }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      })
    );

    await expect(
      apiClient.login({ email: "user@example.com", password: "wrong" })
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 401,
      message: "Invalid email or password.",
    } satisfies Partial<ApiError>);

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/auth/login"),
      expect.objectContaining({ credentials: "include" })
    );
  });

  it("redirects to /login on unrecoverable 401 from dashboard routes", async () => {
    const assignMock = vi.fn();
    Object.defineProperty(window, "location", {
      value: { pathname: "/dashboard/links", assign: assignMock },
      writable: true,
      configurable: true,
    });

    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Authentication required." }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      })
    );

    await expect(apiClient.listUrls()).rejects.toBeInstanceOf(ApiError);
    expect(assignMock).toHaveBeenCalledWith("/login");
  });

  it("refreshes token and retries exportAnalyticsCsv on 401, or redirects when refresh fails", async () => {
    const assignMock = vi.fn();
    Object.defineProperty(window, "location", {
      value: { pathname: "/dashboard/links/url-1/analytics", assign: assignMock },
      writable: true,
      configurable: true,
    });

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Expired" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: "fresh_token",
            token_type: "bearer",
            expires_in: 1800,
            user: { id: "u1", name: "A", email: "a@b.com", role: "user", is_active: true, default_expiration_days: null, created_at: "2026-01-01T00:00:00Z" },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      )
      .mockResolvedValueOnce(
        new Response("clicked_at,country\n2026-01-01,US\n", {
          status: 200,
          headers: {
            "Content-Type": "text/csv",
            "Content-Disposition": 'attachment; filename="linkpulse-demo-analytics.csv"',
          },
        })
      );

    const exported = await apiClient.exportAnalyticsCsv("url-1", { period: "7d" });
    expect(exported.filename).toBe("linkpulse-demo-analytics.csv");
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(assignMock).not.toHaveBeenCalled();

    // Now simulate failed refresh on 401 -> redirects to /login
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: "Expired" }), { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: "Revoked" }), { status: 401 }));

    await expect(apiClient.exportAnalyticsCsv("url-1")).rejects.toBeInstanceOf(ApiError);
    expect(assignMock).toHaveBeenCalledWith("/login");
  });
});
