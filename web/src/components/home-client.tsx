"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Clock, ArrowUpRight, AlertTriangle, Star, X } from "lucide-react";
import { useUIStore } from "@/lib/store";
import { fetchForecastLatest, fetchStaticStats, fetchUpcomingEvents } from "@/lib/api";
import {
  Card,
  Badge,
  ActivityBadge,
  VerdictBadge,
  CostChip,
  Skeleton,
  Button,
  InfoTip,
  AnimatedNumber,
} from "@/components/ui/primitives";
import { formatPrice, formatTime, pipSize } from "@/lib/utils";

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
      <polyline fill="none" stroke="var(--accent)" strokeWidth="1.5" points={pts} />
    </svg>
  );
}

export default function HomePage() {
  const {
    horizon,
    useLocalTime,
    selectedPair,
    setSelectedPair,
    watchlist,
    toggleWatchlist,
    onboardingDismissed,
    dismissOnboarding,
  } = useUIStore();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["forecast-latest", horizon],
    queryFn: () => fetchForecastLatest(horizon),
  });

  const { data: staticStats } = useQuery({
    queryKey: ["static-stats"],
    queryFn: fetchStaticStats,
  });

  const { data: upcomingEvents } = useQuery({
    queryKey: ["upcoming-events"],
    queryFn: () => fetchUpcomingEvents(3),
  });

  const horizonLabel = horizon === 60 ? "next hour" : `next ${horizon} min`;

  // W1: Today's UTC weekday (Mon=0..Sun=6) for selected pair
  const todayUtcDow = (new Date().getUTCDay() + 6) % 7;
  const heatmapToday = (staticStats?.best_time_heatmap ?? [])
    .filter((r) => r.pair === selectedPair && r.dow_num === todayUtcDow)
    .sort((a, b) => a.utc_hour - b.utc_hour);

  // C1: Sort pairs with watchlist first
  const sortedPairs = [...(data?.pairs ?? [])].sort((a, b) => {
    const ai = watchlist.indexOf(a.pair);
    const bi = watchlist.indexOf(b.pair);
    if (ai === -1 && bi === -1) return a.pair.localeCompare(b.pair);
    if (ai === -1) return 1;
    if (bi === -1) return -1;
    return ai - bi;
  });

  return (
    <div className="space-y-6">
      {/* U8: Plain headline */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div className="max-w-2xl">
          <h1 className="text-2xl font-semibold tracking-tight">Market now</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            See how far each currency pair is likely to move next, how far a stop needs to be to sit outside normal noise, and when news or costs make trading a bad idea.
          </p>
        </div>
        <div className="text-xs text-[var(--text-muted)] flex items-center gap-1.5 shrink-0">
          <span>
            Likely range (9 in 10 times) · <strong className="text-[var(--text)]">{horizonLabel}</strong>
          </span>
          <InfoTip text="Measured over 2023–2025 out-of-sample hours; 9 in 10 outcomes stay inside these bounds." />
        </div>
      </div>

      {/* U5: Skippable 3-step first-visit guide */}
      {!onboardingDismissed && (
        <Card className="border-[var(--accent)]/40 bg-[var(--elev-2)] p-4">
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-2">
              <div className="text-xs font-semibold uppercase tracking-wider text-[var(--accent-text,var(--accent))]">
                Quick guide (3 steps)
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-xs text-[var(--text-muted)]">
                <div>
                  <strong className="text-[var(--text)]">1. Likely range:</strong> How far price is likely to end up, and the wider stay-within band for stops.
                </div>
                <div>
                  <strong className="text-[var(--text)]">2. Noise-level stop &amp; size:</strong> On any pair page, pick Long/Short and your risk % to get an exact lot size.
                </div>
                <div>
                  <strong className="text-[var(--text)]">3. Proof:</strong> Every hit-rate claim links directly to live &amp; 2023–2025 results on{" "}
                  <Link href="/track-record" className="text-[var(--accent-text,var(--accent))] underline underline-offset-2">
                    Track record
                  </Link>.
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={dismissOnboarding}
              aria-label="Dismiss guide"
              className="text-[var(--text-muted)] hover:text-[var(--text)] cursor-pointer shrink-0"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </Card>
      )}

      {/* W2: Next 3 scheduled news releases */}
      {upcomingEvents && upcomingEvents.length > 0 && (
        <Card className="flex flex-wrap items-center gap-3 px-4 py-2.5">
          <span className="flex items-center gap-1.5 text-xs font-medium text-[var(--warn)]">
            <Clock className="h-3.5 w-3.5" />
            Next scheduled releases
          </span>
          <div className="flex flex-wrap items-center gap-2">
            {upcomingEvents.map((n, idx) => (
              <Badge key={`${n.time_utc}-${idx}`} variant="warn">
                {n.currency} {n.event.replace("_", " ")} · {formatTime(n.time_utc, useLocalTime)}
              </Badge>
            ))}
          </div>
        </Card>
      )}

      {error && (
        <Card className="flex items-center justify-between border-[var(--bad)]/40 p-4">
          <div className="flex items-center gap-2 text-sm text-[var(--bad)]">
            <AlertTriangle className="h-4 w-4" />
            <span>Could not load market forecasts.</span>
          </div>
          <Button size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </Card>
      )}

      {/* 6 Pair Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        {isLoading
          ? Array.from({ length: 6 }).map((_, i) => (
              <Card key={i} className="p-4 space-y-3">
                <Skeleton className="h-5 w-28" />
                <Skeleton className="h-8 w-40" />
                <Skeleton className="h-4 w-full" />
              </Card>
            ))
          : sortedPairs.map((p) => {
              const pip = pipSize(p.pair);
              const lowPrice = p.mid - p.range90_path_dn_pips * pip;
              const highPrice = p.mid + p.range90_path_up_pips * pip;
              const inWatch = watchlist.includes(p.pair);
              const verdict = p.verdict ?? (p.news.in_window || p.cost_share >= 0.25 ? "Wait" : p.cost_share >= 0.15 || p.activity === "Calm" ? "OK" : "Good");

              return (
                <Card
                  key={p.pair}
                  className="p-4 transition-colors hover:-translate-y-0.5 hover:border-[var(--accent)]/60"
                >
                  <div className="flex items-start justify-between gap-2">
                    <Link
                      href={`/pair/${p.pair}`}
                      onClick={() => setSelectedPair(p.pair)}
                      className="group"
                    >
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-base font-semibold group-hover:text-[var(--accent)]">
                          {p.pair}
                        </span>
                        <ArrowUpRight className="h-3.5 w-3.5 text-[var(--text-muted)] group-hover:text-[var(--accent)]" />
                      </div>
                      <div className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                        {formatPrice(p.pair, p.mid)}
                      </div>
                    </Link>
                    <div className="flex items-center gap-1.5">
                      <VerdictBadge verdict={verdict} />
                      <ActivityBadge activity={p.activity} />
                      <button
                        type="button"
                        onClick={() => toggleWatchlist(p.pair)}
                        aria-label={inWatch ? `Remove ${p.pair} from watchlist` : `Add ${p.pair} to watchlist`}
                        className="p-1 text-[var(--text-muted)] hover:text-[var(--warn)] cursor-pointer"
                      >
                        <Star className={`h-3.5 w-3.5 ${inWatch ? "fill-[var(--warn)] text-[var(--warn)]" : ""}`} />
                      </button>
                    </div>
                  </div>

                  <Link
                    href={`/pair/${p.pair}`}
                    onClick={() => setSelectedPair(p.pair)}
                    className="mt-4 block"
                  >
                    <div className="flex items-end justify-between">
                      <div>
                        <div className="text-xs text-[var(--text-muted)]">
                          Likely to end within
                        </div>
                        <div className="text-2xl font-semibold tabular-nums">
                          ±<AnimatedNumber value={p.range90_pips} decimals={1} />{" "}
                          <span className="text-sm font-normal text-[var(--text-muted)]">pips</span>
                        </div>
                        {/* U3: Show prices alongside pips */}
                        <div className="mt-0.5 font-mono text-xs text-[var(--text-muted)] tabular-nums">
                          Stay within {formatPrice(p.pair, lowPrice)} – {formatPrice(p.pair, highPrice)}
                        </div>
                      </div>
                      <Sparkline values={p.sparkline_24} />
                    </div>
                  </Link>

                  <div className="mt-3 flex flex-wrap items-center gap-1.5">
                    <CostChip costShare={p.cost_share} session={p.session} />
                    {p.news.in_window && p.news.event && (
                      <Badge variant="warn">News: {p.news.event}</Badge>
                    )}
                    {!p.band_5m_ok && (
                      <Badge variant="warn">Spread wide for 5m — use 15m</Badge>
                    )}
                  </div>
                </Card>
              );
            })}
      </div>

      {/* W1: Today's 24-hour best-time strip for selectedPair */}
      {heatmapToday.length > 0 && (
        <Card className="p-4 space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-medium">
              Move vs. trading cost today ({selectedPair} · {heatmapToday[0]?.dow} UTC)
            </h2>
            <Link href="/best-time" className="text-xs text-[var(--accent-text,var(--accent))] underline underline-offset-2">
              Full week heatmap →
            </Link>
          </div>
          <div className="grid grid-cols-12 gap-1 sm:grid-cols-24">
            {heatmapToday.map((cell) => {
              const r = cell.move_to_spread;
              const bg =
                r >= 10
                  ? "bg-[var(--ok)]/75"
                  : r >= 5
                  ? "bg-[var(--accent)]/60"
                  : r >= 3
                  ? "bg-[var(--warn)]/55"
                  : "bg-[var(--bad)]/60";
              return (
                <div
                  key={cell.utc_hour}
                  title={`${String(cell.utc_hour).padStart(2, "0")}:00 UTC · ${r.toFixed(1)}× spread`}
                  className="flex flex-col items-center gap-1"
                >
                  <div className={`h-6 w-full rounded-[4px] ${bg}`} />
                  <span className="text-[10px] text-[var(--text-muted)] tabular-nums">
                    {cell.utc_hour % 3 === 0 ? cell.utc_hour : ""}
                  </span>
                </div>
              );
            })}
          </div>
        </Card>
      )}
    </div>
  );
}
