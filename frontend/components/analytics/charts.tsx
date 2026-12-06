"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ReactNode } from "react";
import type {
  BreakdownItem,
  CityBreakdownItem,
  DailyClicksItem,
  HourlyClicksItem,
} from "@/types";

const PALETTE = ["#0284c7", "#0d9488", "#6366f1", "#f59e0b", "#ec4899", "#64748b"];

export function ClicksOverTimeChart({ data }: { data: DailyClicksItem[] }) {
  if (data.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-muted-foreground">
        No click activity recorded in this period yet.
      </div>
    );
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="clicksFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#0284c7" stopOpacity={0.3} />
              <stop offset="95%" stopColor="#0284c7" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
          <XAxis dataKey="date" tick={{ fontSize: 12 }} className="text-muted-foreground" />
          <YAxis allowDecimals={false} tick={{ fontSize: 12 }} className="text-muted-foreground" />
          <Tooltip
            contentStyle={{
              backgroundColor: "hsl(var(--card))",
              borderColor: "hsl(var(--border))",
              borderRadius: "8px",
            }}
          />
          <Area
            type="monotone"
            dataKey="clicks"
            name="Total Clicks"
            stroke="#0284c7"
            strokeWidth={2}
            fill="url(#clicksFill)"
          />
          <Area
            type="monotone"
            dataKey="unique_visitors"
            name="Est. Unique Visitors"
            stroke="#0d9488"
            strokeWidth={2}
            fillOpacity={0}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function HourlyTrafficChart({ data }: { data: HourlyClicksItem[] }) {
  const hasClicks = data.some((d) => d.clicks > 0);
  if (!hasClicks) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-muted-foreground">
        No hourly click distribution available yet.
      </div>
    );
  }

  const formatted = data.map((item) => ({
    label: `${String(item.hour).padStart(2, "0")}:00`,
    clicks: item.clicks,
  }));

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={formatted} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
          <XAxis dataKey="label" tick={{ fontSize: 11 }} interval={2} />
          <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
          <Tooltip
            contentStyle={{
              backgroundColor: "hsl(var(--card))",
              borderColor: "hsl(var(--border))",
              borderRadius: "8px",
            }}
          />
          <Bar dataKey="clicks" name="Clicks" fill="#0284c7" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function BreakdownPieChart({ data }: { data: BreakdownItem[] }) {
  if (data.length === 0) {
    return (
      <div className="flex h-56 items-center justify-center text-sm text-muted-foreground">
        No data yet.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="h-48 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="clicks"
              nameKey="name"
              cx="50%"
              cy="50%"
              innerRadius={45}
              outerRadius={75}
              paddingAngle={2}
            >
              {data.map((entry, idx) => (
                <Cell key={entry.name} fill={PALETTE[idx % PALETTE.length]} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                backgroundColor: "hsl(var(--card))",
                borderColor: "hsl(var(--border))",
                borderRadius: "8px",
              }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <div className="space-y-2">
        {data.slice(0, 6).map((item, idx) => (
          <div key={item.name} className="flex items-center justify-between text-sm">
            <div className="flex items-center gap-2 truncate">
              <span
                className="h-2.5 w-2.5 shrink-0 rounded-full"
                style={{ backgroundColor: PALETTE[idx % PALETTE.length] }}
              />
              <span className="truncate">{item.name}</span>
            </div>
            <span className="text-muted-foreground">
              {item.clicks} ({item.percentage}%)
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

function ProgressBarRow({
  label,
  clicks,
  percentage,
}: {
  label: ReactNode;
  clicks: number;
  percentage: number;
}) {
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between gap-2 text-sm">
        <span className="truncate font-medium">{label}</span>
        <span className="shrink-0 text-muted-foreground">
          {clicks} ({percentage}%)
        </span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-secondary">
        <div
          className="h-full rounded-full bg-primary transition-all"
          style={{ width: `${Math.min(100, percentage)}%` }}
        />
      </div>
    </div>
  );
}

export function BreakdownBarList({ data }: { data: BreakdownItem[] }) {
  if (data.length === 0) {
    return <p className="py-8 text-center text-sm text-muted-foreground">No data recorded yet.</p>;
  }

  return (
    <div className="space-y-3">
      {data.slice(0, 8).map((item) => (
        <ProgressBarRow
          key={item.name}
          label={item.name}
          clicks={item.clicks}
          percentage={item.percentage}
        />
      ))}
    </div>
  );
}

export function CityBreakdownList({ data }: { data: CityBreakdownItem[] }) {
  if (data.length === 0) {
    return <p className="py-8 text-center text-sm text-muted-foreground">No city data yet.</p>;
  }

  return (
    <div className="space-y-3">
      {data.slice(0, 8).map((item) => (
        <ProgressBarRow
          key={`${item.country}-${item.city}`}
          label={
            item.city === "Unknown" && item.country === "Unknown" ? (
              "Unknown"
            ) : (
              <>
                {item.city}, <span className="font-normal text-muted-foreground">{item.country}</span>
              </>
            )
          }
          clicks={item.clicks}
          percentage={item.percentage}
        />
      ))}
    </div>
  );
}
