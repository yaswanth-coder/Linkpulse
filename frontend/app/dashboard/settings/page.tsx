"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Check, Copy, KeyRound, Plus, Trash2 } from "lucide-react";
import { z } from "zod";
import { apiClient, ApiError } from "@/lib/api-client";
import { formatLocalDate } from "@/lib/utils";
import { changePasswordSchema } from "@/lib/validators";
import { useAuth } from "@/hooks/use-auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useToast } from "@/components/ui/toast";
import type { ApiKey } from "@/types";

type ChangePasswordValues = z.infer<typeof changePasswordSchema>;

export default function SettingsPage() {
  const { toast } = useToast();
  const router = useRouter();
  const { user, refreshUser, logout } = useAuth();

  const [name, setName] = useState(user?.name || "");
  const [defaultExpDays, setDefaultExpDays] = useState(
    user?.default_expiration_days ? String(user.default_expiration_days) : ""
  );
  const [profileMsg, setProfileMsg] = useState<string | null>(null);
  const [profileErr, setProfileErr] = useState<string | null>(null);
  const [savingProfile, setSavingProfile] = useState(false);

  const [pwdMsg, setPwdMsg] = useState<string | null>(null);
  const [pwdErr, setPwdErr] = useState<string | null>(null);

  const [apiKeys, setApiKeys] = useState<ApiKey[]>([]);
  const [newKeyName, setNewKeyName] = useState("");
  const [createdRawKey, setCreatedRawKey] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState(false);
  const [keyErr, setKeyErr] = useState<string | null>(null);

  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);

  const {
    register,
    handleSubmit,
    reset: resetPwdForm,
    formState: { errors: pwdErrors, isSubmitting: changingPwd },
  } = useForm<ChangePasswordValues>({
    resolver: zodResolver(changePasswordSchema),
  });

  const loadApiKeys = useCallback(async () => {
    try {
      const keys = await apiClient.listApiKeys();
      setApiKeys(keys);
    } catch {
      // Ignore if session expired
    }
  }, []);

  useEffect(() => {
    if (user) {
      setName(user.name);
      setDefaultExpDays(user.default_expiration_days ? String(user.default_expiration_days) : "");
      void loadApiKeys();
    }
  }, [user, loadApiKeys]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    setProfileMsg(null);
    setProfileErr(null);
    try {
      const parsedDays = defaultExpDays.trim() ? Number(defaultExpDays) : null;
      await apiClient.updateProfile({
        name: name.trim(),
        default_expiration_days: parsedDays,
        clear_default_expiration: !defaultExpDays.trim(),
      });
      await refreshUser();
      setProfileMsg("Profile settings saved.");
      toast({ title: "Profile updated", variant: "success" });
    } catch (err) {
      setProfileErr(err instanceof ApiError ? err.message : "Failed to save profile.");
    } finally {
      setSavingProfile(false);
    }
  };

  const onChangePassword = async (values: ChangePasswordValues) => {
    setPwdMsg(null);
    setPwdErr(null);
    try {
      const res = await apiClient.changePassword({
        current_password: values.current_password,
        new_password: values.new_password,
      });
      setPwdMsg(res.message);
      toast({ title: "Password updated", variant: "success" });
      resetPwdForm();
    } catch (err) {
      setPwdErr(err instanceof ApiError ? err.message : "Failed to update password.");
    }
  };

  const handleCreateApiKey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newKeyName.trim()) return;
    setKeyErr(null);
    setCreatedRawKey(null);
    try {
      const created = await apiClient.createApiKey(newKeyName.trim());
      setCreatedRawKey(created.raw_key);
      setNewKeyName("");
      toast({ title: "API key created", description: created.name, variant: "success" });
      await loadApiKeys();
    } catch (err) {
      setKeyErr(err instanceof ApiError ? err.message : "Failed to create API key.");
    }
  };

  const handleRevokeKey = async (id: string) => {
    try {
      await apiClient.revokeApiKey(id);
      toast({ title: "API key revoked", variant: "info" });
      await loadApiKeys();
    } catch (err) {
      setKeyErr(err instanceof ApiError ? err.message : "Failed to revoke API key.");
    }
  };

  const handleDeleteAccount = async () => {
    try {
      await apiClient.deleteAccount();
      await logout();
      router.push("/");
    } catch (err) {
      setProfileErr(err instanceof ApiError ? err.message : "Failed to delete account.");
      setConfirmDeleteOpen(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
        <p className="text-sm text-muted-foreground">
          Manage your profile, default link expiration, security, and API keys.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Account &amp; Profile</CardTitle>
          <CardDescription>
            Signed in as {user?.email} • Role: {user?.role} • Joined {formatLocalDate(user?.created_at)}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSaveProfile} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="profile-name">Full Name</Label>
                <Input id="profile-name" value={name} onChange={(e) => setName(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="default-exp">Default Link Expiration (days)</Label>
                <Input
                  id="default-exp"
                  type="number"
                  min={1}
                  max={3650}
                  placeholder="Leave blank for never"
                  value={defaultExpDays}
                  onChange={(e) => setDefaultExpDays(e.target.value)}
                />
              </div>
            </div>
            {profileMsg && <p className="text-sm text-emerald-600">{profileMsg}</p>}
            {profileErr && <p className="text-sm text-destructive">{profileErr}</p>}
            <Button type="submit" disabled={savingProfile}>
              {savingProfile ? "Saving..." : "Save Profile"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Change Password</CardTitle>
          <CardDescription>Changing your password revokes all active refresh sessions.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onChangePassword)} className="space-y-4" noValidate>
            <div className="space-y-1.5">
              <Label htmlFor="current_password">Current Password</Label>
              <Input id="current_password" type="password" {...register("current_password")} />
              {pwdErrors.current_password && (
                <p className="text-xs text-destructive">{pwdErrors.current_password.message}</p>
              )}
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="new_password">New Password</Label>
                <Input id="new_password" type="password" {...register("new_password")} />
                {pwdErrors.new_password && (
                  <p className="text-xs text-destructive">{pwdErrors.new_password.message}</p>
                )}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="confirm_password">Confirm New Password</Label>
                <Input id="confirm_password" type="password" {...register("confirm_password")} />
                {pwdErrors.confirm_password && (
                  <p className="text-xs text-destructive">{pwdErrors.confirm_password.message}</p>
                )}
              </div>
            </div>
            {pwdMsg && <p className="text-sm text-emerald-600">{pwdMsg}</p>}
            {pwdErr && <p className="text-sm text-destructive">{pwdErr}</p>}
            <Button type="submit" disabled={changingPwd}>
              {changingPwd ? "Updating..." : "Update Password"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>API Keys</CardTitle>
          <CardDescription>
            Authenticate programmatic requests using the <code>X-API-Key</code> header. Raw keys are shown once.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleCreateApiKey} className="flex gap-2">
            <Input
              placeholder="Key label (e.g. Production CLI)"
              value={newKeyName}
              onChange={(e) => setNewKeyName(e.target.value)}
            />
            <Button type="submit">
              <Plus className="h-4 w-4" />
              Create Key
            </Button>
          </form>

          {createdRawKey && (
            <div className="flex items-center justify-between gap-3 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm">
              <div className="min-w-0">
                <p className="font-medium">Copy your new API key now — it will not be shown again:</p>
                <code className="block truncate font-mono text-xs">{createdRawKey}</code>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={async () => {
                  await navigator.clipboard.writeText(createdRawKey);
                  setCopiedKey(true);
                  setTimeout(() => setCopiedKey(false), 1800);
                }}
              >
                {copiedKey ? <Check className="h-4 w-4 text-emerald-600" /> : <Copy className="h-4 w-4" />}
              </Button>
            </div>
          )}

          {keyErr && <p className="text-sm text-destructive">{keyErr}</p>}

          {apiKeys.length === 0 ? (
            <p className="text-sm text-muted-foreground">No API keys created yet.</p>
          ) : (
            <div className="space-y-2">
              {apiKeys.map((k) => (
                <div key={k.id} className="flex items-center justify-between rounded-lg border p-3 text-sm">
                  <div className="flex items-center gap-3">
                    <KeyRound className="h-4 w-4 text-muted-foreground" />
                    <div>
                      <p className="font-medium">{k.name}</p>
                      <p className="font-mono text-xs text-muted-foreground">
                        {k.key_prefix}•••••••• • Created {formatLocalDate(k.created_at)}
                      </p>
                    </div>
                  </div>
                  {k.revoked_at ? (
                    <Badge variant="destructive">Revoked</Badge>
                  ) : (
                    <Button variant="outline" size="sm" onClick={() => void handleRevokeKey(k.id)}>
                      Revoke
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="border-destructive/40">
        <CardHeader>
          <CardTitle className="text-destructive">Danger Zone</CardTitle>
          <CardDescription>
            Permanently delete your account, all shortened links, and associated analytics.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="destructive" onClick={() => setConfirmDeleteOpen(true)}>
            <Trash2 className="h-4 w-4" />
            Delete Account
          </Button>
        </CardContent>
      </Card>

      <Modal
        open={confirmDeleteOpen}
        onClose={() => setConfirmDeleteOpen(false)}
        title="Delete Account Permanently"
        description="This action cannot be undone. All your links, API keys, and click history will be permanently deleted."
      >
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => setConfirmDeleteOpen(false)}>
            Cancel
          </Button>
          <Button variant="destructive" onClick={() => void handleDeleteAccount()}>
            Yes, Delete My Account
          </Button>
        </div>
      </Modal>
    </div>
  );
}
