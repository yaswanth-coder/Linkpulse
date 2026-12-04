"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Bot, Download, ExternalLink, MousePointerClick, ShieldCheck, Users } from "lucide-react";
import { apiClient, ApiError } from "@/lib/api-client";
import { formatLocalDateTime, formatNumber } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import {
  BreakdownBarList,
  BreakdownPieChart,
  ClicksOverTimeChart,
  HourlyTrafficChart,
} from "@/components/analytics/charts";
import type { LinkAnalyticsSummary } from "@/types";

export default function LinkAnalyticsPage() {
  const { toast } = useToast();
  const params = useParams<{ id: string }>();
  const urlId = params?.id;

  const [period, setPeriod] = useState<string>("30d");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [useCustom, setUseCustom] = useState(false);

  const [data, setData] = useState<LinkAnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);

  const loadAnalytics = useCallback(async () => {
    if (!urlId) return;
    setLoading(true);
    setError(null);
    try {
      const queryParams =
        useCustom && (customStart || customEnd)
          ? {
              start_date: customStart ? new Date(customStart).toISOString() : undefined,
              end_date: customEnd ? new Date(`${customEnd}T23:59:59`).toISOString() : undefined,
            }
          : { period };
      const res = await apiClient.getLinkAnalytics(urlId, queryParams);
      setData(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load analytics.");
    } finally {
      setLoading(false);
    }
  }, [urlId, period, useCustom, customStart, customEnd]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const handleExport = async () => {
    if (!urlId) return;
    setExporting(true);
    try {
      const queryParams =
        useCustom && (customStart || customEnd)
          ? {
              start_date: customStart ? new Date(customStart).toISOString() : undefined,
              end_date: customEnd ? new Date(`${customEnd}T23:59:59`).toISOString() : undefined,
            }
          : { period };
      const { blob, filename } = await apiClient.exportAnalyticsCsv(urlId, queryParams);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      toast({ title: "CSV exported", description: filename, variant: "success" });
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Failed to export CSV.";
      setError(msg);
      toast({ title: "Export failed", description: msg, variant: "error" });
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div className="flex items-center gap-3">
          <Link href="/dashboard/links">
            <Button variant="ghost" size="icon" aria-label="Back to My Links">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
          <div>
            <h1 className="text-2xl font-bold tracking-tight">
              {data?.url.title || (data ? `/${data.url.short_code}` : "Link Analytics")}
            </h1>
            {data && (
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <a
                  href={data.url.short_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                >
                  {data.url.short_url}
                  <ExternalLink className="h-3 w-3" />
                </a>
                <span>•</span>
                <span className="truncate max-w-md">{data.url.original_url}</span>
              </div>
            )}
          </div>
        </div>

        <Button variant="outline" onClick={() => void handleExport()} disabled={exporting || loading}>
          <Download className="h-4 w-4" />
          {exporting ? "Exporting..." : "Export CSV"}
        </Button>
      </div>

      <Card>
        <CardContent className="flex flex-wrap items-center gap-2 pt-5">
          {[
            { value: "24h", label: "Last 24 hours" },
            { value: "7d", label: "Last 7 days" },
            { value: "30d", label: "Last 30 days" },
            { value: "90d", label: "Last 90 days" },
          ].map((preset) => (
            <Button
              key={preset.value}
              size="sm"
              variant={!useCustom && period === preset.value ? "default" : "outline"}
              onClick={() => {
                setUseCustom(false);
                setPeriod(preset.value);
              }}
            >
              {preset.label}
            </Button>
          ))}

          <div className="ml-auto flex flex-wrap items-center gap-2">
            <Input
              type="date"
              aria-label="Custom start date"
              value={customStart}
              onChange={(e) => {
                setCustomStart(e.target.value);
                setUseCustom(true);
              }}
              className="w-auto"
            />
            <span className="text-xs text-muted-foreground">to</span>
            <Input
              type="date"
              aria-label="Custom end date"
              value={customEnd}
              onChange={(e) => {
                setCustomEnd(e.target.value);
                setUseCustom(true);
              }}
              className="w-auto"
            />
          </div>
        </CardContent>
      </Card>

      {error && (
        <div className="rounded-lg border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
      ) : data ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription>Total Clicks</CardDescription>
                <MousePointerClick className="h-4 w-4 text-muted-foreground" />
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-bold">{formatNumber(data.total_clicks)}</p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription>Est. Unique Visitors</CardDescription>
                <Users className="h-4 w-4 text-muted-foreground" />
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-bold">{formatNumber(data.estimated_unique_visitors)}</p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription>Est. Human Clicks</CardDescription>
                <ShieldCheck className="h-4 w-4 text-muted-foreground" />
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-bold">{formatNumber(data.human_clicks)}</p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription>Bot Requests</CardDescription>
                <Bot className="h-4 w-4 text-muted-foreground" />
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-bold">{formatNumber(data.bot_clicks)}</p>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Clicks Over Time</CardTitle>
                <CardDescription>Daily click volume and estimated unique visitors</CardDescription>
              </CardHeader>
              <CardContent>
                <ClicksOverTimeChart data={data.daily} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Hourly Traffic (UTC)</CardTitle>
                <CardDescription>Activity distribution across 24 hours</CardDescription>
              </CardHeader>
              <CardContent>
                <HourlyTrafficChart data={data.hourly} />
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle>Devices</CardTitle>
              </CardHeader>
              <CardContent>
                <BreakdownPieChart data={data.devices} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Top Traffic Sources &amp; Referrers</CardTitle>
              </CardHeader>
              <CardContent>
                <BreakdownBarList data={data.referrers} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Browsers</CardTitle>
              </CardHeader>
              <CardContent>
                <BreakdownBarList data={data.browsers} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Operating Systems</CardTitle>
              </CardHeader>
              <CardContent>
                <BreakdownBarList data={data.operating_systems} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Countries</CardTitle>
              </CardHeader>
              <CardContent>
                <BreakdownBarList data={data.countries} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Cities</CardTitle>
                <CardDescription>Approximate city breakdown when GeoIP is available</CardDescription>
              </CardHeader>
              <CardContent>
                {data.cities.length === 0 ? (
                  <p className="py-8 text-center text-sm text-muted-foreground">No city data yet.</p>
                ) : (
                  <div className="space-y-2.5">
                    {data.cities.slice(0, 8).map((item) => (
                      <div key={`${item.country}-${item.city}`} className="flex items-center justify-between text-sm">
                        <span className="truncate">
                          {item.city}, <span className="text-muted-foreground">{item.country}</span>
                        </span>
                        <Badge variant="secondary">
                          {item.clicks} ({item.percentage}%)
                        </Badge>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          <p className="text-xs text-muted-foreground">
            Link created {formatLocalDateTime(data.url.created_at)}. Unique visitors are estimated using
            daily privacy-preserving hashes without permanently storing raw IP addresses.
          </p>
        </>
      ) : null}
    </div>
  );
}
