import { describe, it, expect } from "vitest";
import {
  computePositionSize,
  computeSafeStop,
  evaluateAlertTriggers,
  evaluateLevelTouch,
} from "../../src/lib/math";
import type { PairForecast } from "../../src/lib/types";

const BASE_PAIR: PairForecast = {
  pair: "EURUSD",
  mid: 1.085,
  horizon_min: 60,
  expected_move_pips: 10.0,
  range90_pips: 15.0,
  range90_path_up_pips: 18.0,
  range90_path_dn_pips: 16.0,
  range99_path_up_pips: 30.0,
  range99_path_dn_pips: 28.0,
  range99_pips: 27.0,
  atr_range_pips: 14.0,
  pip_value_usd_per_lot: 10.0,
  size_pct_of_normal: 100.0,
  activity: "Normal",
  session: "london",
  spread_pips: 0.5,
  cost_share: 0.05,
  news: { in_window: false, event: null, currency: null, time_utc: null, minutes_to: null },
  touch_probs: [
    { k: 0.5, p_up: 0.56, p_dn: 0.54, p_either: 0.94 },
    { k: 1.0, p_up: 0.26, p_dn: 0.24, p_either: 0.5 },
    { k: 1.5, p_up: 0.1, p_dn: 0.09, p_either: 0.19 },
  ],
  touch_reliable: true,
  band_5m_ok: true,
};

describe("trading math (stop, size, level, alerts)", () => {
  it("computes side-aware safe stop using path bounds", () => {
    const longStop = computeSafeStop(1.085, "EURUSD", 18.0, 16.0, "long");
    expect(longStop.stopPips).toBe(16.0);
    expect(longStop.stopPrice).toBeCloseTo(1.085 - 0.0016, 5);

    const shortStop = computeSafeStop(1.085, "EURUSD", 18.0, 16.0, "short");
    expect(shortStop.stopPips).toBe(18.0);
    expect(shortStop.stopPrice).toBeCloseTo(1.085 + 0.0018, 5);
  });

  it("computes exact position size across USD and non-USD quoted pairs", () => {
    // EURUSD: $100 risk / (16 pips * $10/pip) = 0.625 lots
    const eu = computePositionSize(10000, 1.0, 16.0, 10.0);
    expect(eu.riskDollars).toBe(100);
    expect(eu.lots).toBeCloseTo(0.625, 4);

    // USDJPY @ 150.00 -> pip value = 1000/150 = $6.6667/pip -> $100 / (20 * 6.6667) = 0.75 lots
    const uj = computePositionSize(10000, 1.0, 20.0, 1000 / 150);
    expect(uj.lots).toBeCloseTo(0.75, 4);

    // EURGBP with GBPUSD=1.25 -> pip value = $12.50/pip -> $100 / (10 * 12.50) = 0.80 lots
    const eg = computePositionSize(10000, 1.0, 10.0, 12.5);
    expect(eg.lots).toBeCloseTo(0.8, 4);
  });

  it("evaluates one-sided level touch probability and hides during unreliable news", () => {
    const up = evaluateLevelTouch(BASE_PAIR, 1.086); // +10 pips = k=1.0 up
    expect(up.valid).toBe(true);
    expect(up.side).toBe("up");
    expect(up.distPips).toBeCloseTo(10.0, 4);
    expect(up.prob).toBeCloseTo(0.26, 4);

    const dn = evaluateLevelTouch(BASE_PAIR, 1.084); // -10 pips = k=1.0 dn
    expect(dn.side).toBe("dn");
    expect(dn.prob).toBeCloseTo(0.24, 4);

    const hidden = evaluateLevelTouch({ ...BASE_PAIR, touch_reliable: false }, 1.086);
    expect(hidden.prob).toBeNull();
  });

  it("triggers C3 browser alerts for news<=15m, Calm->Busy, high cost, and live drift", () => {
    const noisyPair: PairForecast = {
      ...BASE_PAIR,
      pair: "USDJPY",
      activity: "Busy",
      cost_share: 0.28,
      news: { in_window: true, event: "US_CPI", currency: "USD", time_utc: "2026-12-23T13:30:00Z", minutes_to: 10 },
    };
    const fired = evaluateAlertTriggers(
      [noisyPair],
      { USDJPY: "Calm" },
      { newsIn15m: true, calmToBusy: true, costTooHigh: true, liveDrift: true },
      1
    );
    expect(fired.map((f) => f.id)).toEqual([
      "news-USDJPY-US_CPI",
      "busy-USDJPY",
      "cost-USDJPY",
      "drift-alert",
    ]);
  });
});
