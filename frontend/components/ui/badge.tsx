import * as React from "react";
import { cn } from "@/lib/utils";

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: "default" | "success" | "warning" | "destructive" | "secondary";
}

export function Badge({ className, variant = "default", ...props }: BadgeProps) {
  const styles: Record<NonNullable<BadgeProps["variant"]>, string> = {
    default: "bg-primary/10 text-primary border-primary/20",
    success: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/20",
    warning: "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/20",
    destructive: "bg-red-500/15 text-red-700 dark:text-red-300 border-red-500/20",
    secondary: "bg-secondary text-secondary-foreground border-border",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium",
        styles[variant],
        className
      )}
      {...props}
    />
  );
}
