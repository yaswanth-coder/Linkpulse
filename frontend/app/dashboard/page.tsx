"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, BarChart2, ExternalLink, Link2, MousePointerClick, PlusCircle, Users } from "lucide-react";
import { apiClient, ApiError } from "@/lib/api-client";
import { formatLocalDate, formatNumber, truncateUrl } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  BreakdownBarList,
  BreakdownPieChart,
  CityBreakdownList,
  ClicksOverTimeChart,
} from "@/components/analytics/charts";
import type { DashboardOverview } from "@/types";

export default function DashboardPage() {
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [period, setPeriod] = useState("30d");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    apiClient
      .getDashboard(period)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof ApiError ? err.message : "Failed to load dashboard overview.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [period]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-sm text-muted-foreground">
            Real-time overview of your shortened links and visitor activity.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label="Dashboard timeframe"
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            className="h-10 rounded-lg border border-input bg-background px-3 text-sm"
          >
            <option value="24h">Last 24 hours</option>
            <option value="7d">Last 7 days</option>
            <option value="30d">Last 30 days</option>
            <option value="90d">Last 90 days</option>
          </select>
          <Link href="/dashboard/links/new">
            <Button>
              <PlusCircle className="h-4 w-4" />
              New Link
            </Button>
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-28 w-full rounded-xl" />
          ))}
        </div>
      ) : data ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription>Total Links</CardDescription>
                <Link2 className="h-4 w-4 text-muted-foreground" />
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-bold">{formatNumber(data.total_links)}</p>
              </CardContent>
            </Card>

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
                <CardDescription>Active Links</CardDescription>
                <Activity className="h-4 w-4 text-muted-foreground" />
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-bold">{formatNumber(data.active_links)}</p>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Clicks Over Time</CardTitle>
                <CardDescription>Total clicks vs estimated unique visitors</CardDescription>
              </CardHeader>
              <CardContent>
                <ClicksOverTimeChart data={data.clicks_over_time} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Device Distribution</CardTitle>
                <CardDescription>Traffic breakdown by device type</CardDescription>
              </CardHeader>
              <CardContent>
                <BreakdownPieChart data={data.devices} />
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Top-Performing Links</CardTitle>
                <CardDescription>Highest click volume links</CardDescription>
              </CardHeader>
              <CardContent>
                {data.top_links.length === 0 ? (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    Create your first link to see performance rankings.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {data.top_links.map((item) => (
                      <div
                        key={item.id}
                        className="flex items-center justify-between gap-3 rounded-lg border p-3"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold">
                            {item.title || item.short_code}
                          </p>
                          <p className="truncate text-xs text-muted-foreground">
                            {truncateUrl(item.original_url, 42)}
                          </p>
                        </div>
                        <div className="flex shrink-0 items-center gap-2">
                          <Badge variant="secondary">{formatNumber(item.click_count)} clicks</Badge>
                          <Link href={`/dashboard/links/${item.id}/analytics`}>
                            <Button variant="ghost" size="icon" aria-label="View analytics">
                              <BarChart2 className="h-4 w-4" />
                            </Button>
                          </Link>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Referrer Distribution</CardTitle>
                <CardDescription>Where your traffic originates</CardDescription>
              </CardHeader>
              <CardContent>
                <BreakdownBarList data={data.referrers} />
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Top Countries</CardTitle>
                <CardDescription>Geographic breakdown across your links</CardDescription>
              </CardHeader>
              <CardContent>
                <BreakdownBarList data={data.countries ?? []} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Top Cities</CardTitle>
                <CardDescription>Approximate visitor cities across your links</CardDescription>
              </CardHeader>
              <CardContent>
                <CityBreakdownList data={data.cities ?? []} />
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>Recent Links</CardTitle>
                <CardDescription>Your latest created short URLs</CardDescription>
              </div>
              <Link href="/dashboard/links">
                <Button variant="outline" size="sm">
                  View all links
                </Button>
              </Link>
            </CardHeader>
            <CardContent>
              {data.recent_links.length === 0 ? (
                <p className="py-6 text-center text-sm text-muted-foreground">No links created yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b text-xs uppercase text-muted-foreground">
                        <th className="py-2 pr-4">Title / Code</th>
                        <th className="py-2 pr-4">Destination</th>
                        <th className="py-2 pr-4">Clicks</th>
                        <th className="py-2 pr-4">Created</th>
                        <th className="py-2">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y">
                      {data.recent_links.map((link) => (
                        <tr key={link.id}>
                          <td className="py-3 pr-4">
                            <div className="font-medium">{link.title || link.short_code}</div>
                            <a
                              href={link.short_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-xs text-primary hover:underline"
                            >
                              {link.short_code}
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          </td>
                          <td className="py-3 pr-4 text-muted-foreground">
                            {truncateUrl(link.original_url, 40)}
                          </td>
                          <td className="py-3 pr-4 font-medium">{formatNumber(link.click_count)}</td>
                          <td className="py-3 pr-4 text-muted-foreground">
                            {formatLocalDate(link.created_at)}
                          </td>
                          <td className="py-3">
                            {link.is_expired ? (
                              <Badge variant="warning">Expired</Badge>
                            ) : link.is_active ? (
                              <Badge variant="success">Active</Badge>
                            ) : (
                              <Badge variant="destructive">Disabled</Badge>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </>
      ) : null}
    </div>
  );
}
