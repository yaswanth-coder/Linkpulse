"use client";

import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { apiClient, ApiError } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import type { QrCodeData, ShortUrl } from "@/types";

function toLocalDateTimeInput(isoString: string | null): string {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  const offsetMs = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offsetMs).toISOString().slice(0, 16);
}

interface QrCodeModalProps {
  open: boolean;
  link: ShortUrl | null;
  qr: QrCodeData | null;
  onClose: () => void;
  onSelectFormat: (link: ShortUrl, format: "png" | "svg") => void;
}

export function QrCodeModal({ open, link, qr, onClose, onSelectFormat }: QrCodeModalProps) {
  const downloadQr = () => {
    if (!qr || !link) return;
    const a = document.createElement("a");
    let objectUrl: string | null = null;
    if (qr.format === "svg") {
      const blob = new Blob([qr.data], { type: "image/svg+xml" });
      objectUrl = URL.createObjectURL(blob);
      a.href = objectUrl;
      a.download = `${link.short_code}-qr.svg`;
    } else {
      a.href = qr.data;
      a.download = `${link.short_code}-qr.png`;
    }
    a.click();
    if (objectUrl) {
      URL.revokeObjectURL(objectUrl);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title="QR Code" description={link?.short_url}>
      {qr ? (
        <div className="space-y-4 text-center">
          <div className="mx-auto flex h-56 w-56 items-center justify-center rounded-xl border bg-white p-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={
                qr.format === "svg"
                  ? `data:image/svg+xml;utf8,${encodeURIComponent(qr.data)}`
                  : qr.data
              }
              alt={`QR code for ${link?.short_url}`}
              className="h-48 w-48"
            />
          </div>
          <div className="flex justify-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => link && onSelectFormat(link, "png")}
            >
              PNG
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => link && onSelectFormat(link, "svg")}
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
  );
}

interface EditLinkModalProps {
  link: ShortUrl | null;
  onClose: () => void;
  onSaved: () => Promise<void>;
}

export function EditLinkModal({ link, onClose, onSaved }: EditLinkModalProps) {
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [alias, setAlias] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [clearExpiration, setClearExpiration] = useState(false);
  const [password, setPassword] = useState("");
  const [clearPassword, setClearPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (link) {
      setTitle(link.title || "");
      setUrl(link.original_url);
      setAlias(link.short_code);
      setExpiresAt(toLocalDateTimeInput(link.expires_at));
      setClearExpiration(false);
      setPassword("");
      setClearPassword(false);
      setError(null);
    }
  }, [link]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!link) return;
    setSaving(true);
    setError(null);
    try {
      await apiClient.updateUrl(link.id, {
        title,
        original_url: url,
        custom_alias: alias !== link.short_code ? alias : undefined,
        expires_at: !clearExpiration && expiresAt ? new Date(expiresAt).toISOString() : undefined,
        clear_expiration: clearExpiration,
        password: !clearPassword && password.trim() ? password : undefined,
        clear_password: clearPassword,
      });
      await onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update link.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={Boolean(link)}
      onClose={onClose}
      title="Edit Short Link"
      description="Update destination URL, title, alias, expiration, or password."
    >
      <form onSubmit={handleSave} className="space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="edit-title">Title</Label>
          <Input id="edit-title" value={title} onChange={(e) => setTitle(e.target.value)} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="edit-url">Destination URL</Label>
          <Input id="edit-url" type="url" required value={url} onChange={(e) => setUrl(e.target.value)} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="edit-alias">Short Code / Alias</Label>
          <Input id="edit-alias" value={alias} onChange={(e) => setAlias(e.target.value)} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="edit-expires-at">Expiration Date &amp; Time</Label>
          <Input
            id="edit-expires-at"
            type="datetime-local"
            value={expiresAt}
            disabled={clearExpiration}
            onChange={(e) => setExpiresAt(e.target.value)}
          />
          {link?.expires_at && (
            <label className="flex items-center gap-2 pt-1 text-xs text-muted-foreground">
              <input
                type="checkbox"
                checked={clearExpiration}
                onChange={(e) => setClearExpiration(e.target.checked)}
              />
              Remove expiration date
            </label>
          )}
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="edit-password">Set / Replace Password (optional)</Label>
          <Input
            id="edit-password"
            type="password"
            placeholder={link?.has_password ? "Leave blank to keep existing password" : "Minimum 4 characters"}
            value={password}
            disabled={clearPassword}
            onChange={(e) => setPassword(e.target.value)}
          />
          {link?.has_password && (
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
        {error && <p className="text-sm text-destructive">{error}</p>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={saving}>
            {saving ? "Saving..." : "Save Changes"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

interface DeleteLinkModalProps {
  target: ShortUrl | null;
  onClose: () => void;
  onConfirm: () => Promise<void>;
}

export function DeleteLinkModal({ target, onClose, onConfirm }: DeleteLinkModalProps) {
  return (
    <Modal
      open={Boolean(target)}
      onClose={onClose}
      title="Delete Link"
      description={`Are you sure you want to permanently delete /${target?.short_code}? All analytics data for this link will be removed.`}
    >
      <div className="flex justify-end gap-2">
        <Button variant="outline" onClick={onClose}>
          Cancel
        </Button>
        <Button variant="destructive" onClick={() => void onConfirm()}>
          Delete Permanently
        </Button>
      </div>
    </Modal>
  );
}
