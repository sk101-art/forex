"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchStaticStats } from "@/lib/api";
import { Card, Skeleton } from "@/components/ui/primitives";
import { useUIStore } from "@/lib/store";

const PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"];
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sun"];
const DOW_MAP: Record<string, number> = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sun: 6 };

export default function BestTimePage() {
  const { selectedPair, setSelectedPair, useLocalTime } = useUIStore();
  const [pair, setPair] = useState(selectedPair);

  const { data, isLoading } = useQuery({
    queryKey: ["static-stats"],
    queryFn: fetchStaticStats,
  });

  const rows = (data?.best_time_heatmap ?? []).filter((r) => r.pair === pair);
  const tzOffsetHours = useLocalTime ? -new Date().getTimezoneOffset() / 60 : 0;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Best time to trade</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Expected 1-hour move divided by trailing 15-minute spread. Higher means trading costs eat less of the move.
          </p>
        </div>

        <div className="flex gap-1 rounded-[8px] border border-[var(--border)] bg-[var(--panel)] p-1">
          {PAIRS.map((p) => (
            <button
              key={p}
              onClick={() => {
                setPair(p);
                setSelectedPair(p);
              }}
              className={`rounded-[6px] px-2.5 py-1 font-mono text-xs cursor-pointer ${
                pair === p
                  ? "bg-[var(--accent)] text-white"
                  : "text-[var(--text-muted)] hover:text-[var(--text)]"
              }`}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      <Card className="overflow-x-auto p-4">
        {isLoading ? (
          <Skeleton className="h-64 w-full" />
        ) : (
          <table className="w-full border-collapse text-center font-mono text-[11px] tabular-nums">
            <thead>
              <tr className="text-[var(--text-muted)]">
                <th className="p-1.5 text-left">Day</th>
                {Array.from({ length: 24 }, (_, h) => {
                  const disp = ((h + Math.round(tzOffsetHours)) % 24 + 24) % 24;
                  return (
                    <th key={h} className="p-1">
                      {String(disp).padStart(2, "0")}
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {DAYS.map((day) => (
                <tr key={day}>
                  <td className="p-1.5 text-left font-sans text-xs font-medium text-[var(--text)]">
                    {day}
                  </td>
                  {Array.from({ length: 24 }, (_, h) => {
                    const cell = rows.find(
                      (r) => r.dow_num === DOW_MAP[day] && r.utc_hour === h
                    );
                    if (!cell) {
                      return (
                        <td key={h} className="p-1 text-[var(--text-muted)]/30">
                          —
                        </td>
                      );
                    }
                    const r = cell.move_to_spread;
                    const cls =
                      r >= 16
                        ? "bg-[var(--ok)]/30 text-[var(--ok)] font-semibold"
                        : r >= 10
                        ? "bg-[var(--accent)]/20 text-[var(--text)]"
                        : r >= 4
                        ? "bg-[var(--panel-raised)] text-[var(--text-muted)]"
                        : "bg-[var(--bad)]/25 text-[var(--bad)]";
                    const interp =
                      r >= 16
                        ? "Favorable: move is 16x+ the spread"
                        : r >= 4
                        ? "Normal trading cost"
                        : "Expensive: spread eats much of the move";
                    return (
                      <td
                        key={h}
                        title={`${day} ${String(h).padStart(2, "0")}:00 UTC · ${r.toFixed(1)}× spread (move ${cell.expected_move_pips.toFixed(1)}p / spread ${cell.recent_spread_pips.toFixed(2)}p) — ${interp}`}
                        className={`rounded border border-[var(--bg)] p-1.5 ${cls}`}
                      >
                        {r.toFixed(0)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
