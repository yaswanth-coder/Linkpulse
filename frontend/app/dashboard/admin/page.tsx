"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Link2, MousePointerClick, ShieldAlert, Users } from "lucide-react";
import { apiClient, ApiError } from "@/lib/api-client";
import { formatLocalDate, formatNumber, truncateUrl } from "@/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import type { AbuseReport, AdminPlatformStats, User } from "@/types";

export default function AdminPage() {
  const { user } = useAuth();
  const { toast } = useToast();

  const [stats, setStats] = useState<AdminPlatformStats | null>(null);
  const [reports, setReports] = useState<AbuseReport[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAdminData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [statsRes, reportsRes, usersRes] = await Promise.all([
        apiClient.getAdminStats(),
        apiClient.listAbuseReports(),
        apiClient.listAdminUsers(),
      ]);
      setStats(statsRes);
      setReports(reportsRes);
      setUsers(usersRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load admin dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (user?.role === "admin") {
      void loadAdminData();
    } else {
      setLoading(false);
    }
  }, [user, loadAdminData]);

  const handleResolveReport = async (reportId: string, disableLink: boolean) => {
    try {
      await apiClient.resolveAbuseReport(reportId, disableLink);
      toast({
        title: disableLink ? "Report resolved & link disabled" : "Report resolved",
        variant: "success",
      });
      await loadAdminData();
    } catch (err) {
      toast({
        title: "Action failed",
        description: err instanceof ApiError ? err.message : "Could not resolve report.",
        variant: "error",
      });
    }
  };

  const handleToggleUser = async (targetUser: User) => {
    try {
      await apiClient.toggleAdminUser(targetUser.id);
      toast({
        title: targetUser.is_active ? "User deactivated" : "User activated",
        description: targetUser.email,
        variant: "info",
      });
      await loadAdminData();
    } catch (err) {
      toast({
        title: "Failed to toggle user",
        description: err instanceof ApiError ? err.message : "Could not update user status.",
        variant: "error",
      });
    }
  };

  if (user?.role !== "admin") {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-destructive">
            <ShieldAlert className="h-5 w-5" />
            Administrator Access Required
          </CardTitle>
          <CardDescription>
            This section is restricted to platform administrators and enforced by backend authorization.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Admin Console</h1>
        <p className="text-sm text-muted-foreground">
          Monitor platform metrics, moderate reported links, and manage user accounts.
        </p>
      </div>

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
      ) : stats ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardDescription>Users (Active / Total)</CardDescription>
              <Users className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">
                {formatNumber(stats.active_users)} / {formatNumber(stats.total_users)}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardDescription>Links (Active / Total)</CardDescription>
              <Link2 className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">
                {formatNumber(stats.active_links)} / {formatNumber(stats.total_links)}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardDescription>Total Platform Clicks</CardDescription>
              <MousePointerClick className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">{formatNumber(stats.total_clicks)}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardDescription>Pending Abuse Reports</CardDescription>
              <AlertTriangle className="h-4 w-4 text-amber-500" />
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">{formatNumber(stats.pending_reports)}</p>
            </CardContent>
          </Card>
        </div>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Reported Links</CardTitle>
          <CardDescription>Review abuse reports and disable abusive links</CardDescription>
        </CardHeader>
        <CardContent>
          {reports.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">No abuse reports submitted.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b text-xs uppercase text-muted-foreground">
                    <th className="py-2 pr-4">Short Code</th>
                    <th className="py-2 pr-4">Destination</th>
                    <th className="py-2 pr-4">Reason</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 pr-4">Reported</th>
                    <th className="py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {reports.map((rep) => (
                    <tr key={rep.id}>
                      <td className="py-3 pr-4 font-medium">/{rep.short_code || "unknown"}</td>
                      <td className="py-3 pr-4 text-muted-foreground">
                        {rep.original_url ? truncateUrl(rep.original_url, 36) : "—"}
                      </td>
                      <td className="py-3 pr-4 max-w-xs">{rep.reason}</td>
                      <td className="py-3 pr-4">
                        <Badge variant={rep.status === "pending" ? "warning" : "success"}>
                          {rep.status}
                        </Badge>
                      </td>
                      <td className="py-3 pr-4 text-muted-foreground">{formatLocalDate(rep.created_at)}</td>
                      <td className="py-3 text-right">
                        {rep.status === "pending" ? (
                          <div className="flex justify-end gap-2">
                            <Button
                              size="sm"
                              variant="destructive"
                              onClick={() => void handleResolveReport(rep.id, true)}
                            >
                              Disable &amp; Resolve
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => void handleResolveReport(rep.id, false)}
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              Dismiss
                            </Button>
                          </div>
                        ) : (
                          <span className="text-xs text-muted-foreground">Handled</span>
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

      <Card>
        <CardHeader>
          <CardTitle>User Management</CardTitle>
          <CardDescription>Activate or deactivate registered accounts</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b text-xs uppercase text-muted-foreground">
                  <th className="py-2 pr-4">Name</th>
                  <th className="py-2 pr-4">Email</th>
                  <th className="py-2 pr-4">Role</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="py-3 pr-4 font-medium">{u.name}</td>
                    <td className="py-3 pr-4 text-muted-foreground">{u.email}</td>
                    <td className="py-3 pr-4">
                      <Badge variant={u.role === "admin" ? "default" : "secondary"}>{u.role}</Badge>
                    </td>
                    <td className="py-3 pr-4">
                      <Badge variant={u.is_active ? "success" : "destructive"}>
                        {u.is_active ? "Active" : "Inactive"}
                      </Badge>
                    </td>
                    <td className="py-3 text-right">
                      {u.id !== user?.id && (
                        <Button size="sm" variant="outline" onClick={() => void handleToggleUser(u)}>
                          {u.is_active ? "Deactivate" : "Activate"}
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
