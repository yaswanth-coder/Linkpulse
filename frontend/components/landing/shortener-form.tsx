"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Check, Copy, ExternalLink, Link2, Loader2 } from "lucide-react";
import { z } from "zod";
import { apiClient, ApiError } from "@/lib/api-client";
import { quickShortenSchema } from "@/lib/validators";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import type { ShortUrl } from "@/types";

type FormValues = z.infer<typeof quickShortenSchema>;

export function ShortenerForm() {
  const { toast } = useToast();
  const [result, setResult] = useState<ShortUrl | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(quickShortenSchema),
    defaultValues: { original_url: "" },
  });

  const onSubmit = async (values: FormValues) => {
    setServerError(null);
    setResult(null);
    setCopied(false);
    try {
      const created = await apiClient.createUrl({ original_url: values.original_url });
      setResult(created);
      toast({ title: "Short link created", variant: "success" });
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Unable to shorten URL right now. Please try again.";
      setServerError(message);
      toast({ title: "Failed to shorten URL", description: message, variant: "error" });
    }
  };

  const handleCopy = async () => {
    if (!result) return;
    try {
      await navigator.clipboard.writeText(result.short_url);
      setCopied(true);
      toast({ title: "Copied to clipboard", description: result.short_url, variant: "success" });
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setServerError("Failed to copy to clipboard.");
    }
  };

  return (
    <div className="mx-auto w-full max-w-2xl">
      <form
        onSubmit={handleSubmit(onSubmit)}
        className="flex flex-col gap-3 rounded-2xl border bg-card p-3 shadow-sm sm:flex-row sm:items-center"
        noValidate
      >
        <div className="relative flex-1">
          <Link2 className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="url"
            placeholder="Paste a long URL (https://example.com/your-long-link)"
            aria-label="Destination URL"
            className="border-0 bg-transparent pl-9 shadow-none focus-visible:ring-0"
            {...register("original_url")}
          />
        </div>
        <Button type="submit" size="lg" disabled={isSubmitting} className="shrink-0">
          {isSubmitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Shortening...
            </>
          ) : (
            "Shorten URL"
          )}
        </Button>
      </form>

      {errors.original_url && (
        <p className="mt-2 text-left text-sm text-destructive" role="alert">
          {errors.original_url.message}
        </p>
      )}

      {serverError && (
        <p className="mt-2 text-left text-sm text-destructive" role="alert">
          {serverError}
        </p>
      )}

      {result && (
        <div className="mt-4 flex flex-col items-start justify-between gap-3 rounded-xl border border-primary/30 bg-primary/5 p-4 text-left sm:flex-row sm:items-center">
          <div className="min-w-0 flex-1">
            <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
              Your short link is ready
            </p>
            <a
              href={result.short_url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-0.5 inline-flex items-center gap-1.5 truncate font-semibold text-primary hover:underline"
            >
              {result.short_url}
              <ExternalLink className="h-3.5 w-3.5 shrink-0" />
            </a>
          </div>
          <Button type="button" variant="outline" size="sm" onClick={() => void handleCopy()}>
            {copied ? (
              <>
                <Check className="h-4 w-4 text-emerald-600" />
                Copied
              </>
            ) : (
              <>
                <Copy className="h-4 w-4" />
                Copy link
              </>
            )}
          </Button>
        </div>
      )}
    </div>
  );
}
