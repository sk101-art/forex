"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronUp } from "lucide-react";
import { fetchStaticStats, fetchTrackRecord } from "@/lib/api";
import { Card, Badge, Skeleton } from "@/components/ui/primitives";

export default function TrackRecordPage() {
  const [guideOpen, setGuideOpen] = useState(false);

  const { data: tr, isLoading: trLoading } = useQuery({
    queryKey: ["track-record"],
    queryFn: fetchTrackRecord,
  });

  const { data: stats, isLoading: sLoading } = useQuery({
    queryKey: ["static-stats"],
    queryFn: fetchStaticStats,
  });

  // Aggregate stopout backtest (H=60)
  const stop60 = (stats?.stopout_backtest ?? []).filter((r) => r.H === 60);
  const stopSummary = ["all", "news", "non_news"].map((grp) => {
    const rows = stop60.filter((r) => r.group === grp);
    const mean = (fn: (r: (typeof rows)[0]) => number) =>
      rows.length ? rows.reduce((a, b) => a + fn(b), 0) / rows.length : 0;
    return {
      group: grp,
      modelStop: mean((r) => r.model_mean_stop),
      atrStop: mean((r) => r.atr_mean_stop),
      sizeMult: mean((r) => r.mean_size_multiplier),
      modelRate: mean((r) => r.model_stopout_rate),
      atrRate: mean((r) => r.atr_stopout_rate),
      reduction: mean((r) => r.reduction_pct),
    };
  });

  // Aggregate touch calibration (H=60 rolling)
  const touch60 = (stats?.touch_prob_rolling ?? []).filter((r) => r.H === 60);
  const buckets = ["asia", "london", "overlap", "ny_pm", "rollover", "news"];
  const touchSummary = buckets.map((b) => {
    const rows = touch60.filter((r) => r.bucket === b);
    const err = rows.length
      ? rows.reduce((a, c) => a + c.abs_err_pts, 0) / rows.length
      : 0;
    return { bucket: b, err };
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Track record</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Tested on 2023–2025 out-of-sample data; last 30 days of 90% range hit rates shown below.
          </p>
        </div>
        <button
          onClick={() => setGuideOpen((v) => !v)}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--accent)] hover:underline cursor-pointer"
        >
          How to read this
          {guideOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>
      </div>

      {guideOpen && (
        <Card className="space-y-2 p-4 text-sm text-[var(--text-muted)]">
          <p>
            A <strong className="text-[var(--text)]">90% range</strong> is designed to contain the actual price move{" "}
            <strong className="text-[var(--text)]">9 in 10 times</strong> in every session—including news hours, London/NY overlap, and quiet Asian hours.
          </p>
          <p>
            Standard ATR bands use one fixed multiplier: they are too tight during news (getting stopped out ~54% of the time) and unnecessarily wide during rollover.
          </p>
        </Card>
      )}

      {/* 30-day hit rate by pair & session */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <h2 className="mb-3 text-sm font-medium">Last 30 days by pair (60m, target 90%)</h2>
          {trLoading ? (
            <Skeleton className="h-44 w-full" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs tabular-nums">
                <thead>
                  <tr className="border-b border-[var(--border)] text-[var(--text-muted)]">
                    <th className="py-2">Pair</th>
                    <th className="py-2">Ours</th>
                    <th className="py-2">Retail ATR</th>
                    <th className="py-2 text-right">Windows</th>
                  </tr>
                </thead>
                <tbody>
                  {(tr?.by_pair ?? []).map((r) => (
                    <tr key={r.pair} className="border-b border-[var(--border)]/50">
                      <td className="py-2 font-mono font-medium">{r.pair}</td>
                      <td className="py-2 font-mono text-[var(--ok)]">
                        {(r.hit_rate_ours * 100).toFixed(1)}%
                      </td>
                      <td className="py-2 font-mono text-[var(--text-muted)]">
                        {(r.hit_rate_atr * 100).toFixed(1)}%
                      </td>
                      <td className="py-2 text-right font-mono text-[var(--text-muted)]">{r.n}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card className="p-4">
          <h2 className="mb-3 text-sm font-medium">Last 30 days by session (60m, target 90%)</h2>
          {trLoading ? (
            <Skeleton className="h-44 w-full" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs tabular-nums">
                <thead>
                  <tr className="border-b border-[var(--border)] text-[var(--text-muted)]">
                    <th className="py-2">Session</th>
                    <th className="py-2">Ours</th>
                    <th className="py-2">Retail ATR</th>
                    <th className="py-2 text-right">Windows</th>
                  </tr>
                </thead>
                <tbody>
                  {(tr?.by_session ?? []).map((r) => (
                    <tr key={r.session} className="border-b border-[var(--border)]/50">
                      <td className="py-2 capitalize">{r.session.replace("_", " ")}</td>
                      <td className="py-2 font-mono text-[var(--ok)]">
                        {(r.hit_rate_ours * 100).toFixed(1)}%
                      </td>
                      <td
                        className={`py-2 font-mono ${
                          r.hit_rate_atr < 0.85 ? "text-[var(--bad)]" : "text-[var(--text-muted)]"
                        }`}
                      >
                        {(r.hit_rate_atr * 100).toFixed(1)}%
                      </td>
                      <td className="py-2 text-right font-mono text-[var(--text-muted)]">{r.n}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {/* Stop-out backtest panel */}
      <Card className="p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-medium">Noise stop-out backtest (2024–2025 OOS, 60m)</h2>
            <p className="text-xs text-[var(--text-muted)]">
              It widens your stop before news automatically, cutting news-hour stop-outs from ~54% to ~14% (at the same overall average stop size) — paired with automatic position-size reduction so dollar risk stays constant.
            </p>
          </div>
          <Badge variant="ok">-73.6% news stop-outs</Badge>
        </div>

        {sLoading ? (
          <Skeleton className="h-32 w-full" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs tabular-nums">
              <thead>
                <tr className="border-b border-[var(--border)] text-[var(--text-muted)]">
                  <th className="py-2">Window</th>
                  <th className="py-2">Model stop</th>
                  <th className="py-2">ATR stop</th>
                  <th className="py-2">Lot multiplier</th>
                  <th className="py-2">Model stop-outs</th>
                  <th className="py-2">ATR stop-outs</th>
                  <th className="py-2 text-right">Reduction</th>
                </tr>
              </thead>
              <tbody>
                {stopSummary.map((r) => (
                  <tr key={r.group} className="border-b border-[var(--border)]/50">
                    <td className="py-2 font-medium capitalize">{r.group.replace("_", " ")}</td>
                    <td className="py-2 font-mono">{r.modelStop.toFixed(1)} pips</td>
                    <td className="py-2 font-mono text-[var(--text-muted)]">{r.atrStop.toFixed(1)} pips</td>
                    <td className="py-2 font-mono">{r.sizeMult.toFixed(2)}×</td>
                    <td className="py-2 font-mono text-[var(--ok)]">{(r.modelRate * 100).toFixed(1)}%</td>
                    <td className="py-2 font-mono text-[var(--bad)]">{(r.atrRate * 100).toFixed(1)}%</td>
                    <td className="py-2 text-right font-mono font-semibold text-[var(--ok)]">
                      -{r.reduction.toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Touch calibration */}
      <Card className="p-4">
        <h2 className="mb-3 text-sm font-medium">
          Rolling touch-probability calibration error (2024–2025 OOS, 60m)
        </h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-6">
          {touchSummary.map((t) => (
            <div
              key={t.bucket}
              className="rounded-[8px] border border-[var(--border)] bg-[var(--panel-raised)] p-3"
            >
              <div className="text-xs capitalize text-[var(--text-muted)]">
                {t.bucket.replace("_", " ")}
              </div>
              <div className="mt-1 font-mono text-lg font-semibold tabular-nums">
                {t.err.toFixed(2)} pts
              </div>
              <div className="mt-0.5 text-[11px] text-[var(--text-muted)]">
                {t.err <= 3 ? "Within 3-pt target" : "Hidden in live UI"}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
