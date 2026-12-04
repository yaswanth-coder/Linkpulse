import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  Clock,
  Globe,
  Lock,
  QrCode,
  ShieldCheck,
  Zap,
} from "lucide-react";
import { Navbar } from "@/components/layout/navbar";
import { Footer } from "@/components/layout/footer";
import { ShortenerForm } from "@/components/landing/shortener-form";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

const features = [
  {
    title: "Fast Cache-Aside Redirects",
    description:
      "Redis-backed short code lookup with automatic PostgreSQL fallback keeps redirects fast and reliable.",
    icon: Zap,
  },
  {
    title: "Rich Click Analytics",
    description:
      "Track daily and hourly traffic, referrers, devices, browsers, operating systems, and approximate geography.",
    icon: BarChart3,
  },
  {
    title: "Custom Branded Aliases",
    description:
      "Reserve memorable slugs like /portfolio or /launch with strict route and collision protection.",
    icon: Globe,
  },
  {
    title: "Instant QR Codes",
    description:
      "Generate downloadable PNG or SVG QR codes for every shortened link ready for print or slides.",
    icon: QrCode,
  },
  {
    title: "Expiration & Access Control",
    description:
      "Set UTC expiration timestamps, pause links anytime, or add optional password protection.",
    icon: Clock,
  },
  {
    title: "Security & Bot Filtering",
    description:
      "Strict HTTP/HTTPS validation, Argon2 password hashing, rate limiting, and privacy-preserving visitor estimates.",
    icon: ShieldCheck,
  },
];

const steps = [
  {
    step: "01",
    title: "Paste & Validate",
    description: "Submit any valid HTTP or HTTPS URL. Add an optional custom alias, expiration, or UTM tags.",
  },
  {
    step: "02",
    title: "Share Anywhere",
    description: "Copy your short link or download its QR code for social campaigns, resumes, or product launches.",
  },
  {
    step: "03",
    title: "Measure Performance",
    description: "Inspect real-time click breakdowns, unique visitor estimates, and export clean CSV reports.",
  },
];

export default function LandingPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />

      <main className="flex-1">
        <section className="mx-auto max-w-6xl px-4 pb-16 pt-16 text-center sm:px-6 md:pt-24">
          <div className="mx-auto inline-flex items-center gap-2 rounded-full border bg-card px-3.5 py-1 text-xs font-medium text-muted-foreground">
            <Lock className="h-3.5 w-3.5 text-primary" />
            LinkPulse — Short Links. Smarter Insights.
          </div>

          <h1 className="mx-auto mt-6 max-w-3xl text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
            Shorten every link. Understand every click.
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-base text-muted-foreground sm:text-lg">
            LinkPulse turns long URLs into clean, manageable links backed by PostgreSQL analytics,
            Redis caching, QR codes, and campaign attribution.
          </p>

          <div className="mt-8">
            <ShortenerForm />
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-3 text-sm text-muted-foreground">
            <Link href="/register">
              <Button variant="outline" size="sm">
                Create a free account
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <span>Unlock custom aliases, QR downloads, and full analytics dashboards.</span>
          </div>
        </section>

        <section id="features" className="border-t bg-card/40 py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="mb-10 max-w-2xl">
              <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
                Built for clarity, speed, and control
              </h2>
              <p className="mt-2 text-muted-foreground">
                Every feature is engineered end-to-end across FastAPI, PostgreSQL, Redis, and Next.js.
              </p>
            </div>
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {features.map((feature) => {
                const Icon = feature.icon;
                return (
                  <Card key={feature.title}>
                    <CardHeader>
                      <div className="mb-2 flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                        <Icon className="h-5 w-5" />
                      </div>
                      <CardTitle>{feature.title}</CardTitle>
                      <CardDescription>{feature.description}</CardDescription>
                    </CardHeader>
                  </Card>
                );
              })}
            </div>
          </div>
        </section>

        <section id="how-it-works" className="border-t py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">How it works</h2>
            <div className="mt-8 grid gap-6 md:grid-cols-3">
              {steps.map((item) => (
                <Card key={item.step}>
                  <CardHeader>
                    <span className="text-xs font-bold uppercase tracking-widest text-primary">
                      Step {item.step}
                    </span>
                    <CardTitle className="mt-1">{item.title}</CardTitle>
                    <CardDescription>{item.description}</CardDescription>
                  </CardHeader>
                </Card>
              ))}
            </div>
          </div>
        </section>

        <section id="analytics" className="border-t bg-card/40 py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <Card className="overflow-hidden">
              <CardContent className="grid gap-8 p-6 sm:p-10 lg:grid-cols-2 lg:items-center">
                <div>
                  <h2 className="text-2xl font-bold tracking-tight">
                    Real-time link intelligence without invasive tracking
                  </h2>
                  <p className="mt-3 text-muted-foreground">
                    See daily and hourly traffic spikes, separate automated bots from human visitors,
                    compare UTM campaigns, and export CSV reports with a single click.
                  </p>
                  <div className="mt-6 flex flex-wrap gap-3">
                    <Link href="/register">
                      <Button>Start tracking links</Button>
                    </Link>
                    <Link href="/login">
                      <Button variant="outline">Sign in to dashboard</Button>
                    </Link>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3 rounded-xl border bg-background p-4">
                  <div className="rounded-lg border bg-card p-4">
                    <p className="text-xs text-muted-foreground">Dimensions</p>
                    <p className="mt-1 text-lg font-semibold">Devices &amp; OS</p>
                    <p className="mt-1 text-xs text-muted-foreground">Mobile, Desktop, Tablet</p>
                  </div>
                  <div className="rounded-lg border bg-card p-4">
                    <p className="text-xs text-muted-foreground">Attribution</p>
                    <p className="mt-1 text-lg font-semibold">Referrers &amp; UTM</p>
                    <p className="mt-1 text-xs text-muted-foreground">Google, LinkedIn, Direct</p>
                  </div>
                  <div className="rounded-lg border bg-card p-4">
                    <p className="text-xs text-muted-foreground">Geography</p>
                    <p className="mt-1 text-lg font-semibold">Country &amp; City</p>
                    <p className="mt-1 text-xs text-muted-foreground">Approximate GeoIP lookup</p>
                  </div>
                  <div className="rounded-lg border bg-card p-4">
                    <p className="text-xs text-muted-foreground">Reporting</p>
                    <p className="mt-1 text-lg font-semibold">CSV Export</p>
                    <p className="mt-1 text-xs text-muted-foreground">24h, 7d, 30d, 90d, Custom</p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
