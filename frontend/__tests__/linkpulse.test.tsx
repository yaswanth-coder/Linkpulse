import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";

const pushMock = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock, replace: pushMock }),
  usePathname: () => "/dashboard/links",
  useParams: () => ({ id: "url-123" }),
}));

vi.mock("next/link", () => ({
  default: ({ children, href }: { children: React.ReactNode; href: string }) =>
    React.createElement("a", { href }, children),
}));

const setSessionUserMock = vi.fn();
vi.mock("@/hooks/use-auth", () => ({
  useAuth: () => ({
    user: {
      id: "user-1",
      name: "Alice",
      email: "alice@example.com",
      role: "user",
      is_active: true,
      default_expiration_days: null,
      created_at: "2026-01-01T00:00:00Z",
    },
    loading: false,
    setSessionUser: setSessionUserMock,
    refreshUser: vi.fn(),
    logout: vi.fn(),
  }),
}));

import { apiClient, ApiError } from "@/lib/api-client";
import { ShortenerForm } from "@/components/landing/shortener-form";
import LoginPage from "@/app/login/page";
import RegisterPage from "@/app/register/page";
import MyLinksPage from "@/app/dashboard/links/page";
import CreateLinkPage from "@/app/dashboard/links/new/page";
import LinkAnalyticsPage from "@/app/dashboard/links/[id]/analytics/page";
import CampaignsPage from "@/app/dashboard/campaigns/page";
import AdminPage from "@/app/dashboard/admin/page";

