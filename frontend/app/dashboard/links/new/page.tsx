"use client";

import { useState } from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, Check, Copy, ExternalLink, Loader2 } from "lucide-react";
import { z } from "zod";
import { apiClient, ApiError } from "@/lib/api-client";
import { createLinkSchema } from "@/lib/validators";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useToast } from "@/components/ui/toast";
import type { ShortUrl } from "@/types";

type CreateLinkValues = z.infer<typeof createLinkSchema>;

export default function CreateLinkPage() {
  const { toast } = useToast();
  const [created, setCreated] = useState<ShortUrl | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<CreateLinkValues>({
    resolver: zodResolver(createLinkSchema),
  });

  const onSubmit = async (values: CreateLinkValues) => {
    setServerError(null);
    setCreated(null);
    try {
      const payload = {
        original_url: values.original_url,
        title: values.title || undefined,
        custom_alias: values.custom_alias || undefined,
        expires_at: values.expires_at ? new Date(values.expires_at).toISOString() : undefined,
        password: values.password || undefined,
        utm_source: values.utm_source || undefined,
        utm_medium: values.utm_medium || undefined,
        utm_campaign: values.utm_campaign || undefined,
        utm_content: values.utm_content || undefined,
        utm_term: values.utm_term || undefined,
      };
      const res = await apiClient.createUrl(payload);
      setCreated(res);
      toast({ title: "Short link created", description: res.short_url, variant: "success" });
      reset();
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Failed to create short link.";
      setServerError(msg);
      toast({ title: "Create link failed", description: msg, variant: "error" });
    }
  };

  const handleCopy = async () => {
    if (!created) return;
    await navigator.clipboard.writeText(created.short_url);
    setCopied(true);
    toast({ title: "Copied to clipboard", description: created.short_url, variant: "success" });
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="flex items-center gap-3">
        <Link href="/dashboard/links">
          <Button variant="ghost" size="icon" aria-label="Back to links">
            <ArrowLeft className="h-4 w-4" />
          </Button>
        </Link>
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Create Short Link</h1>
          <p className="text-sm text-muted-foreground">
            Configure a custom alias, expiration, password protection, and UTM parameters.
          </p>
        </div>
      </div>

      {created && (
        <Card className="border-emerald-500/40 bg-emerald-500/5">
          <CardContent className="flex flex-col justify-between gap-3 pt-5 sm:flex-row sm:items-center">
            <div className="min-w-0">
              <p className="text-xs font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
                Link created successfully
              </p>
              <a
                href={created.short_url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-1 inline-flex items-center gap-1 font-semibold text-primary hover:underline"
              >
                {created.short_url}
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => void handleCopy()}>
                {copied ? <Check className="h-4 w-4 text-emerald-600" /> : <Copy className="h-4 w-4" />}
                {copied ? "Copied" : "Copy"}
              </Button>
              <Link href={`/dashboard/links/${created.id}/analytics`}>
                <Button size="sm">View Analytics</Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Link Details</CardTitle>
          <CardDescription>All fields except Destination URL are optional.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <div className="space-y-1.5">
              <Label htmlFor="original_url">Destination URL *</Label>
              <Input
                id="original_url"
                type="url"
                placeholder="https://example.com/articles/launch-post"
                {...register("original_url")}
              />
              {errors.original_url && (
                <p className="text-xs text-destructive">{errors.original_url.message}</p>
              )}
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="title">Link Title</Label>
                <Input id="title" placeholder="Spring Launch Blog" {...register("title")} />
                {errors.title && <p className="text-xs text-destructive">{errors.title.message}</p>}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="custom_alias">Custom Alias</Label>
                <Input id="custom_alias" placeholder="spring-launch" {...register("custom_alias")} />
                {errors.custom_alias && (
                  <p className="text-xs text-destructive">{errors.custom_alias.message}</p>
                )}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="expires_at">Expiration Date &amp; Time</Label>
                <Input id="expires_at" type="datetime-local" {...register("expires_at")} />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="password">Optional Password Protection</Label>
                <Input
                  id="password"
                  type="password"
                  placeholder="Minimum 4 characters"
                  {...register("password")}
                />
                {errors.password && (
                  <p className="text-xs text-destructive">{errors.password.message}</p>
                )}
              </div>
            </div>

            <div className="border-t pt-4">
              <p className="mb-3 text-sm font-medium">Campaign Parameters (UTM)</p>
              <div className="grid gap-3 sm:grid-cols-3">
                <Input placeholder="utm_source (e.g. linkedin)" {...register("utm_source")} />
                <Input placeholder="utm_medium (e.g. social)" {...register("utm_medium")} />
                <Input placeholder="utm_campaign (e.g. q2_launch)" {...register("utm_campaign")} />
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <Input placeholder="utm_content (optional)" {...register("utm_content")} />
                <Input placeholder="utm_term (optional)" {...register("utm_term")} />
              </div>
            </div>

            {serverError && (
              <div className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">
                {serverError}
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <Link href="/dashboard/links">
                <Button type="button" variant="outline">
                  Cancel
                </Button>
              </Link>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Creating...
                  </>
                ) : (
                  "Create Short Link"
                )}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
