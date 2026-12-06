export interface User {
  id: string;
  name: string;
  email: string;
  role: "user" | "admin" | string;
  is_active: boolean;
  default_expiration_days: number | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface ApiKey {
  id: string;
  name: string;
  key_prefix: string;
  created_at: string;
  revoked_at: string | null;
}

export interface ApiKeyCreated extends ApiKey {
  raw_key: string;
}

export interface ShortUrl {
  id: string;
  user_id: string | null;
  original_url: string;
  short_code: string;
  short_url: string;
  is_custom_alias: boolean;
  title: string | null;
  created_at: string;
  updated_at: string;
  expires_at: string | null;
  is_active: boolean;
  is_expired: boolean;
  has_password: boolean;
  click_count: number;
  utm_source: string | null;
  utm_medium: string | null;
  utm_campaign: string | null;
  utm_content: string | null;
  utm_term: string | null;
}

export interface PaginatedUrls {
  items: ShortUrl[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface QrCodeData {
  short_url: string;
  format: "png" | "svg";
  content_type: string;
  data: string;
}

export interface BreakdownItem {
  name: string;
  clicks: number;
  percentage: number;
}

export interface CityBreakdownItem {
  country: string;
  city: string;
  clicks: number;
  percentage: number;
}

export interface DailyClicksItem {
  date: string;
  clicks: number;
  human_clicks: number;
  unique_visitors: number;
}

export interface HourlyClicksItem {
  hour: number;
  clicks: number;
}

export interface LinkAnalyticsSummary {
  url: ShortUrl;
  total_clicks: number;
  human_clicks: number;
  bot_clicks: number;
  estimated_unique_visitors: number;
  daily: DailyClicksItem[];
  hourly: HourlyClicksItem[];
  devices: BreakdownItem[];
  browsers: BreakdownItem[];
  operating_systems: BreakdownItem[];
  referrers: BreakdownItem[];
  countries: BreakdownItem[];
  cities: CityBreakdownItem[];
}

export interface TopLinkItem {
  id: string;
  short_code: string;
  short_url: string;
  title: string | null;
  original_url: string;
  click_count: number;
  is_active: boolean;
}

export interface DashboardOverview {
  total_links: number;
  active_links: number;
  total_clicks: number;
  estimated_unique_visitors: number;
  recent_links: ShortUrl[];
  top_links: TopLinkItem[];
  clicks_over_time: DailyClicksItem[];
  devices: BreakdownItem[];
  referrers: BreakdownItem[];
  countries?: BreakdownItem[];
  cities?: CityBreakdownItem[];
}

export interface CampaignAnalyticsItem {
  utm_source: string | null;
  utm_medium: string | null;
  utm_campaign: string | null;
  link_count: number;
  total_clicks: number;
  estimated_unique_visitors: number;
}

export interface AbuseReport {
  id: string;
  short_url_id: string;
  short_code: string | null;
  original_url: string | null;
  reason: string;
  reporter_email: string | null;
  status: string;
  created_at: string;
}

export interface AdminPlatformStats {
  total_users: number;
  active_users: number;
  total_links: number;
  active_links: number;
  total_clicks: number;
  pending_reports: number;
  recent_reports_count: number;
  generated_at: string;
}
