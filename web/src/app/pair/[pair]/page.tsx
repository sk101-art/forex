"use client";

import { use, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Check, Copy, Download, AlertTriangle } from "lucide-react";
import { useUIStore } from "@/lib/store";
import { fetchBars, fetchForecastLatest } from "@/lib/api";
import { PairChart } from "@/components/pair-chart";
import {
  Card,
  Badge,
  Button,
  ActivityBadge,
  VerdictBadge,
  CostChip,
  Skeleton,
  InfoTip,
} from "@/components/ui/primitives";
import { formatPrice, pipSize } from "@/lib/utils";
import type { HorizonMin, TouchProb } from "@/lib/types";

function interpolateOneSidedTouchProb(
  probs: TouchProb[],
  kTarget: number,
  side: "up" | "dn"
): number {
  if (!probs.length) return 0;
  const sorted = [...probs].sort((a, b) => a.k - b.k);
  const val = (t: TouchProb) => (side === "up" ? t.p_up : t.p_dn);
  if (kTarget <= sorted[0].k) return val(sorted[0]);
  if (kTarget >= sorted[sorted.length - 1].k) return val(sorted[sorted.length - 1]);
  for (let i = 0; i < sorted.length - 1; i++) {
    const a = sorted[i];
    const b = sorted[i + 1];
    if (kTarget >= a.k && kTarget <= b.k) {
      const t = (kTarget - a.k) / (b.k - a.k);
      return val(a) + t * (val(b) - val(a));
    }
  }
  return 0;
}

