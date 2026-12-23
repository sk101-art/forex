"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Clock, ArrowUpRight, AlertTriangle } from "lucide-react";
import { useUIStore } from "@/lib/store";
import { fetchForecastLatest, fetchStaticStats } from "@/lib/api";
import { Card, Badge, ActivityBadge, CostChip, Skeleton, Button } from "@/components/ui/primitives";
import { formatPrice, formatTime } from "@/lib/utils";

function Sparkline({ values }: { values?: number[] }) {
  if (!values || values.length < 2) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const w = 96;
  const h = 24;
  const pts = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * w;
      const y = h - ((v - min) / span) * (h - 4) - 2;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg width={w} height={h} aria-hidden="true" className="overflow-visible">
      <polyline
        fill="none"
        stroke="var(--accent)"
        strokeWidth="1.5"
        points={pts}
      />
    </svg>
  );
}

export default function HomePage() {
  const { horizon, useLocalTime, setSelectedPair } = useUIStore();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["forecast-latest", horizon],
    queryFn: () => fetchForecastLatest(horizon),
  });

  const { data: staticStats } = useQuery({
    queryKey: ["static-stats"],
    queryFn: fetchStaticStats,
  });

  const horizonLabel = horizon === 60 ? "next hour" : `next ${horizon} min`;

  // Extract unique upcoming/recent news from pairs
  const newsItems = (data?.pairs ?? [])
    .filter((p) => p.news?.event)
    .reduce<{ event: string; currency: string; time_utc: string; minutes_to: number; pairs: string[] }[]>(
      (acc, p) => {
        const key = `${p.news.event}-${p.news.time_utc}`;
        const existing = acc.find((x) => `${x.event}-${x.time_utc}` === key);
        if (existing) {
          existing.pairs.push(p.pair);
        } else if (p.news.event && p.news.time_utc) {
          acc.push({
            event: p.news.event,
            currency: p.news.currency ?? "",
            time_utc: p.news.time_utc,
            minutes_to: p.news.minutes_to ?? 0,
            pairs: [p.pair],
          });
        }
        return acc;
      },
      []
    )
    .slice(0, 3);

  // Best time strip: Wednesday (or latest day) row for EURUSD
  const heatmapToday = (staticStats?.best_time_heatmap ?? [])
    .filter((r) => r.pair === "EURUSD" && r.dow_num === 2)
    .sort((a, b) => a.utc_hour - b.utc_hour);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Market now</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Forecasts how much the price may move, not which way.
          </p>
        </div>
        <div className="text-xs text-[var(--text-muted)]">
          Showing <span className="font-medium text-[var(--text)]">90% range</span> (9 in 10 times) for the {horizonLabel}
        </div>
      </div>

      {/* News strip */}
      {mounted && newsItems.length > 0 && (
        <Card className="flex flex-wrap items-center gap-3 px-4 py-2.5">
          <span className="flex items-center gap-1.5 text-xs font-medium text-[var(--text-muted)]">
            <Clock className="h-3.5 w-3.5 text-[var(--warn)]" />
            High-impact schedule:
          </span>
          {newsItems.map((n) => (
            <Link
              key={`${n.event}-${n.time_utc}`}
              href={`/pair/${n.pairs[0]}`}
              onClick={() => setSelectedPair(n.pairs[0])}
              className="inline-flex items-center gap-2 rounded-[8px] border border-[var(--border)] bg-[var(--panel-raised)] px-2.5 py-1 text-xs hover:border-[var(--accent)]"
            >
              <span className="font-semibold text-[var(--warn)]">{n.event}</span>
              <span className="text-[var(--text-muted)]">
                {formatTime(n.time_utc, useLocalTime)}
              </span>
              <span className="font-mono text-[11px] text-[var(--text-muted)]">
                ({n.pairs.join(", ")})
              </span>
            </Link>
          ))}
        </Card>
      )}

      {error && (
        <Card className="flex items-center justify-between border-[var(--bad)]/50 p-4">
          <div className="flex items-center gap-2 text-sm text-[var(--bad)]">
            <AlertTriangle className="h-4 w-4" />
            Could not load latest forecasts.
          </div>
          <Button size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </Card>
      )}

      {/* Pair cards grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {!mounted || isLoading
          ? Array.from({ length: 6 }).map((_, i) => (
              <Card key={i} className="space-y-4 p-4">
                <Skeleton className="h-5 w-24" />
                <Skeleton className="h-10 w-36" />
                <Skeleton className="h-6 w-full" />
              </Card>
            ))
          : (data?.pairs ?? []).map((p) => (
              <Link
                key={p.pair}
                href={`/pair/${p.pair}`}
                onClick={() => setSelectedPair(p.pair)}
                className="group block"
              >
                <Card className="h-full p-4 transition-colors group-hover:border-[var(--accent)]">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-base font-semibold">{p.pair}</span>
                      <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                        {formatPrice(p.pair, p.mid)}
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <ActivityBadge activity={p.activity} />
                      <ArrowUpRight className="h-4 w-4 text-[var(--text-muted)] group-hover:text-[var(--accent)]" />
                    </div>
                  </div>

                  <div className="mt-4 flex items-baseline justify-between">
                    <div>
                      <div className="font-mono text-3xl font-semibold tracking-tight tabular-nums">
                        ±{p.range90_pips.toFixed(1)} <span className="text-base font-normal text-[var(--text-muted)]">pips</span>
                      </div>
                      <div className="mt-0.5 text-xs text-[var(--text-muted)]">
                        9 in 10 times · {horizonLabel}
                      </div>
                    </div>
                    <Sparkline values={p.sparkline_24} />
                  </div>

                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <CostChip costShare={p.cost_share} session={p.session} />
                    {p.news?.in_window && (
                      <Badge variant="warn">News: {p.news.event}</Badge>
                    )}
                    <span className="ml-auto text-[11px] capitalize text-[var(--text-muted)]">
                      {p.session.replace("_", " ")}
                    </span>
                  </div>
                </Card>
              </Link>
            ))}
      </div>

      {/* Best time strip */}
      {mounted && heatmapToday.length > 0 && (
        <Card className="p-4">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-medium">
              Best time strip (EUR/USD move-to-spread ratio by UTC hour)
            </h2>
            <Link href="/best-time" className="text-xs text-[var(--accent)] hover:underline">
              Full weekly heatmap →
            </Link>
          </div>
          <div className="grid grid-cols-12 gap-1 sm:grid-cols-24">
            {heatmapToday.map((cell) => {
              const r = cell.move_to_spread;
              const bg =
                r >= 15
                  ? "bg-[var(--ok)]/25 text-[var(--ok)]"
                  : r >= 8
                  ? "bg-[var(--accent)]/20 text-[var(--text)]"
                  : r >= 4
                  ? "bg-[var(--panel-raised)] text-[var(--text-muted)]"
                  : "bg-[var(--bad)]/20 text-[var(--bad)]";
              return (
                <div
                  key={cell.utc_hour}
                  title={`${String(cell.utc_hour).padStart(2, "0")}:00 UTC · ${r.toFixed(1)}× spread`}
                  className={`rounded px-1 py-1.5 text-center font-mono text-[10px] tabular-nums ${bg}`}
                >
                  <div>{String(cell.utc_hour).padStart(2, "0")}</div>
                  <div className="font-semibold">{r.toFixed(0)}×</div>
                </div>
              );
            })}
          </div>
        </Card>
      )}
    </div>
  );
}
