"use client";

import { useEffect, useRef, useState } from "react";
import {
  createChart,
  CandlestickSeries,
  BaselineSeries,
  LineSeries,
  LineStyle,
  type IChartApi,
  type IPriceLine,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { BarPoint, NewsInfo } from "@/lib/types";
import { formatPrice, formatTime, pipSize } from "@/lib/utils";
import { useUIStore } from "@/lib/store";

interface PairChartProps {
  pair: string;
  bars: BarPoint[];
  horizonMin: number;
  range90PathUpPips: number;
  range90PathDnPips: number;
  range99PathUpPips: number;
  range99PathDnPips: number;
  atrRangePips: number;
  compareAtr: boolean;
  customLevel?: number | null;
  levelProbPct?: number | null;
  news?: NewsInfo | null;
}

function readTokens() {
  const cs = getComputedStyle(document.documentElement);
  const get = (k: string, fb: string) => cs.getPropertyValue(k).trim() || fb;
  return {
    bg: get("--panel", "#12151A"),
    textMuted: get("--text-muted", "#8B93A1"),
    border: get("--border", "#232830"),
    accent: get("--accent", "#4C8DFF"),
    bandFill: get("--band-ours", "rgba(76, 141, 255, 0.18)"),
    bandFade: get("--band-ours-fade", "rgba(76, 141, 255, 0.04)"),
    bandAtr: get("--band-atr", "#8B93A1"),
    hairline99: get("--hairline-99", "rgba(76, 141, 255, 0.45)"),
    candleUp: get("--candle-up", "#9AA4B2"),
    candleDn: get("--candle-dn", "#525B68"),
    warn: get("--warn", "#F5A524"),
  };
}

export function PairChart({
  pair,
  bars,
  horizonMin,
  range90PathUpPips,
  range90PathDnPips,
  range99PathUpPips,
  range99PathDnPips,
  atrRangePips,
  compareAtr,
  customLevel,
  levelProbPct,
  news,
}: PairChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const fillUpRef = useRef<ISeriesApi<"Baseline"> | null>(null);
  const fillDnRef = useRef<ISeriesApi<"Baseline"> | null>(null);
  const line99UpRef = useRef<ISeriesApi<"Line"> | null>(null);
  const line99DnRef = useRef<ISeriesApi<"Line"> | null>(null);
  const atrUpRef = useRef<ISeriesApi<"Line"> | null>(null);
  const atrDnRef = useRef<ISeriesApi<"Line"> | null>(null);
  const levelLineRef = useRef<IPriceLine | null>(null);
  const lastPairRef = useRef<string>("");

  const theme = useUIStore((s) => s.theme);
  const useLocalTime = useUIStore((s) => s.useLocalTime);

  const [crosshair, setCrosshair] = useState<{
    t: number;
    o: number;
    h: number;
    l: number;
    c: number;
  } | null>(null);

  // W7: Create chart & series ONCE on mount
  useEffect(() => {
    if (!containerRef.current) return;
    const tok = readTokens();

    const chart = createChart(containerRef.current, {
      height: 440,
      layout: {
        background: { color: tok.bg },
        textColor: tok.textMuted,
      },
      grid: {
        vertLines: { color: tok.border },
        horzLines: { color: tok.border },
      },
      rightPriceScale: { borderColor: tok.border },
      timeScale: { borderColor: tok.border, timeVisible: true, secondsVisible: false },
    });

    const candles = chart.addSeries(CandlestickSeries, {
      upColor: tok.candleUp,
      downColor: tok.candleDn,
      borderVisible: false,
      wickUpColor: tok.candleUp,
      wickDownColor: tok.candleDn,
    });

    // W9: Filled path cone using BaselineSeries around mid
    const fillUp = chart.addSeries(BaselineSeries, {
      topLineColor: tok.accent,
      lineWidth: 2,
      topFillColor1: tok.bandFill,
      topFillColor2: tok.bandFade,
      bottomLineColor: "transparent",
      bottomFillColor1: "transparent",
      bottomFillColor2: "transparent",
      priceLineVisible: false,
      lastValueVisible: false,
    });
    const fillDn = chart.addSeries(BaselineSeries, {
      topLineColor: "transparent",
      topFillColor1: "transparent",
      topFillColor2: "transparent",
      bottomLineColor: tok.accent,
      lineWidth: 2,
      bottomFillColor1: tok.bandFade,
      bottomFillColor2: tok.bandFill,
      priceLineVisible: false,
      lastValueVisible: false,
    });

    const l99Up = chart.addSeries(LineSeries, {
      color: tok.hairline99,
      lineWidth: 1,
      lineStyle: LineStyle.Dotted,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    const l99Dn = chart.addSeries(LineSeries, {
      color: tok.hairline99,
      lineWidth: 1,
      lineStyle: LineStyle.Dotted,
      priceLineVisible: false,
      lastValueVisible: false,
    });

    const aUp = chart.addSeries(LineSeries, {
      color: tok.bandAtr,
      lineWidth: 1,
      lineStyle: LineStyle.Dashed,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    const aDn = chart.addSeries(LineSeries, {
      color: tok.bandAtr,
      lineWidth: 1,
      lineStyle: LineStyle.Dashed,
      priceLineVisible: false,
      lastValueVisible: false,
    });

    chartRef.current = chart;
    candleRef.current = candles;
    fillUpRef.current = fillUp;
    fillDnRef.current = fillDn;
    line99UpRef.current = l99Up;
    line99DnRef.current = l99Dn;
    atrUpRef.current = aUp;
    atrDnRef.current = aDn;

    chart.subscribeCrosshairMove((param) => {
      if (!param.time || !param.seriesData) {
        setCrosshair(null);
        return;
      }
      const d = param.seriesData.get(candles) as
        | { open: number; high: number; low: number; close: number }
        | undefined;
      if (d && typeof param.time === "number") {
        setCrosshair({ t: param.time, o: d.open, h: d.high, l: d.low, c: d.close });
      }
    });

    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        chart.applyOptions({ width: entry.contentRect.width });
      }
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, []);

  // W8: Update CSS-token colors in place when theme changes (no chart recreation)
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    const tok = readTokens();
    chart.applyOptions({
      layout: { background: { color: tok.bg }, textColor: tok.textMuted },
      grid: { vertLines: { color: tok.border }, horzLines: { color: tok.border } },
      rightPriceScale: { borderColor: tok.border },
      timeScale: { borderColor: tok.border },
    });
    candleRef.current?.applyOptions({
      upColor: tok.candleUp,
      downColor: tok.candleDn,
      wickUpColor: tok.candleUp,
      wickDownColor: tok.candleDn,
    });
    fillUpRef.current?.applyOptions({
      topLineColor: tok.accent,
      topFillColor1: tok.bandFill,
      topFillColor2: tok.bandFade,
    });
    fillDnRef.current?.applyOptions({
      bottomLineColor: tok.accent,
      bottomFillColor1: tok.bandFade,
      bottomFillColor2: tok.bandFill,
    });
    line99UpRef.current?.applyOptions({ color: tok.hairline99 });
    line99DnRef.current?.applyOptions({ color: tok.hairline99 });
    atrUpRef.current?.applyOptions({ color: tok.bandAtr });
    atrDnRef.current?.applyOptions({ color: tok.bandAtr });
  }, [theme]);

  // W7: Update series data in place without resetting zoom/scroll (fitContent only on pair switch)
  useEffect(() => {
    const chart = chartRef.current;
    const candles = candleRef.current;
    if (!chart || !candles || bars.length === 0) return;

    const pip = pipSize(pair);
    const digits = pair.includes("JPY") ? 3 : 5;
    candles.applyOptions({
      priceFormat: { type: "price", precision: digits, minMove: pip / 10 },
    });
    candles.setData(
      bars.map((b) => ({
        time: b.t as UTCTimestamp,
        open: b.o,
        high: b.h,
        low: b.l,
        close: b.c,
      }))
    );

    const last = bars[bars.length - 1];
    const t0 = last.t as UTCTimestamp;
    const steps = Math.max(2, Math.round(horizonMin / 5));
    const dtStep = (horizonMin * 60) / steps;

    const makeCone = (upPips: number, dnPips: number) =>
      Array.from({ length: steps + 1 }, (_, i) => {
        const frac = Math.sqrt(i / steps);
        return {
          time: (t0 + Math.round(i * dtStep)) as UTCTimestamp,
          up: last.c + upPips * pip * frac,
          dn: last.c - dnPips * pip * frac,
        };
      });

    const c90 = makeCone(range90PathUpPips, range90PathDnPips);
    const c99 = makeCone(range99PathUpPips, range99PathDnPips);
    const cAtr = makeCone(atrRangePips, atrRangePips);

    fillUpRef.current?.applyOptions({ baseValue: { type: "price", price: last.c } });
    fillDnRef.current?.applyOptions({ baseValue: { type: "price", price: last.c } });
    fillUpRef.current?.setData(c90.map((p) => ({ time: p.time, value: p.up })));
    fillDnRef.current?.setData(c90.map((p) => ({ time: p.time, value: p.dn })));

    line99UpRef.current?.setData(c99.map((p) => ({ time: p.time, value: p.up })));
    line99DnRef.current?.setData(c99.map((p) => ({ time: p.time, value: p.dn })));

    if (compareAtr) {
      atrUpRef.current?.setData(cAtr.map((p) => ({ time: p.time, value: p.up })));
      atrDnRef.current?.setData(cAtr.map((p) => ({ time: p.time, value: p.dn })));
    } else {
      atrUpRef.current?.setData([]);
      atrDnRef.current?.setData([]);
    }

    if (levelLineRef.current) {
      candles.removePriceLine(levelLineRef.current);
      levelLineRef.current = null;
    }
    if (customLevel && Number.isFinite(customLevel)) {
      const tok = readTokens();
      levelLineRef.current = candles.createPriceLine({
        price: customLevel,
        color: tok.warn,
        lineWidth: 1,
        lineStyle: LineStyle.Solid,
        axisLabelVisible: true,
        title: levelProbPct != null ? `Level (${levelProbPct.toFixed(0)}%)` : "Level",
      });
    }

    if (lastPairRef.current !== pair) {
      chart.timeScale().fitContent();
      lastPairRef.current = pair;
    }
  }, [
    pair,
    bars,
    horizonMin,
    range90PathUpPips,
    range90PathDnPips,
    range99PathUpPips,
    range99PathDnPips,
    atrRangePips,
    compareAtr,
    customLevel,
    levelProbPct,
  ]);

  const lastBar = bars[bars.length - 1];
  const pip = pipSize(pair);

  return (
    <div className="relative w-full">
      {/* D3: Floating crosshair legend & news marker */}
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--text-muted)]">
        <div className="flex flex-wrap items-center gap-3 tabular-nums">
          {crosshair ? (
            <>
              <span>{formatTime(crosshair.t, useLocalTime)}</span>
              <span>O {formatPrice(pair, crosshair.o)}</span>
              <span>H {formatPrice(pair, crosshair.h)}</span>
              <span>L {formatPrice(pair, crosshair.l)}</span>
              <span className="text-[var(--text)] font-medium">C {formatPrice(pair, crosshair.c)}</span>
              {lastBar && (
                <span>
                  Band dist: +{((lastBar.c + range90PathUpPips * pip - crosshair.c) / pip).toFixed(1)} / −
                  {((crosshair.c - (lastBar.c - range90PathDnPips * pip)) / pip).toFixed(1)} pips
                </span>
              )}
            </>
          ) : (
            <span>Hover chart for OHLC &amp; band distance</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <span className="rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--elev-2)] px-2 py-0.5 text-[11px] font-medium text-[var(--text-muted)]">
            Cone: illustrative √t shape
          </span>
          {news?.event && (
          <span
            className={`rounded-[var(--radius-sm)] border px-2 py-0.5 text-[11px] font-medium ${
              news.in_window
                ? "border-[var(--warn)]/40 bg-[var(--warn)]/12 text-[var(--warn)]"
                : "border-[var(--border)] bg-[var(--elev-2)] text-[var(--text-muted)]"
            }`}
          >
            {news.currency} {news.event} {news.minutes_to != null ? `(in ${news.minutes_to}m)` : ""}
          </span>
        )}
        </div>
      </div>

      <div
        ref={containerRef}
        className="w-full overflow-hidden rounded-[var(--radius-md)] border border-[var(--border)]"
        aria-label={`${pair} candlestick chart with 90% stay-within range`}
      />
    </div>
  );
}