export default function PairPage({
  params,
}: {
  params: Promise<{ pair: string }>;
}) {
  const { pair: rawPair } = use(params);
  const pair = rawPair.toUpperCase();
  const searchParams = useSearchParams();
  const router = useRouter();

  const {
    horizon,
    setHorizon,
    compareAtr,
    toggleCompareAtr,
    balance,
    setBalance,
    riskPct,
    setRiskPct,
    setSelectedPair,
  } = useUIStore();

  const [tradeSide, setTradeSide] = useState<"long" | "short">("long");
  const [copied, setCopied] = useState(false);
  const [levelInput, setLevelInput] = useState("");

  useEffect(() => {
    setSelectedPair(pair);
  }, [pair, setSelectedPair]);

  // C4: Read shareable ?h= query param on mount
  useEffect(() => {
    const hParam = Number(searchParams.get("h"));
    if (hParam === 5 || hParam === 15 || hParam === 60) {
      if (hParam !== horizon) setHorizon(hParam as HorizonMin);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const { data: forecastData, isLoading: fLoading } = useQuery({
    queryKey: ["forecast-latest", horizon],
    queryFn: () => fetchForecastLatest(horizon),
  });

  const tf = horizon === 15 ? "15m" : "5m";
  const { data: bars, isLoading: bLoading } = useQuery({
    queryKey: ["bars", pair, tf],
    queryFn: () => fetchBars(pair, tf),
  });

  const pf = forecastData?.pairs.find((x) => x.pair === pair);
  const horizonText = horizon === 60 ? "next hour" : `next ${horizon} minutes`;
  const pip = pipSize(pair);

  // W4: Side-aware one-sided path range for safe stop & sizing
  const pathUpPips = pf?.range90_path_up_pips ?? pf?.range90_pips ?? 10;
  const pathDnPips = pf?.range90_path_dn_pips ?? pf?.range90_pips ?? 10;
  const stopPips = tradeSide === "long" ? pathDnPips : pathUpPips;
  const stopPrice = pf
    ? tradeSide === "long"
      ? pf.mid - stopPips * pip
      : pf.mid + stopPips * pip
    : 0;

  // W5: Exact USD pip value from API
  const pipValuePerLot = pf?.pip_value_usd_per_lot ?? 10;
  const riskDollars = (balance * riskPct) / 100;
  const lots = stopPips > 0 ? riskDollars / (stopPips * pipValuePerLot) : 0;

  // W6: Meaningful size % of normal
  const sizePct = pf?.size_pct_of_normal ?? 100;

  // W3: One-sided touch probability
  const customLevel = levelInput ? Number(levelInput) : null;
  const isValidLevel = pf != null && customLevel != null && Number.isFinite(customLevel) && customLevel > 0;
  const touchSide: "up" | "dn" = isValidLevel && customLevel >= pf.mid ? "up" : "dn";
  const distPips = isValidLevel ? Math.abs(customLevel - pf.mid) / pip : null;
  const kTarget = pf && distPips != null ? distPips / Math.max(pf.expected_move_pips, 0.1) : null;
  const touchProb =
    pf && kTarget != null && pf.touch_reliable
      ? interpolateOneSidedTouchProb(pf.touch_probs, kTarget, touchSide)
      : null;

  const stayLow = pf ? pf.mid - pathDnPips * pip : 0;
  const stayHigh = pf ? pf.mid + pathUpPips * pip : 0;

  const verdict = pf?.verdict ?? (pf?.news.in_window || (pf?.cost_share ?? 0) >= 0.25 ? "Wait" : (pf?.cost_share ?? 0) >= 0.15 || pf?.activity === "Calm" ? "OK" : "Good");
  const verdictReason = pf?.verdict_reason ?? (verdict === "Wait" ? "News or wide spread increases stop-out risk." : verdict === "OK" ? "Moderate spread share; check cost before entering." : "Normal-to-active conditions with low spread cost.");

  // C5: Export last 24h bars + current forecast summary CSV
  const handleExportCsv = () => {
    if (!bars || !pf) return;
    const last24 = bars.slice(-24);
    const header = "time_utc,pair,open,high,low,close,range90_end_pips,range90_path_up_pips,range90_path_dn_pips,atr_range_pips\n";
    const rows = last24
      .map((b) =>
        [
          new Date(b.t * 1000).toISOString(),
          pair,
          b.o,
          b.h,
          b.l,
          b.c,
          pf.range90_pips,
          pathUpPips,
          pathDnPips,
          pf.atr_range_pips,
        ].join(",")
      )
      .join("\n");
    const blob = new Blob([header + rows], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${pair}_h${horizon}_last24.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleCopyShareLink = () => {
    const url = `${window.location.origin}/pair/${pair}?h=${horizon}`;
    navigator.clipboard.writeText(url);
    router.replace(`/pair/${pair}?h=${horizon}`, { scroll: false });
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h1 className="font-mono text-2xl font-semibold">{pair}</h1>
          {pf && (
            <span className="font-mono text-lg text-[var(--text-muted)] tabular-nums">
              {formatPrice(pair, pf.mid)}
            </span>
          )}
          {pf && <VerdictBadge verdict={verdict} />}
          {pf && <ActivityBadge activity={pf.activity} />}
          {pf && <CostChip costShare={pf.cost_share} session={pf.session} />}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant={compareAtr ? "primary" : "secondary"} onClick={toggleCompareAtr}>
            Compare ATR(14)×1.5
          </Button>
          <Button size="sm" variant="secondary" onClick={handleExportCsv} disabled={!bars || !pf}>
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </Button>
          <Button size="sm" variant="secondary" onClick={handleCopyShareLink}>
            {copied ? <Check className="h-3.5 w-3.5 text-[var(--ok)]" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? "Copied" : "Share"}
          </Button>
        </div>
      </div>

      {/* U1: One-sentence plain-English answer */}
      {pf && (
        <Card className="border-[var(--accent)]/30 bg-[var(--elev-2)] px-4 py-3 text-sm leading-relaxed">
          Over the <strong>{horizonText}</strong>, {pair} will most likely stay between{" "}
          <strong className="font-mono tabular-nums">{formatPrice(pair, stayLow)}</strong> and{" "}
          <strong className="font-mono tabular-nums">{formatPrice(pair, stayHigh)}</strong>. A{" "}
          {tradeSide} stop closer than <strong className="tabular-nums">{stopPips.toFixed(1)} pips</strong> gets hit by normal noise more than 1 time in 10.
          {pf.news.in_window && pf.news.event
            ? ` ${pf.news.currency} ${pf.news.event} is in this window, so expect wider swings.`
            : ` ${verdictReason}`}
        </Card>
      )}

      {/* Alerts */}
      {pf && !pf.band_5m_ok && (
        <Card className="flex items-center justify-between border-[var(--warn)]/40 px-4 py-2.5 text-sm">
          <div className="flex items-center gap-2 text-[var(--warn)]">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>
              Spread is large compared to a 5-minute move on {pair}. Use the 15-minute band instead.
            </span>
          </div>
          <Button size="sm" variant="primary" onClick={() => setHorizon(15)}>
            Switch to 15m
          </Button>
        </Card>
      )}

      {/* D2: 2/3 chart + 1/3 sticky decision panel */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="p-4 lg:col-span-8">
          {bLoading || !bars || !pf ? (
            <Skeleton className="h-[460px] w-full" />
          ) : (
            <PairChart
              pair={pair}
              bars={bars}
              horizonMin={horizon}
              range90PathUpPips={pathUpPips}
              range90PathDnPips={pathDnPips}
              range99PathUpPips={pf.range99_path_up_pips}
              range99PathDnPips={pf.range99_path_dn_pips}
              atrRangePips={pf.atr_range_pips}
              compareAtr={compareAtr}
              customLevel={isValidLevel ? customLevel : null}
              levelProbPct={touchProb != null ? touchProb * 100 : null}
              news={pf.news}
            />
          )}
        </Card>

        {/* Sticky Decision Panel */}
        <div className="space-y-4 lg:col-span-4 lg:sticky lg:top-16 lg:self-start">
          {/* U6: Verdict + Likely Range (End vs Stay) */}
          <Card className="p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-xs font-medium text-[var(--text-muted)]">
                <span>Is now a good time?</span>
                <InfoTip text="Combines current market activity, spread share of expected move, and high-impact news." href="/methodology" linkLabel="Rules" />
              </div>
              {pf && <VerdictBadge verdict={verdict} />}
            </div>
            {pf && <p className="text-xs text-[var(--text-muted)]">{verdictReason}</p>}

            {fLoading || !pf ? (
              <Skeleton className="h-20 w-full" />
            ) : (
              <div className="border-t border-[var(--border)] pt-3 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-[var(--text-muted)] flex items-center gap-1">
                    Likely to stay within (9 in 10)
                    <InfoTip text="Intra-horizon path range used for stops and chart cones." />
                  </span>
                  <span className="font-mono text-sm font-semibold tabular-nums">
                    +{pathUpPips.toFixed(1)} / −{pathDnPips.toFixed(1)} pips
                  </span>
                </div>
                <div className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                  {formatPrice(pair, stayLow)} – {formatPrice(pair, stayHigh)}
                </div>
                <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
                  <span>Likely to end within ({horizonText})</span>
                  <span className="font-mono tabular-nums text-[var(--text)]">±{pf.range90_pips.toFixed(1)} pips</span>
                </div>
                <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
                  <span>ATR(14)×1.5 (5m scaled)</span>
                  <span className="font-mono tabular-nums">±{pf.atr_range_pips.toFixed(1)} pips</span>
                </div>
                <div className="pt-1">
                  <Link href="/track-record" className="text-xs text-[var(--accent-text,var(--accent))] underline underline-offset-2">
                    Verify 2023–2025 hit rates →
                  </Link>
                </div>
              </div>
            )}
          </Card>

          {/* W4, W5, W6: Side-aware Safe Stop & Position Size */}
          <Card className="p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[var(--text-muted)] flex items-center gap-1">
                Safe stop &amp; position size
                <InfoTip text="Uses the one-sided path range so normal noise hits your stop less than 1 in 10 times, with exact USD pip value." />
              </span>
              <div className="inline-flex rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--bg)] p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setTradeSide("long")}
                  className={`px-2 py-0.5 rounded-[4px] cursor-pointer ${
                    tradeSide === "long" ? "bg-[var(--accent)] text-white" : "text-[var(--text-muted)]"
                  }`}
                >
                  Long
                </button>
                <button
                  type="button"
                  onClick={() => setTradeSide("short")}
                  className={`px-2 py-0.5 rounded-[4px] cursor-pointer ${
                    tradeSide === "short" ? "bg-[var(--accent)] text-white" : "text-[var(--text-muted)]"
                  }`}
                >
                  Short
                </button>
              </div>
            </div>

            {pf && (
              <>
                <div className="flex items-baseline justify-between">
                  <span className="text-xl font-semibold tabular-nums">{stopPips.toFixed(1)} pips</span>
                  <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                    Stop price: {formatPrice(pair, stopPrice)}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <label className="space-y-1">
                    <span className="text-[var(--text-muted)]">Balance ($)</span>
                    <input
                      type="number"
                      value={balance}
                      onChange={(e) => setBalance(Number(e.target.value))}
                      className="w-full rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--bg)] px-2.5 py-1.5 font-mono tabular-nums"
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="text-[var(--text-muted)]">Risk (%)</span>
                    <input
                      type="number"
                      step="0.25"
                      value={riskPct}
                      onChange={(e) => setRiskPct(Number(e.target.value))}
                      className="w-full rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--bg)] px-2.5 py-1.5 font-mono tabular-nums"
                    />
                  </label>
                </div>
                <div className="flex items-center justify-between border-t border-[var(--border)] pt-2.5 text-sm">
                  <span className="text-[var(--text-muted)]">
                    Size (${riskDollars.toFixed(0)} risk · ${pipValuePerLot.toFixed(2)}/pip)
                  </span>
                  <span className="font-mono font-semibold tabular-nums">{lots.toFixed(2)} lots</span>
                </div>
                <p className="text-xs text-[var(--text-muted)]">
                  {sizePct < 95
                    ? `Size reduced to ${sizePct.toFixed(0)}% of normal because the range is wider than usual.`
                    : `Size at ${sizePct.toFixed(0)}% of normal for this hour.`}
                </p>
              </>
            )}
          </Card>

          {/* W3: One-sided Level Checker */}
          <Card className="p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[var(--text-muted)] flex items-center gap-1">
                One-sided level checker
                <InfoTip text="Probability of price reaching this single price level (upward if above price, downward if below)." />
              </span>
            </div>
            <input
              id="level-checker-input"
              type="number"
              step={pair.includes("JPY") ? "0.01" : "0.0001"}
              value={levelInput}
              onChange={(e) => setLevelInput(e.target.value)}
              placeholder={pf ? `e.g. ${formatPrice(pair, pf.mid + pathUpPips * pip)}` : "Enter price"}
              className="w-full rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--bg)] px-3 py-1.5 font-mono text-sm tabular-nums"
            />
            {pf && !pf.touch_reliable && (
              <p className="text-xs text-[var(--warn)]">
                Level probabilities hidden during news windows (higher calibration uncertainty).
              </p>
            )}
            {pf && pf.touch_reliable && touchProb != null && distPips != null && (
              <div className="flex items-center justify-between text-xs pt-1">
                <span className="text-[var(--text-muted)]">
                  Chance to reach {formatPrice(pair, customLevel!)} ({touchSide === "up" ? "above" : "below"}, {distPips.toFixed(1)} pips)
                </span>
                <span className="font-mono text-sm font-semibold tabular-nums text-[var(--accent-text,var(--accent))]">
                  {(touchProb * 100).toFixed(1)}%
                </span>
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
