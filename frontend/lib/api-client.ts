import { clearAuthSession, getAccessToken, setAccessToken } from "@/lib/auth";
import type {
  AbuseReport,
  AdminPlatformStats,
  ApiKey,
  ApiKeyCreated,
  BreakdownItem,
  CampaignAnalyticsItem,
  DailyClicksItem,
  DashboardOverview,
  HourlyClicksItem,
  LinkAnalyticsSummary,
  PaginatedUrls,
  QrCodeData,
  ShortUrl,
  TokenResponse,
  User,
} from "@/types";

export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  details?: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

let refreshInFlight: Promise<string | null> | null = null;

async function attemptTokenRefresh(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/auth/refresh`, {
        method: "POST",
        credentials: "include",
      });
      if (!response.ok) {
        clearAuthSession();
        return null;
      }
      const data: TokenResponse = await response.json();
      setAccessToken(data.access_token);
      return data.access_token;
    } catch {
      clearAuthSession();
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

function redirectToLoginOnUnauthorized(): void {
  clearAuthSession();
  if (typeof window !== "undefined") {
    const current = window.location.pathname;
    if (current.startsWith("/dashboard") && current !== "/login") {
      window.location.assign("/login");
    }
  }
}

async function request<T>(
  path: string,
  options: RequestInit & { skipAuthRefresh?: boolean } = {}
): Promise<T> {
  const { skipAuthRefresh = false, headers, ...rest } = options;
  const token = getAccessToken();

  const mergedHeaders = new Headers(headers);
  if (!mergedHeaders.has("Content-Type") && rest.body && !(rest.body instanceof FormData)) {
    mergedHeaders.set("Content-Type", "application/json");
  }
  if (token && !mergedHeaders.has("Authorization")) {
    mergedHeaders.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: mergedHeaders,
    credentials: "include",
  });

  if (response.status === 401 && !skipAuthRefresh && !path.startsWith("/api/v1/auth/")) {
    const newToken = await attemptTokenRefresh();
    if (newToken) {
      mergedHeaders.set("Authorization", `Bearer ${newToken}`);
      const retryResp = await fetch(`${API_BASE_URL}${path}`, {
        ...rest,
        headers: mergedHeaders,
        credentials: "include",
      });
      if (retryResp.ok) {
        if (retryResp.status === 204) return undefined as T;
        return (await retryResp.json()) as T;
      }
      if (retryResp.status === 401) {
        redirectToLoginOnUnauthorized();
      }
      const retryErr = await retryResp.json().catch(() => ({}));
      throw new ApiError(retryErr.detail || "Request failed", retryResp.status, retryErr);
    }
    redirectToLoginOnUnauthorized();
  }

  if (!response.ok) {
    if (response.status === 401) {
      redirectToLoginOnUnauthorized();
    }
    const errBody = await response.json().catch(() => ({}));
    const message =
      typeof errBody.detail === "string"
        ? errBody.detail
        : errBody.message || `Request failed with status ${response.status}`;
    throw new ApiError(message, response.status, errBody);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const apiClient = {
  // Auth
  register(payload: { name: string; email: string; password: string }): Promise<TokenResponse> {
    return request<TokenResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
      skipAuthRefresh: true,
    });
  },
  login(payload: { email: string; password: string }): Promise<TokenResponse> {
    return request<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
      skipAuthRefresh: true,
    });
  },
  logout(): Promise<{ message: string }> {
    return request<{ message: string }>("/api/v1/auth/logout", {
      method: "POST",
      skipAuthRefresh: true,
    });
  },
  getMe(): Promise<User> {
    return request<User>("/api/v1/auth/me");
  },
  updateProfile(payload: {
    name?: string;
    default_expiration_days?: number | null;
    clear_default_expiration?: boolean;
  }): Promise<User> {
    return request<User>("/api/v1/auth/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  changePassword(payload: { current_password: string; new_password: string }): Promise<{ message: string }> {
    return request<{ message: string }>("/api/v1/auth/change-password", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  deleteAccount(): Promise<void> {
    return request<void>("/api/v1/auth/account", { method: "DELETE" });
  },
  listApiKeys(): Promise<ApiKey[]> {
    return request<ApiKey[]>("/api/v1/auth/api-keys");
  },
  createApiKey(name: string): Promise<ApiKeyCreated> {
    return request<ApiKeyCreated>("/api/v1/auth/api-keys", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
  },
  revokeApiKey(id: string): Promise<ApiKey> {
    return request<ApiKey>(`/api/v1/auth/api-keys/${id}`, { method: "DELETE" });
  },

  // URLs
  createUrl(payload: {
    original_url: string;
    title?: string;
    custom_alias?: string;
    expires_at?: string;
    password?: string;
    utm_source?: string;
    utm_medium?: string;
    utm_campaign?: string;
    utm_content?: string;
    utm_term?: string;
  }): Promise<ShortUrl> {
    return request<ShortUrl>("/api/v1/urls", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  listUrls(params?: {
    search?: string;
    status?: string;
    created_from?: string;
    created_to?: string;
    sort_by?: string;
    sort_order?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedUrls> {
    const query = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== "") {
          query.set(k, String(v));
        }
      });
    }
    const qs = query.toString();
    return request<PaginatedUrls>(`/api/v1/urls${qs ? `?${qs}` : ""}`);
  },
  getDashboard(period = "30d"): Promise<DashboardOverview> {
    return request<DashboardOverview>(`/api/v1/urls/dashboard?period=${encodeURIComponent(period)}`);
  },
  getCampaigns(): Promise<CampaignAnalyticsItem[]> {
    return request<CampaignAnalyticsItem[]>("/api/v1/urls/campaigns");
  },
  getUrl(id: string): Promise<ShortUrl> {
    return request<ShortUrl>(`/api/v1/urls/${id}`);
  },
  updateUrl(
    id: string,
    payload: {
      original_url?: string;
      title?: string;
      custom_alias?: string;
      expires_at?: string | null;
      clear_expiration?: boolean;
      password?: string;
      clear_password?: boolean;
      is_active?: boolean;
    }
  ): Promise<ShortUrl> {
    return request<ShortUrl>(`/api/v1/urls/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  deleteUrl(id: string): Promise<void> {
    return request<void>(`/api/v1/urls/${id}`, { method: "DELETE" });
  },
  disableUrl(id: string): Promise<ShortUrl> {
    return request<ShortUrl>(`/api/v1/urls/${id}/disable`, { method: "POST" });
  },
  enableUrl(id: string): Promise<ShortUrl> {
    return request<ShortUrl>(`/api/v1/urls/${id}/enable`, { method: "POST" });
  },
  generateQr(id: string, format: "png" | "svg" = "png", size = 256): Promise<QrCodeData> {
    return request<QrCodeData>(`/api/v1/urls/${id}/qr`, {
      method: "POST",
      body: JSON.stringify({ format, size }),
    });
  },

  // Analytics
  getLinkAnalytics(
    id: string,
    params?: { period?: string; start_date?: string; end_date?: string }
  ): Promise<LinkAnalyticsSummary> {
    const query = new URLSearchParams();
    if (params?.period) query.set("period", params.period);
    if (params?.start_date) query.set("start_date", params.start_date);
    if (params?.end_date) query.set("end_date", params.end_date);
    const qs = query.toString();
    return request<LinkAnalyticsSummary>(`/api/v1/urls/${id}/analytics${qs ? `?${qs}` : ""}`);
  },
  getDailyAnalytics(id: string, period?: string): Promise<DailyClicksItem[]> {
    const qs = period ? `?period=${encodeURIComponent(period)}` : "";
    return request<DailyClicksItem[]>(`/api/v1/urls/${id}/analytics/daily${qs}`);
  },
  getHourlyAnalytics(id: string, period?: string): Promise<HourlyClicksItem[]> {
    const qs = period ? `?period=${encodeURIComponent(period)}` : "";
    return request<HourlyClicksItem[]>(`/api/v1/urls/${id}/analytics/hourly${qs}`);
  },
  getReferrers(id: string, period?: string): Promise<BreakdownItem[]> {
    const qs = period ? `?period=${encodeURIComponent(period)}` : "";
    return request<BreakdownItem[]>(`/api/v1/urls/${id}/analytics/referrers${qs}`);
  },
  async exportAnalyticsCsv(
    id: string,
    params?: { period?: string; start_date?: string; end_date?: string }
  ): Promise<{ blob: Blob; filename: string }> {
    const query = new URLSearchParams();
    if (params?.period) query.set("period", params.period);
    if (params?.start_date) query.set("start_date", params.start_date);
    if (params?.end_date) query.set("end_date", params.end_date);
    const qs = query.toString();
    const token = getAccessToken();
    const headers: Record<string, string> = {};
    if (token) headers.Authorization = `Bearer ${token}`;
    const resp = await fetch(`${API_BASE_URL}/api/v1/urls/${id}/analytics/export${qs ? `?${qs}` : ""}`, {
      credentials: "include",
      headers,
    });
    if (!resp.ok) {
      throw new ApiError("Failed to export analytics CSV", resp.status);
    }
    const disposition = resp.headers.get("content-disposition") || "";
    const match = disposition.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : `linkpulse-analytics-${id}.csv`;
    const blob = await resp.blob();
    return { blob, filename };
  },

  // Admin
  getAdminStats(): Promise<AdminPlatformStats> {
    return request<AdminPlatformStats>("/api/v1/admin/stats");
  },
  listAbuseReports(): Promise<AbuseReport[]> {
    return request<AbuseReport[]>("/api/v1/admin/reports");
  },
  resolveAbuseReport(reportId: string, disableLink = true): Promise<AbuseReport> {
    return request<AbuseReport>(
      `/api/v1/admin/reports/${reportId}/resolve?disable_link=${disableLink ? "true" : "false"}`,
      { method: "POST" }
    );
  },
  adminDisableUrl(urlId: string): Promise<ShortUrl> {
    return request<ShortUrl>(`/api/v1/admin/urls/${urlId}/disable`, { method: "POST" });
  },
  listAdminUsers(): Promise<User[]> {
    return request<User[]>("/api/v1/admin/users");
  },
  toggleAdminUser(userId: string): Promise<User> {
    return request<User>(`/api/v1/admin/users/${userId}/toggle`, { method: "POST" });
  },
};
