"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  BarChart2,
  Check,
  Copy,
  Download,
  Edit3,
  ExternalLink,
  Lock,
  PlusCircle,
  Power,
  QrCode,
  Search,
  Trash2,
} from "lucide-react";
import { apiClient, ApiError } from "@/lib/api-client";
import { formatLocalDate, formatNumber, truncateUrl } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import type { PaginatedUrls, QrCodeData, ShortUrl } from "@/types";

export default function MyLinksPage() {
  const { toast } = useToast();
  const [data, setData] = useState<PaginatedUrls | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [createdFrom, setCreatedFrom] = useState("");
  const [createdTo, setCreatedTo] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);

  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [qrModal, setQrModal] = useState<{ open: boolean; link: ShortUrl | null; qr: QrCodeData | null }>({
    open: false,
    link: null,
    qr: null,
  });
  const [editLink, setEditLink] = useState<ShortUrl | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editUrl, setEditUrl] = useState("");
  const [editAlias, setEditAlias] = useState("");
  const [editPassword, setEditPassword] = useState("");
  const [clearPassword, setClearPassword] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);
  const [savingEdit, setSavingEdit] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<ShortUrl | null>(null);

  const fetchLinks = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listUrls({
        search: search || undefined,
        status: statusFilter || undefined,
        created_from: createdFrom ? new Date(createdFrom).toISOString() : undefined,
        created_to: createdTo ? new Date(`${createdTo}T23:59:59`).toISOString() : undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
        page,
        page_size: 10,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load links.");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, createdFrom, createdTo, sortBy, sortOrder, page]);

  useEffect(() => {
    void fetchLinks();
  }, [fetchLinks]);

  const handleCopy = async (link: ShortUrl) => {
    try {
      await navigator.clipboard.writeText(link.short_url);
      setCopiedId(link.id);
      toast({ title: "Copied short URL", description: link.short_url, variant: "success" });
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      setError("Failed to copy link to clipboard.");
    }
  };

  const handleToggleStatus = async (link: ShortUrl) => {
    try {
      if (link.is_active) {
        await apiClient.disableUrl(link.id);
        toast({ title: "Link disabled", description: `/${link.short_code}`, variant: "info" });
      } else {
        await apiClient.enableUrl(link.id);
        toast({ title: "Link enabled", description: `/${link.short_code}`, variant: "success" });
      }
      await fetchLinks();
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Failed to update link status.";
      setError(msg);
      toast({ title: "Status update failed", description: msg, variant: "error" });
    }
  };

  const openQrModal = async (link: ShortUrl, format: "png" | "svg" = "png") => {
    setQrModal({ open: true, link, qr: null });
    try {
      const qr = await apiClient.generateQr(link.id, format, 256);
      setQrModal({ open: true, link, qr });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to generate QR code.");
      setQrModal({ open: false, link: null, qr: null });
    }
  };

  const downloadQr = () => {
    if (!qrModal.qr || !qrModal.link) return;
    const a = document.createElement("a");
    let objectUrl: string | null = null;
    if (qrModal.qr.format === "svg") {
      const blob = new Blob([qrModal.qr.data], { type: "image/svg+xml" });
      objectUrl = URL.createObjectURL(blob);
      a.href = objectUrl;
      a.download = `${qrModal.link.short_code}-qr.svg`;
    } else {
      a.href = qrModal.qr.data;
      a.download = `${qrModal.link.short_code}-qr.png`;
    }
    a.click();
    if (objectUrl) {
      URL.revokeObjectURL(objectUrl);
    }
  };

  const openEditModal = (link: ShortUrl) => {
    setEditLink(link);
    setEditTitle(link.title || "");
    setEditUrl(link.original_url);
    setEditAlias(link.short_code);
    setEditPassword("");
    setClearPassword(false);
    setEditError(null);
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editLink) return;
    setSavingEdit(true);
    setEditError(null);
    try {
      await apiClient.updateUrl(editLink.id, {
        title: editTitle,
        original_url: editUrl,
        custom_alias: editAlias !== editLink.short_code ? editAlias : undefined,
        password: editPassword.trim() ? editPassword : undefined,
        clear_password: clearPassword,
      });
      setEditLink(null);
      toast({ title: "Link updated", variant: "success" });
      await fetchLinks();
    } catch (err) {
      setEditError(err instanceof ApiError ? err.message : "Failed to update link.");
    } finally {
      setSavingEdit(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiClient.deleteUrl(deleteTarget.id);
      toast({ title: "Link deleted", description: `/${deleteTarget.short_code}`, variant: "info" });
      setDeleteTarget(null);
      await fetchLinks();
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Failed to delete link.";
      setError(msg);
      toast({ title: "Delete failed", description: msg, variant: "error" });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">My Links</h1>
          <p className="text-sm text-muted-foreground">
            Search, filter, edit, generate QR codes, and manage your short URLs.
          </p>
        </div>
        <Link href="/dashboard/links/new">
          <Button>
            <PlusCircle className="h-4 w-4" />
            Create Link
          </Button>
        </Link>
      </div>

      <Card>
        <CardContent className="grid gap-3 pt-5 sm:grid-cols-2 lg:grid-cols-6">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              placeholder="Search title, short code, or URL..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-9"
            />
          </div>

          <select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="h-10 rounded-lg border border-input bg-background px-3 text-sm"
          >
            <option value="">All statuses</option>
            <option value="active">Active</option>
            <option value="disabled">Disabled</option>
            <option value="expired">Expired</option>
          </select>

          <Input
            type="date"
            aria-label="Created from"
            value={createdFrom}
            onChange={(e) => {
              setCreatedFrom(e.target.value);
              setPage(1);
            }}
          />

          <Input
            type="date"
            aria-label="Created to"
            value={createdTo}
            onChange={(e) => {
              setCreatedTo(e.target.value);
              setPage(1);
            }}
          />

          <div className="flex gap-2">
            <select
              aria-label="Sort by"
              value={`${sortBy}:${sortOrder}`}
              onChange={(e) => {
                const [field, ord] = e.target.value.split(":");
                setSortBy(field);
                setSortOrder(ord);
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-input bg-background px-3 text-sm"
            >
              <option value="created_at:desc">Newest first</option>
              <option value="created_at:asc">Oldest first</option>
              <option value="click_count:desc">Most clicked</option>
              <option value="click_count:asc">Least clicked</option>
              <option value="title:asc">Title (A-Z)</option>
            </select>
          </div>
        </CardContent>
      </Card>

      {error && (
        <div className="rounded-lg border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive">
          {error}
        </div>
      )}

      <Card>
        <CardContent className="p-0">
          {loading ? (
            <div className="space-y-3 p-5">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : !data || data.items.length === 0 ? (
            <div className="p-10 text-center">
              <p className="text-sm text-muted-foreground">No links match your filters.</p>
              <Link href="/dashboard/links/new" className="mt-3 inline-block">
                <Button size="sm">Create your first short link</Button>
              </Link>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b text-xs uppercase text-muted-foreground">
                    <th className="px-4 py-3">Link Title</th>
                    <th className="px-4 py-3">Short URL</th>
                    <th className="px-4 py-3">Original URL</th>
                    <th className="px-4 py-3">Clicks</th>
                    <th className="px-4 py-3">Created</th>
                    <th className="px-4 py-3">Expires</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {data.items.map((link) => (
                    <tr key={link.id} className="hover:bg-muted/30">
                      <td className="px-4 py-3 font-medium">
                        <div className="flex items-center gap-1.5">
                          <span>{link.title || <span className="text-muted-foreground">Untitled</span>}</span>
                          {link.has_password && (
                            <span title="Password protected">
                              <Lock className="h-3.5 w-3.5 text-amber-600" />
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <a
                          href={link.short_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                        >
                          /{link.short_code}
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      </td>
                      <td className="px-4 py-3 text-muted-foreground" title={link.original_url}>
                        {truncateUrl(link.original_url, 36)}
                      </td>
                      <td className="px-4 py-3 font-medium">{formatNumber(link.click_count)}</td>
                      <td className="px-4 py-3 text-muted-foreground">{formatLocalDate(link.created_at)}</td>
                      <td className="px-4 py-3 text-muted-foreground">{formatLocalDate(link.expires_at)}</td>
                      <td className="px-4 py-3">
                        {link.is_expired ? (
                          <Badge variant="warning">Expired</Badge>
                        ) : link.is_active ? (
                          <Badge variant="success">Active</Badge>
                        ) : (
                          <Badge variant="destructive">Disabled</Badge>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Copy short URL"
                            aria-label={`Copy ${link.short_code}`}
                            onClick={() => void handleCopy(link)}
                          >
                            {copiedId === link.id ? (
                              <Check className="h-4 w-4 text-emerald-600" />
                            ) : (
                              <Copy className="h-4 w-4" />
                            )}
                          </Button>
                          <Link href={`/dashboard/links/${link.id}/analytics`}>
                            <Button variant="ghost" size="icon" title="View analytics" aria-label="View analytics">
                              <BarChart2 className="h-4 w-4" />
                            </Button>
                          </Link>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Generate QR code"
                            aria-label="Generate QR code"
                            onClick={() => void openQrModal(link)}
                          >
                            <QrCode className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Edit link"
                            aria-label="Edit link"
                            onClick={() => openEditModal(link)}
                          >
                            <Edit3 className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            title={link.is_active ? "Disable link" : "Enable link"}
                            aria-label={link.is_active ? "Disable link" : "Enable link"}
                            onClick={() => void handleToggleStatus(link)}
                          >
                            <Power className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Delete link"
                            aria-label="Delete link"
                            onClick={() => setDeleteTarget(link)}
                          >
                            <Trash2 className="h-4 w-4 text-destructive" />
                          </Button>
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

      {data && data.total_pages > 1 && (
        <div className="flex items-center justify-between text-sm">
          <p className="text-muted-foreground">
            Page {data.page} of {data.total_pages} ({data.total} total links)
          </p>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= data.total_pages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}

      <Modal
        open={qrModal.open}
        onClose={() => setQrModal({ open: false, link: null, qr: null })}
        title="QR Code"
        description={qrModal.link?.short_url}
      >
        {qrModal.qr ? (
          <div className="space-y-4 text-center">
            <div className="mx-auto flex h-56 w-56 items-center justify-center rounded-xl border bg-white p-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={
                  qrModal.qr.format === "svg"
                    ? `data:image/svg+xml;utf8,${encodeURIComponent(qrModal.qr.data)}`
                    : qrModal.qr.data
                }
                alt={`QR code for ${qrModal.link?.short_url}`}
                className="h-48 w-48"
              />
            </div>
            <div className="flex justify-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => qrModal.link && void openQrModal(qrModal.link, "png")}
              >
                PNG
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => qrModal.link && void openQrModal(qrModal.link, "svg")}
              >
                SVG
              </Button>
              <Button size="sm" onClick={downloadQr}>
                <Download className="h-4 w-4" />
                Download
              </Button>
            </div>
          </div>
        ) : (
          <Skeleton className="mx-auto h-56 w-56" />
        )}
      </Modal>

      <Modal
        open={Boolean(editLink)}
        onClose={() => setEditLink(null)}
        title="Edit Short Link"
        description="Update destination URL, title, or alias."
      >
        <form onSubmit={handleSaveEdit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="edit-title">Title</Label>
            <Input id="edit-title" value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="edit-url">Destination URL</Label>
            <Input
              id="edit-url"
              type="url"
              required
              value={editUrl}
              onChange={(e) => setEditUrl(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="edit-alias">Short Code / Alias</Label>
            <Input id="edit-alias" value={editAlias} onChange={(e) => setEditAlias(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="edit-password">Set / Replace Password (optional)</Label>
            <Input
              id="edit-password"
              type="password"
              placeholder={editLink?.has_password ? "Leave blank to keep existing password" : "Minimum 4 characters"}
              value={editPassword}
              disabled={clearPassword}
              onChange={(e) => setEditPassword(e.target.value)}
            />
            {editLink?.has_password && (
              <label className="flex items-center gap-2 pt-1 text-xs text-muted-foreground">
                <input
                  type="checkbox"
                  checked={clearPassword}
                  onChange={(e) => setClearPassword(e.target.checked)}
                />
                Remove existing password protection
              </label>
            )}
          </div>
          {editError && <p className="text-sm text-destructive">{editError}</p>}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setEditLink(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={savingEdit}>
              {savingEdit ? "Saving..." : "Save Changes"}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete Link"
        description={`Are you sure you want to permanently delete /${deleteTarget?.short_code}? All analytics data for this link will be removed.`}
      >
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => setDeleteTarget(null)}>
            Cancel
          </Button>
          <Button variant="destructive" onClick={() => void confirmDelete()}>
            Delete Permanently
          </Button>
        </div>
      </Modal>
    </div>
  );
}
