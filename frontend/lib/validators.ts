import { z } from "zod";

const RESERVED_ALIASES = new Set([
  "api",
  "dashboard",
  "login",
  "register",
  "settings",
  "admin",
  "docs",
  "redoc",
  "openapi.json",
  "health",
  "static",
  "_next",
  "favicon.ico",
  "auth",
  "urls",
  "analytics",
]);

export const httpUrlSchema = z
  .string()
  .trim()
  .min(1, "URL is required")
  .max(2048, "URL must be 2048 characters or fewer")
  .refine((val) => {
    try {
      const parsed = new URL(val);
      return parsed.protocol === "http:" || parsed.protocol === "https:";
    } catch {
      return false;
    }
  }, "Enter a valid http:// or https:// URL");

export const quickShortenSchema = z.object({
  original_url: httpUrlSchema,
});

export const registerSchema = z
  .object({
    name: z.string().trim().min(2, "Name must be at least 2 characters").max(120),
    email: z.string().trim().email("Enter a valid email address"),
    password: z
      .string()
      .min(8, "Password must be at least 8 characters")
      .max(128)
      .refine((v) => /[A-Za-z]/.test(v) && /\d/.test(v), "Must contain at least one letter and one number"),
    confirmPassword: z.string().min(1, "Please confirm your password"),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });

export const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

export const createLinkSchema = z.object({
  original_url: httpUrlSchema,
  title: z.string().trim().max(200, "Title must be 200 characters or fewer").optional(),
  custom_alias: z
    .string()
    .trim()
    .optional()
    .refine(
      (val) => !val || /^[a-zA-Z0-9_-]{3,32}$/.test(val),
      "Alias must be 3-32 characters (letters, numbers, hyphens, underscores)"
    )
    .refine((val) => !val || !RESERVED_ALIASES.has(val.toLowerCase()), "This alias is reserved"),
  expires_at: z.string().optional(),
  password: z
    .string()
    .optional()
    .refine((val) => !val || val.length >= 4, "Link password must be at least 4 characters"),
  utm_source: z.string().trim().max(100).optional(),
  utm_medium: z.string().trim().max(100).optional(),
  utm_campaign: z.string().trim().max(100).optional(),
  utm_content: z.string().trim().max(100).optional(),
  utm_term: z.string().trim().max(100).optional(),
});

export const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, "Current password is required"),
    new_password: z
      .string()
      .min(8, "New password must be at least 8 characters")
      .max(128)
      .refine((v) => /[A-Za-z]/.test(v) && /\d/.test(v), "Must contain at least one letter and one number"),
    confirm_password: z.string().min(1, "Confirm your new password"),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "Passwords do not match",
    path: ["confirm_password"],
  });
