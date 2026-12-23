"use client";

import { use, useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Check, Copy, AlertTriangle, Info } from "lucide-react";
import { useUIStore } from "@/lib/store";
import { fetchBars, fetchForecastLatest } from "@/lib/api";
import { PairChart } from "@/components/pair-chart";
import { Card, Badge, Button, ActivityBadge, CostChip, Skeleton } from "@/components/ui/primitives";
import { formatPrice, pipSize } from "@/lib/utils";
import type { TouchProb } from "@/lib/types";

function interpolateTouchProb(probs: TouchProb[], kTarget: number): number {
  if (!probs.length) return 0;
  const sorted = [...probs].sort((a, b) => a.k - b.k);
  if (kTarget <= sorted[0].k) return sorted[0].p;
  if (kTarget >= sorted[sorted.length - 1].k) return sorted[sorted.length - 1].p;
  for (let i = 0; i < sorted.length - 1; i++) {
    const a = sorted[i];
    const b = sorted[i + 1];
    if (kTarget >= a.k && kTarget <= b.k) {
      const t = (kTarget - a.k) / (b.k - a.k);
      return a.p + t * (b.p - a.p);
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

  const [mounted, setMounted] = useState(false);
  const [copied, setCopied] = useState(false);
  const [levelInput, setLevelInput] = useState("");
  const levelRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setMounted(true);
    setSelectedPair(pair);
  }, [pair, setSelectedPair]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === "1") setHorizon(5);
      else if (e.key === "2") setHorizon(15);
      else if (e.key === "3") setHorizon(60);
      else if (e.key.toLowerCase() === "c") toggleCompareAtr();
      else if (e.key.toLowerCase() === "l") {
        e.preventDefault();
        levelRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [setHorizon, toggleCompareAtr]);

  const effectiveHorizon = horizon;
  const { data: forecastData, isLoading: fLoading } = useQuery({
    queryKey: ["forecast-latest", effectiveHorizon],
    queryFn: () => fetchForecastLatest(effectiveHorizon),
  });

  const tf = effectiveHorizon === 15 ? "15m" : "5m";
  const { data: bars, isLoading: bLoading } = useQuery({
    queryKey: ["bars", pair, tf],
    queryFn: () => fetchBars(pair, tf),
  });

  const pf = forecastData?.pairs.find((x) => x.pair === pair);
  const horizonText = effectiveHorizon === 60 ? "next hour" : `next ${effectiveHorizon} minutes`;

  // Position size calculation (assuming ~$10/pip per standard lot on XXXUSD, approx for display)
  const pipValuePerLot = pair.endsWith("USD") ? 10 : 9.2;
  const riskDollars = (balance * riskPct) / 100;
  const stopPips = pf?.range90_pips ?? 10;
  const lots = riskDollars / (stopPips * pipValuePerLot);
  const sizeRatio = pf && pf.atr_range_pips > 0 ? pf.atr_range_pips / pf.range90_pips : 1;

  // Level checker
  const customLevel = levelInput ? Number(levelInput) : null;
  const distPips =
    pf && customLevel && Number.isFinite(customLevel)
      ? Math.abs(customLevel - pf.mid) / pipSize(pair)
      : null;
  const kLevel = distPips !== null && pf ? distPips / Math.max(pf.expected_move_pips, 0.1) : null;
  const touchProb = pf && kLevel !== null ? interpolateTouchProb(pf.touch_probs, kLevel) : null;

  const copyStop = () => {
    if (!pf) return;
    navigator.clipboard?.writeText(pf.range90_pips.toFixed(1));
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h1 className="font-mono text-2xl font-semibold">{pair}</h1>
          {mounted && pf && (
            <>
              <span className="font-mono text-lg text-[var(--text-muted)] tabular-nums">
                {formatPrice(pair, pf.mid)}
              </span>
              <ActivityBadge activity={pf.activity} />
              <CostChip costShare={pf.cost_share} session={pf.session} />
            </>
          )}
        </div>

        <div className="flex items-center gap-2">
          <Button variant={mounted && compareAtr ? "primary" : "secondary"} size="sm" onClick={toggleCompareAtr}>
            Compare with ATR (C)
          </Button>
        </div>
      </div>

      {mounted && pf && !pf.band_5m_ok && horizon === 5 && (
        <Card className="flex items-center gap-2 border-[var(--warn)]/50 px-3 py-2 text-xs text-[var(--warn)]">
          <Info className="h-4 w-4 shrink-0" />
          5-minute range too small vs spread on {pair}; consider switching to 15m or 60m.
        </Card>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-10">
        {/* Chart 70% */}
        <div className="lg:col-span-7 space-y-2">
          {!mounted || bLoading || fLoading || !bars || !pf ? (
            <Skeleton className="h-[440px] w-full" />
          ) : (
            <PairChart
              pair={pair}
              bars={bars}
              horizonMin={pf.horizon_min}
              range90Pips={pf.range90_pips}
              range99Pips={pf.range99_pips}
              atrRangePips={pf.atr_range_pips}
              compareAtr={compareAtr}
              customLevel={customLevel}
            />
          )}
          <div className="flex flex-wrap items-center justify-between text-xs text-[var(--text-muted)]">
            <span>Forecasts how much the price may move, not which way.</span>
            <span>Shortcuts: 1/2/3 horizon · C compare ATR · L check level</span>
          </div>
        </div>

        {/* Side panel 30% */}
        <div className="lg:col-span-3 space-y-3">
          {!mounted || fLoading || !pf ? (
            <Skeleton className="h-64 w-full" />
          ) : (
            <>
              <Card className="p-4">
                <div className="text-xs text-[var(--text-muted)]">
                  Likely within ({horizonText}, 9 in 10 times)
                </div>
                <div className="mt-1 font-mono text-3xl font-semibold tabular-nums">
                  ±{pf.range90_pips.toFixed(1)} pips
                </div>
                <div className="mt-2 flex flex-wrap gap-2 text-xs text-[var(--text-muted)] tabular-nums">
                  <span>99% outer: ±{pf.range99_pips.toFixed(1)}</span>
                  <span>·</span>
                  <span>ATR: ±{pf.atr_range_pips.toFixed(1)}</span>
                </div>
                <p className="sr-only">
                  {pair} likely within ±{pf.range90_pips.toFixed(1)} pips over the {horizonText}.
                </p>
              </Card>

              {/* Smart stop */}
              <Card className="p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-xs text-[var(--text-muted)]">Smart minimum stop</div>
                    <div className="mt-0.5 font-mono text-xl font-semibold tabular-nums">
                      {pf.range90_pips.toFixed(1)} pips
                    </div>
                  </div>
                  <Button size="sm" onClick={copyStop}>
                    {copied ? <Check className="h-3.5 w-3.5 text-[var(--ok)]" /> : <Copy className="h-3.5 w-3.5" />}
                    {copied ? "Copied" : "Copy"}
                  </Button>
                </div>
              </Card>

              {/* Position size */}
              <Card className="space-y-3 p-4">
                <div className="text-xs font-medium text-[var(--text-muted)]">Position size calculator</div>
                <div className="grid grid-cols-2 gap-2">
                  <label className="text-xs">
                    <span className="text-[var(--text-muted)]">Balance ($)</span>
                    <input
                      type="number"
                      value={balance}
                      onChange={(e) => setBalance(Number(e.target.value))}
                      className="mt-1 w-full rounded-[8px] border border-[var(--border)] bg-[var(--panel-raised)] px-2 py-1 font-mono text-sm tabular-nums"
                    />
                  </label>
                  <label className="text-xs">
                    <span className="text-[var(--text-muted)]">Risk (%)</span>
                    <input
                      type="number"
                      step="0.1"
                      value={riskPct}
                      onChange={(e) => setRiskPct(Number(e.target.value))}
                      className="mt-1 w-full rounded-[8px] border border-[var(--border)] bg-[var(--panel-raised)] px-2 py-1 font-mono text-sm tabular-nums"
                    />
                  </label>
                </div>
                <div className="flex items-baseline justify-between border-t border-[var(--border)] pt-2">
                  <div>
                    <div className="font-mono text-lg font-semibold tabular-nums">{lots.toFixed(2)} lots</div>
                    <div className="text-xs text-[var(--text-muted)] tabular-nums">
                      ${riskDollars.toFixed(0)} at risk
                    </div>
                  </div>
                  {pf.news?.in_window && (
                    <Badge variant="warn">
                      Size {sizeRatio.toFixed(2)}× (news)
                    </Badge>
                  )}
                </div>
              </Card>

              {/* Level checker */}
              <Card className="space-y-2 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[var(--text-muted)]">Level checker (L)</span>
                  {!pf.touch_reliable && <Badge variant="warn">Paused in news</Badge>}
                </div>
                {pf.touch_reliable ? (
                  <>
                    <input
                      ref={levelRef}
                      type="number"
                      step={pipSize(pair)}
                      placeholder={formatPrice(pair, pf.mid + pf.expected_move_pips * pipSize(pair))}
                      value={levelInput}
                      onChange={(e) => setLevelInput(e.target.value)}
                      className="w-full rounded-[8px] border border-[var(--border)] bg-[var(--panel-raised)] px-2.5 py-1.5 font-mono text-sm tabular-nums"
                    />
                    {touchProb !== null && distPips !== null && (
                      <p className="text-xs">
                        Chance price touches{" "}
                        <span className="font-mono font-medium">{levelInput}</span> ({distPips.toFixed(1)} pips away) in the {horizonText}:{" "}
                        <strong className="font-mono text-[var(--accent)]">
                          {Math.round(touchProb * 100)}%
                        </strong>
                      </p>
                    )}
                  </>
                ) : (
                  <p className="flex items-start gap-1.5 text-xs text-[var(--text-muted)]">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--warn)]" />
                    Touch probabilities are hidden during news windows (calibration error exceeds 3 pts at 60m).
                  </p>
                )}
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