describe("LinkPulse Frontend Flows", () => {
  beforeEach(() => {
    pushMock.mockReset();
    setSessionUserMock.mockReset();
  });

  it("validates and submits registration flow", async () => {
    const user = userEvent.setup();
    const registerSpy = vi.spyOn(apiClient, "register").mockResolvedValue({
      access_token: "tok_123",
      token_type: "bearer",
      expires_in: 1800,
      user: {
        id: "u1",
        name: "Alice Rivera",
        email: "alice@example.com",
        role: "user",
        is_active: true,
        default_expiration_days: null,
        created_at: "2026-01-01T00:00:00Z",
      },
    });

    render(<RegisterPage />);

    await user.type(screen.getByLabelText("Full name"), "Alice Rivera");
    await user.type(screen.getByLabelText("Email"), "alice@example.com");
    await user.type(screen.getByLabelText("Password"), "SecurePass123");
    await user.type(screen.getByLabelText("Confirm password"), "SecurePass123");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => {
      expect(registerSpy).toHaveBeenCalledWith({
        name: "Alice Rivera",
        email: "alice@example.com",
        password: "SecurePass123",
      });
      expect(pushMock).toHaveBeenCalledWith("/dashboard");
    });
  });

  it("handles login flow", async () => {
    const user = userEvent.setup();
    const loginSpy = vi.spyOn(apiClient, "login").mockResolvedValue({
      access_token: "tok_login",
      token_type: "bearer",
      expires_in: 1800,
      user: {
        id: "u1",
        name: "Alice",
        email: "alice@example.com",
        role: "user",
        is_active: true,
        default_expiration_days: null,
        created_at: "2026-01-01T00:00:00Z",
      },
    });

    render(<LoginPage />);

    await user.type(screen.getByLabelText("Email"), "alice@example.com");
    await user.type(screen.getByLabelText("Password"), "SecurePass123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(loginSpy).toHaveBeenCalled();
      expect(pushMock).toHaveBeenCalledWith("/dashboard");
    });
  });

  it("displays API error on duplicate email registration", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "register").mockRejectedValue(
      new ApiError("An account with this email already exists.", 409)
    );

    render(<RegisterPage />);

    await user.type(screen.getByLabelText("Full name"), "Alice Rivera");
    await user.type(screen.getByLabelText("Email"), "dup@example.com");
    await user.type(screen.getByLabelText("Password"), "SecurePass123");
    await user.type(screen.getByLabelText("Confirm password"), "SecurePass123");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(
      await screen.findByText("An account with this email already exists.")
    ).toBeInTheDocument();
  });

  it("creates a custom link with UTM parameters and copies it from CreateLinkPage", async () => {
    const user = userEvent.setup();
    const writeTextSpy = vi.spyOn(navigator.clipboard, "writeText").mockResolvedValue(undefined);
    const createSpy = vi.spyOn(apiClient, "createUrl").mockResolvedValue({
      id: "url-custom",
      user_id: "user-1",
      original_url: "https://example.com/blog",
      short_code: "spring-blog",
      short_url: "http://localhost:8000/spring-blog",
      is_custom_alias: true,
      title: "Spring Blog",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
      expires_at: null,
      is_active: true,
      is_expired: false,
      has_password: false,
      click_count: 0,
      utm_source: "linkedin",
      utm_medium: "social",
      utm_campaign: "spring",
      utm_content: null,
      utm_term: null,
    });

    render(<CreateLinkPage />);

    await user.type(screen.getByLabelText(/destination url/i), "https://example.com/blog");
    await user.type(screen.getByLabelText(/link title/i), "Spring Blog");
    await user.type(screen.getByLabelText(/custom alias/i), "spring-blog");
    await user.type(screen.getByPlaceholderText(/utm_source/i), "linkedin");
    await user.click(screen.getByRole("button", { name: /create short link/i }));

    expect(await screen.findByText("http://localhost:8000/spring-blog")).toBeInTheDocument();
    expect(createSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        original_url: "https://example.com/blog",
        title: "Spring Blog",
        custom_alias: "spring-blog",
        utm_source: "linkedin",
      })
    );

    await user.click(screen.getByRole("button", { name: /^copy$/i }));
    expect(writeTextSpy).toHaveBeenCalledWith("http://localhost:8000/spring-blog");
  });

  it("creates and copies a short URL from the landing shortener form", async () => {
    const user = userEvent.setup();
    const writeTextSpy = vi.spyOn(navigator.clipboard, "writeText").mockResolvedValue(undefined);
    vi.spyOn(apiClient, "createUrl").mockResolvedValue({
      id: "url-1",
      user_id: null,
      original_url: "https://example.com/long-page",
      short_code: "aB91xKz",
      short_url: "http://localhost:8000/aB91xKz",
      is_custom_alias: false,
      title: null,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
      expires_at: null,
      is_active: true,
      is_expired: false,
      has_password: false,
      click_count: 0,
      utm_source: null,
      utm_medium: null,
      utm_campaign: null,
      utm_content: null,
      utm_term: null,
    });

    render(<ShortenerForm />);

    await user.type(screen.getByLabelText("Destination URL"), "https://example.com/long-page");
    await user.click(screen.getByRole("button", { name: /shorten url/i }));

    const shortLink = await screen.findByText("http://localhost:8000/aB91xKz");
    expect(shortLink).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /copy link/i }));
    expect(writeTextSpy).toHaveBeenCalledWith("http://localhost:8000/aB91xKz");
    expect(await screen.findByText(/copied/i)).toBeInTheDocument();
  });

  it("renders My Links and supports disabling and deleting a link", async () => {
    const user = userEvent.setup();
    const sampleUrl = {
      id: "url-123",
      user_id: "user-1",
      original_url: "https://example.com/product",
      short_code: "prod99",
      short_url: "http://localhost:8000/prod99",
      is_custom_alias: true,
      title: "Product Page",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
      expires_at: null,
      is_active: true,
      is_expired: false,
      has_password: false,
      click_count: 14,
      utm_source: null,
      utm_medium: null,
      utm_campaign: null,
      utm_content: null,
      utm_term: null,
    };

    vi.spyOn(apiClient, "listUrls").mockResolvedValue({
      items: [sampleUrl],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });
    const disableSpy = vi
      .spyOn(apiClient, "disableUrl")
      .mockResolvedValue({ ...sampleUrl, is_active: false });
    const deleteSpy = vi.spyOn(apiClient, "deleteUrl").mockResolvedValue(undefined);

    render(<MyLinksPage />);

    expect(await screen.findByText("Product Page")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /disable link/i }));
    await waitFor(() => expect(disableSpy).toHaveBeenCalledWith("url-123"));

    await user.click(screen.getByRole("button", { name: /delete link/i }));
    await user.click(screen.getByRole("button", { name: /delete permanently/i }));
    await waitFor(() => expect(deleteSpy).toHaveBeenCalledWith("url-123"));
  });

  it("renders link analytics summary from backend API", async () => {
    vi.spyOn(apiClient, "getLinkAnalytics").mockResolvedValue({
      url: {
        id: "url-123",
        user_id: "user-1",
        original_url: "https://example.com/product",
        short_code: "prod99",
        short_url: "http://localhost:8000/prod99",
        is_custom_alias: true,
        title: "Product Launch",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        expires_at: null,
        is_active: true,
        is_expired: false,
        has_password: false,
        click_count: 42,
        utm_source: null,
        utm_medium: null,
        utm_campaign: null,
        utm_content: null,
        utm_term: null,
      },
      total_clicks: 42,
      human_clicks: 39,
      bot_clicks: 3,
      estimated_unique_visitors: 28,
      daily: [{ date: "2026-01-01", clicks: 42, human_clicks: 39, unique_visitors: 28 }],
      hourly: Array.from({ length: 24 }, (_, hour) => ({ hour, clicks: hour === 12 ? 42 : 0 })),
      devices: [{ name: "Desktop", clicks: 30, percentage: 71.4 }],
      browsers: [{ name: "Chrome", clicks: 35, percentage: 83.3 }],
      operating_systems: [{ name: "Windows", clicks: 25, percentage: 59.5 }],
      referrers: [{ name: "Google", clicks: 20, percentage: 47.6 }],
      countries: [{ name: "United States", clicks: 22, percentage: 52.4 }],
      cities: [{ country: "United States", city: "New York", clicks: 12, percentage: 28.6 }],
    });

    render(<LinkAnalyticsPage />);

    expect(await screen.findByText("Product Launch")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
    expect(screen.getByText("28")).toBeInTheDocument();
    expect(screen.getByText("Google")).toBeInTheDocument();
    expect(screen.getAllByText("United States").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/New York/)).toBeInTheDocument();
  });

  it("renders UTM campaign comparisons from backend API", async () => {
    vi.spyOn(apiClient, "getCampaigns").mockResolvedValue([
      {
        utm_source: "linkedin",
        utm_medium: "social",
        utm_campaign: "spring_launch",
        link_count: 3,
        total_clicks: 120,
        estimated_unique_visitors: 88,
      },
    ]);

    render(<CampaignsPage />);

    expect(await screen.findByText("spring_launch")).toBeInTheDocument();
    expect(screen.getByText("linkedin")).toBeInTheDocument();
    expect(screen.getByText("120")).toBeInTheDocument();
  });

  it("blocks non-admin users on AdminPage", () => {
    render(<AdminPage />);
    expect(screen.getByText(/administrator access required/i)).toBeInTheDocument();
  });

  it("renders SVG QR code via data-URI img without dangerouslySetInnerHTML and revokes blob URL on download", async () => {
    const user = userEvent.setup();
    const createObjectUrlMock = vi.fn(() => "blob:mock-qr-url");
    const revokeObjectUrlMock = vi.fn();
    Object.defineProperty(URL, "createObjectURL", { value: createObjectUrlMock, configurable: true });
    Object.defineProperty(URL, "revokeObjectURL", { value: revokeObjectUrlMock, configurable: true });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    vi.spyOn(apiClient, "listUrls").mockResolvedValue({
      items: [
        {
          id: "url-qr",
          user_id: "user-1",
          original_url: "https://example.com/qr",
          short_code: "qrlink",
          short_url: "http://localhost:8000/qrlink",
          is_custom_alias: true,
          title: "QR Link",
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
          expires_at: null,
          is_active: true,
          is_expired: false,
          has_password: false,
          click_count: 0,
          utm_source: null,
          utm_medium: null,
          utm_campaign: null,
          utm_content: null,
          utm_term: null,
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "generateQr").mockResolvedValue({
      short_url: "http://localhost:8000/qrlink",
      format: "svg",
      content_type: "image/svg+xml",
      data: '<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>',
    });

    render(<MyLinksPage />);

    expect(await screen.findByText("QR Link")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /generate qr code/i }));

    const img = await screen.findByAltText("QR code for http://localhost:8000/qrlink");
    expect(img).toHaveAttribute("src", expect.stringMatching(/^data:image\/svg\+xml;utf8,/));

    await user.click(screen.getByRole("button", { name: /download/i }));
    expect(createObjectUrlMock).toHaveBeenCalled();
    expect(revokeObjectUrlMock).toHaveBeenCalledWith("blob:mock-qr-url");
  });

  it("allows editing and clearing link expiration in EditLinkModal", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "listUrls").mockResolvedValue({
      items: [
        {
          id: "url-exp",
          user_id: "user-1",
          original_url: "https://example.com/exp",
          short_code: "explink",
          short_url: "http://localhost:8000/explink",
          is_custom_alias: true,
          title: "Expiring Link",
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
          expires_at: "2027-01-01T12:00:00Z",
          is_active: true,
          is_expired: false,
          has_password: false,
          click_count: 2,
          utm_source: null,
          utm_medium: null,
          utm_campaign: null,
          utm_content: null,
          utm_term: null,
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });
    const updateSpy = vi.spyOn(apiClient, "updateUrl").mockResolvedValue({
      id: "url-exp",
      user_id: "user-1",
      original_url: "https://example.com/exp",
      short_code: "explink",
      short_url: "http://localhost:8000/explink",
      is_custom_alias: true,
      title: "Expiring Link",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
      expires_at: null,
      is_active: true,
      is_expired: false,
      has_password: false,
      click_count: 2,
      utm_source: null,
      utm_medium: null,
      utm_campaign: null,
      utm_content: null,
      utm_term: null,
    });

    render(<MyLinksPage />);
    expect(await screen.findByText("Expiring Link")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /edit link/i }));
    await user.click(screen.getByLabelText(/remove expiration date/i));
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalledWith(
        "url-exp",
        expect.objectContaining({ clear_expiration: true })
      );
    });
  });
});
