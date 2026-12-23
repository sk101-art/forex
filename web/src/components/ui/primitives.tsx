"use client";

import React from "react";
import { cn } from "@/lib/utils";
import type { ActivityLevel, DataStatus } from "@/lib/types";

export function Card({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-[10px] border border-[var(--border)] bg-[var(--panel)] text-[var(--text)]",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function Badge({
  variant = "neutral",
  className,
  children,
}: {
  variant?: "neutral" | "accent" | "ok" | "warn" | "bad";
  className?: string;
  children: React.ReactNode;
}) {
  const styles: Record<string, string> = {
    neutral: "border-[var(--border)] bg-[var(--panel-raised)] text-[var(--text-muted)]",
    accent: "border-[var(--accent)]/40 bg-[var(--accent)]/12 text-[var(--accent)]",
    ok: "border-[var(--ok)]/40 bg-[var(--ok)]/12 text-[var(--ok)]",
    warn: "border-[var(--warn)]/40 bg-[var(--warn)]/12 text-[var(--warn)]",
    bad: "border-[var(--bad)]/40 bg-[var(--bad)]/12 text-[var(--bad)]",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-[8px] border px-2 py-0.5 text-xs font-medium",
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

export function Button({
  variant = "secondary",
  size = "md",
  className,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost";
  size?: "sm" | "md";
}) {
  const v = {
    primary: "bg-[var(--accent)] text-white hover:opacity-90 border-transparent",
    secondary:
      "bg-[var(--panel-raised)] text-[var(--text)] border-[var(--border)] hover:border-[var(--text-muted)]/50",
    ghost: "bg-transparent text-[var(--text-muted)] border-transparent hover:text-[var(--text)]",
  }[variant];
  const s = size === "sm" ? "px-2.5 py-1 text-xs" : "px-3 py-1.5 text-sm";
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-1.5 rounded-[8px] border font-medium transition-colors disabled:opacity-50 cursor-pointer",
        v,
        s,
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "animate-pulse rounded-[8px] bg-[var(--panel-raised)]",
        className
      )}
    />
  );
}

export function ActivityBadge({ activity }: { activity: ActivityLevel }) {
  const variant =
    activity === "Calm" ? "ok" : activity === "Busy" ? "bad" : "neutral";
  return <Badge variant={variant}>{activity}</Badge>;
}

export function CostChip({
  costShare,
  session,
}: {
  costShare: number;
  session: string;
}) {
  const pct = Math.round(costShare * 100);
  if (session === "rollover") {
    return (
      <Badge variant="bad">
        Rollover: spreads are wide ({pct}% of move)
      </Badge>
    );
  }
  const variant = pct <= 10 ? "ok" : pct <= 20 ? "warn" : "bad";
  return <Badge variant={variant}>Spread {pct}% of move</Badge>;
}

export function DataStatusBadge({
  status,
  generatedAt,
}: {
  status: DataStatus;
  generatedAt?: string;
}) {
  const timeLabel = generatedAt
    ? new Date(generatedAt).toISOString().slice(11, 16) + " UTC"
    : "";
  if (status === "replay") {
    return (
      <Badge variant="accent" className="tabular-nums">
        <span className="h-2 w-2 rounded-full bg-[var(--accent)]" />
        Replay data {timeLabel ? `· ${timeLabel}` : ""}
      </Badge>
    );
  }
  if (status === "delayed") {
    return (
      <Badge variant="warn" className="tabular-nums">
        <span className="h-2 w-2 rounded-full bg-[var(--warn)]" />
        Data delayed · {timeLabel}
      </Badge>
    );
  }
  if (status === "stale") {
    return (
      <Badge variant="bad" className="tabular-nums">
        <span className="h-2 w-2 rounded-full bg-[var(--bad)]" />
        Stale · {timeLabel}
      </Badge>
    );
  }
  return (
    <Badge variant="ok" className="tabular-nums">
      <span className="h-2 w-2 rounded-full bg-[var(--ok)]" />
      Live · {timeLabel}
    </Badge>
  );
}
