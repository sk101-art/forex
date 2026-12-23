"use client";

import { useEffect, useRef } from "react";
import {
  createChart,
  CandlestickSeries,
  LineSeries,
  LineStyle,
  type IChartApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { BarPoint } from "@/lib/types";
import { pipSize } from "@/lib/utils";
import { useUIStore } from "@/lib/store";

interface PairChartProps {
  pair: string;
  bars: BarPoint[];
  horizonMin: number;
  range90Pips: number;
  range99Pips: number;
  atrRangePips: number;
  compareAtr: boolean;
  customLevel?: number | null;
}

export function PairChart({
  pair,
  bars,
  horizonMin,
  range90Pips,
  range99Pips,
  atrRangePips,
  compareAtr,
  customLevel,
}: PairChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const theme = useUIStore((s) => s.theme);

  useEffect(() => {
    if (!containerRef.current || bars.length === 0) return;

    const isDark = theme === "dark";
    const chart = createChart(containerRef.current, {
      height: 440,
      layout: {
        background: { color: isDark ? "#12151A" : "#F7F8FA" },
        textColor: isDark ? "#8B93A1" : "#5B6472",
      },
      grid: {
        vertLines: { color: isDark ? "#1C212A" : "#E5E7EB" },
        horzLines: { color: isDark ? "#1C212A" : "#E5E7EB" },
      },
      rightPriceScale: {
        borderColor: isDark ? "#232830" : "#E5E7EB",
      },
      timeScale: {
        borderColor: isDark ? "#232830" : "#E5E7EB",
        timeVisible: true,
        secondsVisible: false,
      },
    });
    chartRef.current = chart;

    const pip = pipSize(pair);
    const digits = pair.includes("JPY") ? 3 : 5;

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: isDark ? "#9CA3AF" : "#4B5563",
      downColor: isDark ? "#4B5563" : "#9CA3AF",
      borderVisible: false,
      wickUpColor: isDark ? "#9CA3AF" : "#4B5563",
      wickDownColor: isDark ? "#4B5563" : "#9CA3AF",
      priceFormat: { type: "price", precision: digits, minMove: pip / 10 },
    });

    candleSeries.setData(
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

    const makeCone = (halfPips: number) =>
      Array.from({ length: steps + 1 }, (_, i) => {
        const frac = Math.sqrt(i / steps);
        return {
          time: (t0 + Math.round(i * dtStep)) as UTCTimestamp,
          up: last.c + halfPips * pip * frac,
          dn: last.c - halfPips * pip * frac,
        };
      });

    const cone90 = makeCone(range90Pips);
    const up90 = chart.addSeries(LineSeries, {
      color: "#4C8DFF",
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "90% upper",
    });
    const dn90 = chart.addSeries(LineSeries, {
      color: "#4C8DFF",
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "90% lower",
    });
    up90.setData(cone90.map((p) => ({ time: p.time, value: p.up })));
    dn90.setData(cone90.map((p) => ({ time: p.time, value: p.dn })));

    const cone99 = makeCone(range99Pips);
    const up99 = chart.addSeries(LineSeries, {
      color: "rgba(76, 141, 255, 0.45)",
      lineWidth: 1,
      lineStyle: LineStyle.Dotted,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    const dn99 = chart.addSeries(LineSeries, {
      color: "rgba(76, 141, 255, 0.45)",
      lineWidth: 1,
      lineStyle: LineStyle.Dotted,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    up99.setData(cone99.map((p) => ({ time: p.time, value: p.up })));
    dn99.setData(cone99.map((p) => ({ time: p.time, value: p.dn })));

    if (compareAtr) {
      const coneAtr = makeCone(atrRangePips);
      const upAtr = chart.addSeries(LineSeries, {
        color: isDark ? "#8B93A1" : "#5B6472",
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        priceLineVisible: false,
        lastValueVisible: false,
        title: "ATR",
      });
      const dnAtr = chart.addSeries(LineSeries, {
        color: isDark ? "#8B93A1" : "#5B6472",
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      upAtr.setData(coneAtr.map((p) => ({ time: p.time, value: p.up })));
      dnAtr.setData(coneAtr.map((p) => ({ time: p.time, value: p.dn })));
    }

    if (customLevel && Number.isFinite(customLevel)) {
      candleSeries.createPriceLine({
        price: customLevel,
        color: "#F5A524",
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: "Level",
      });
    }

    chart.timeScale().fitContent();

    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        chart.applyOptions({ width: entry.contentRect.width });
      }
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      chart.remove();
    };
  }, [pair, bars, horizonMin, range90Pips, range99Pips, atrRangePips, compareAtr, customLevel, theme]);

  return (
    <div
      ref={containerRef}
      className="w-full overflow-hidden rounded-[10px] border border-[var(--border)]"
      role="img"
      aria-label={`${pair} likely within ±${range90Pips.toFixed(1)} pips over the next ${horizonMin} minutes`}
    />
  );
}
