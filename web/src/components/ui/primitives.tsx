"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import * as Tooltip from "@radix-ui/react-tooltip";
import { animate, useReducedMotion } from "framer-motion";
import { Info } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ActivityLevel, DataStatus, VerdictLevel } from "@/lib/types";

export function Card({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-[var(--radius-md)] border border-[var(--border)] bg-[var(--elev-1)] text-[var(--text)] transition-transform duration-150",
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
    neutral: "border-[var(--border)] bg-[var(--elev-2)] text-[var(--text-muted)]",
    accent: "border-[var(--accent)]/40 bg-[var(--accent)]/12 text-[var(--accent-text,var(--accent))]",
    ok: "border-[var(--ok)]/40 bg-[var(--ok)]/12 text-[var(--ok)]",
    warn: "border-[var(--warn)]/40 bg-[var(--warn)]/12 text-[var(--warn)]",
    bad: "border-[var(--bad)]/40 bg-[var(--bad)]/12 text-[var(--bad)]",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] border px-2 py-0.5 text-xs font-medium",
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
      "bg-[var(--elev-2)] text-[var(--text)] border-[var(--border)] hover:border-[var(--text-muted)]/50",
    ghost: "bg-transparent text-[var(--text-muted)] border-transparent hover:text-[var(--text)]",
  }[variant];
  const s = size === "sm" ? "px-2.5 py-1 text-xs min-h-[32px]" : "px-3 py-1.5 text-sm min-h-[36px]";
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-1.5 rounded-[var(--radius-sm)] border font-medium transition-colors disabled:opacity-50 cursor-pointer",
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
        "animate-pulse rounded-[var(--radius-sm)] bg-[var(--elev-2)]",
        className
      )}
    />
  );
}

export function AnimatedNumber({
  value,
  decimals = 1,
  suffix = "",
}: {
  value: number;
  decimals?: number;
  suffix?: string;
}) {
  const reduced = useReducedMotion();
  const [disp, setDisp] = useState(value);

  useEffect(() => {
    if (reduced) {
      setDisp(value);
      return;
    }
    const ctrl = animate(disp, value, {
      duration: 0.3,
      onUpdate: (latest) => setDisp(latest),
    });
    return () => ctrl.stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, reduced]);

  return (
    <span className="tabular-nums">
      {disp.toFixed(decimals)}
      {suffix}
    </span>
  );
}

export function InfoTip({
  text,
  href = "/track-record",
  linkLabel = "See proof",
}: {
  text: string;
  href?: string;
  linkLabel?: string;
}) {
  return (
    <Tooltip.Provider delayDuration={150}>
      <Tooltip.Root>
        <Tooltip.Trigger asChild>
          <button
            type="button"
            aria-label={text}
            className="inline-flex h-4 w-4 items-center justify-center rounded-full text-[var(--text-muted)] hover:text-[var(--text)] focus-visible:outline-none"
          >
            <Info className="h-3.5 w-3.5" />
          </button>
        </Tooltip.Trigger>
        <Tooltip.Portal>
          <Tooltip.Content
            sideOffset={6}
            className="z-50 max-w-xs rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--elev-3)] px-3 py-2 text-xs leading-relaxed text-[var(--text)] shadow-lg"
          >
            <p>{text}</p>
            {href && (
              <Link
                href={href}
                className="mt-1 inline-block text-[var(--accent)] hover:underline"
              >
                {linkLabel} →
              </Link>
            )}
            <Tooltip.Arrow className="fill-[var(--border)]" />
          </Tooltip.Content>
        </Tooltip.Portal>
      </Tooltip.Root>
    </Tooltip.Provider>
  );
}

export function ActivityBadge({ activity }: { activity: ActivityLevel }) {
  const variant =
    activity === "Calm" ? "ok" : activity === "Busy" ? "bad" : "neutral";
  return <Badge variant={variant}>{activity}</Badge>;
}

export function VerdictBadge({ verdict }: { verdict: VerdictLevel }) {
  const variant =
    verdict === "Good" ? "ok" : verdict === "Wait" ? "bad" : "warn";
  return (
    <span title="Fixed rule: scheduled event in horizon, or spread 25%+ of expected move = event/high cost; spread 15%+ or calm = moderate cost. Not backtested and not a trade signal.">
      <Badge variant={variant}>
        {verdict === "Good" ? "Lower est. cost" : verdict === "OK" ? "Moderate est. cost" : "Event or high cost"}
      </Badge>
    </span>
  );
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
  return <Badge variant={variant}>Trading cost {pct}% of move</Badge>;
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
        Historical replay{generatedAt ? ` · data to ${generatedAt.slice(0, 10)}` : ""}
      </Badge>
    );
  }
  if (status === "closed") {
    return (
      <Badge variant="neutral" className="tabular-nums">
        <span className="h-2 w-2 rounded-full bg-[var(--text-muted)]" />
        Market closed (weekend)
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
      <span className="h-2 w-2 animate-pulse rounded-full bg-[var(--ok)]" />
      Live · {timeLabel}
    </Badge>
  );
}
