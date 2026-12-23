import type { PairForecast, TouchProb } from "./types";
import { pipSize } from "./utils";

export function computeSafeStop(
  mid: number,
  pair: string,
  pathUpPips: number,
  pathDnPips: number,
  side: "long" | "short"
): { stopPips: number; stopPrice: number } {
  const pip = pipSize(pair);
  const stopPips = side === "long" ? pathDnPips : pathUpPips;
  const stopPrice = side === "long" ? mid - stopPips * pip : mid + stopPips * pip;
  return { stopPips, stopPrice };
}

export function computePositionSize(
  balance: number,
  riskPct: number,
  stopPips: number,
  pipValueUsdPerLot: number
): { riskDollars: number; lots: number } {
  const riskDollars = (balance * riskPct) / 100;
  const lots =
    stopPips > 0 && pipValueUsdPerLot > 0
      ? riskDollars / (stopPips * pipValueUsdPerLot)
      : 0;
  return { riskDollars, lots };
}

export function interpolateOneSidedTouchProb(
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

export function evaluateLevelTouch(
  pf: Pick<PairForecast, "pair" | "mid" | "expected_move_pips" | "touch_probs" | "touch_reliable">,
  levelPrice: number | null
): {
  valid: boolean;
  side: "up" | "dn";
  distPips: number | null;
  prob: number | null;
} {
  if (levelPrice == null || !Number.isFinite(levelPrice) || levelPrice <= 0) {
    return { valid: false, side: "up", distPips: null, prob: null };
  }
  const pip = pipSize(pf.pair);
  const side: "up" | "dn" = levelPrice >= pf.mid ? "up" : "dn";
  const distPips = Math.abs(levelPrice - pf.mid) / pip;
  if (!pf.touch_reliable) {
    return { valid: true, side, distPips, prob: null };
  }
  const kTarget = distPips / Math.max(pf.expected_move_pips, 0.1);
  const prob = interpolateOneSidedTouchProb(pf.touch_probs, kTarget, side);
  return { valid: true, side, distPips, prob };
}

export interface AlertRules {
  newsIn15m: boolean;
  calmToBusy: boolean;
  costTooHigh: boolean;
  liveDrift: boolean;
}

export interface FiredAlert {
  id: string;
  title: string;
  body: string;
}

export function evaluateAlertTriggers(
  pairs: PairForecast[],
  prevActivity: Record<string, string>,
  rules: AlertRules,
  driftCount = 0
): FiredAlert[] {
  const out: FiredAlert[] = [];
  for (const p of pairs) {
    if (rules.newsIn15m && p.news?.event && p.news.minutes_to != null && p.news.minutes_to >= 0 && p.news.minutes_to <= 15) {
      out.push({
        id: `news-${p.pair}-${p.news.event}`,
        title: `${p.pair}: ${p.news.currency} ${p.news.event} in ${p.news.minutes_to}m`,
        body: "Expect wider swings; check the noise-level stop and lot size.",
      });
    }
    if (rules.calmToBusy && prevActivity[p.pair] === "Calm" && p.activity === "Busy") {
      out.push({
        id: `busy-${p.pair}`,
        title: `${p.pair}: Activity shifted Calm → Busy`,
        body: "Volatility expanded; check updated path range.",
      });
    }
    if (rules.costTooHigh && p.cost_share >= 0.25) {
      out.push({
        id: `cost-${p.pair}`,
        title: `${p.pair}: Trading cost high (${Math.round(p.cost_share * 100)}% of move)`,
        body: "Spread eats a large share of expected movement.",
      });
    }
  }
  if (rules.liveDrift && driftCount > 0) {
    out.push({
      id: "drift-alert",
      title: "Live calibration drift detected",
      body: `${driftCount} session bucket(s) left the 87%–93% target range.`,
    });
  }
  return out;
}
