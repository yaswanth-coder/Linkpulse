"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Megaphone, PlusCircle } from "lucide-react";
import { apiClient, ApiError } from "@/lib/api-client";
import { formatNumber } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { CampaignAnalyticsItem } from "@/types";

export default function CampaignsPage() {
  const [campaigns, setCampaigns] = useState<CampaignAnalyticsItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    apiClient
      .getCampaigns()
      .then((res) => {
        if (active) setCampaigns(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : "Failed to load campaigns.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const maxClicks = Math.max(1, ...campaigns.map((c) => c.total_clicks));

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">UTM Campaigns</h1>
          <p className="text-sm text-muted-foreground">
            Compare link performance across UTM source, medium, and campaign tags.
          </p>
        </div>
        <Link href="/dashboard/links/new">
          <Button>
            <PlusCircle className="h-4 w-4" />
            New Campaign Link
          </Button>
        </Link>
      </div>

      {error && (
        <div className="rounded-lg border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive">
          {error}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Megaphone className="h-4 w-4 text-primary" />
            Campaign Comparison
          </CardTitle>
          <CardDescription>Aggregated directly from PostgreSQL click events</CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="space-y-3">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : campaigns.length === 0 ? (
            <div className="py-10 text-center">
              <p className="text-sm text-muted-foreground">
                No UTM-tagged links found yet. Add UTM parameters when creating a link to compare campaigns.
              </p>
              <Link href="/dashboard/links/new" className="mt-3 inline-block">
                <Button size="sm">Create UTM Link</Button>
              </Link>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b text-xs uppercase text-muted-foreground">
                    <th className="py-3 pr-4">Campaign</th>
                    <th className="py-3 pr-4">Source</th>
                    <th className="py-3 pr-4">Medium</th>
                    <th className="py-3 pr-4">Links</th>
                    <th className="py-3 pr-4">Total Clicks</th>
                    <th className="py-3 pr-4">Est. Unique Visitors</th>
                    <th className="py-3">Relative Volume</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {campaigns.map((item, idx) => (
                    <tr key={`${item.utm_campaign}-${item.utm_source}-${item.utm_medium}-${idx}`}>
                      <td className="py-3 pr-4 font-medium">
                        {item.utm_campaign || <span className="text-muted-foreground">—</span>}
                      </td>
                      <td className="py-3 pr-4">
                        {item.utm_source ? <Badge variant="secondary">{item.utm_source}</Badge> : "—"}
                      </td>
                      <td className="py-3 pr-4 text-muted-foreground">{item.utm_medium || "—"}</td>
                      <td className="py-3 pr-4">{formatNumber(item.link_count)}</td>
                      <td className="py-3 pr-4 font-semibold">{formatNumber(item.total_clicks)}</td>
                      <td className="py-3 pr-4">{formatNumber(item.estimated_unique_visitors)}</td>
                      <td className="w-40 py-3">
                        <div className="h-2 w-full overflow-hidden rounded-full bg-secondary">
                          <div
                            className="h-full rounded-full bg-primary"
                            style={{ width: `${Math.round((item.total_clicks / maxClicks) * 100)}%` }}
                          />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
