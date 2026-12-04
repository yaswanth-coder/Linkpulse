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
});
