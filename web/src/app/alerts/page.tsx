"use client";

import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bell, CheckCircle2 } from "lucide-react";
import { Card, Button, Badge } from "@/components/ui/primitives";
import { useUIStore } from "@/lib/store";
import { fetchForecastLatest, fetchTrackRecord } from "@/lib/api";
import { evaluateAlertTriggers } from "@/lib/math";

export default function AlertsPage() {
  const { horizon, alertRules, setAlertRule } = useUIStore();
  const [perm, setPerm] = useState<string>("default");
  const prevActivityRef = useRef<Record<string, string>>({});

  useEffect(() => {
    if (typeof Notification !== "undefined") {
      setPerm(Notification.permission);
    }
  }, []);

  const { data: fc } = useQuery({
    queryKey: ["forecast-latest", horizon],
    queryFn: () => fetchForecastLatest(horizon),
    refetchInterval: 60_000,
  });

  const { data: tr } = useQuery({
    queryKey: ["track-record"],
    queryFn: fetchTrackRecord,
  });

  const fired = fc
    ? evaluateAlertTriggers(
        fc.pairs,
        prevActivityRef.current,
        alertRules,
        tr?.drift_alerts?.length ?? 0
      )
    : [];

  useEffect(() => {
    if (!fc) return;
    if (perm === "granted" && typeof Notification !== "undefined") {
      for (const a of fired) {
        new Notification(a.title, { body: a.body });
      }
    }
    const nextMap: Record<string, string> = {};
    for (const p of fc.pairs) nextMap[p.pair] = p.activity;
    prevActivityRef.current = nextMap;
  }, [fc, fired, perm]);

  const requestPerm = async () => {
    if (typeof Notification === "undefined") return;
    const res = await Notification.requestPermission();
    setPerm(res);
  };

  const sendTestAlert = () => {
    if (typeof Notification !== "undefined" && Notification.permission === "granted") {
      new Notification("FX Move Forecast — Test Alert", {
        body: "Browser notifications are active for news, activity shifts, cost guards, and drift.",
      });
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Alerts</h1>
        <p className="text-sm text-[var(--text-muted)]">
          Opt-in browser alerts when market conditions change. Forecast notifications only — never trade signals.
        </p>
      </div>

      <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex items-center gap-3">
          <Bell className="h-5 w-5 text-[var(--accent-text,var(--accent))]" />
          <div>
            <div className="text-sm font-medium">Browser notifications</div>
            <div className="text-xs text-[var(--text-muted)]">Permission: {perm}</div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {perm === "granted" && (
            <Button size="sm" variant="secondary" onClick={sendTestAlert}>
              Send test
            </Button>
          )}
          <Button size="sm" onClick={requestPerm} disabled={perm === "granted"}>
            {perm === "granted" ? "Enabled" : "Enable notifications"}
          </Button>
        </div>
      </Card>

      <Card className="divide-y divide-[var(--border)]">
        <label className="flex items-center justify-between p-4 cursor-pointer">
          <div>
            <div className="text-sm font-medium">High-impact news in 15 minutes</div>
            <div className="text-xs text-[var(--text-muted)]">
              Warns before NFP, CPI, FOMC, ECB, BoE, BoJ, SNB, RBA, or AU Employment.
            </div>
          </div>
          <input
            type="checkbox"
            checked={alertRules.newsIn15m}
            onChange={(e) => setAlertRule("newsIn15m", e.target.checked)}
            className="h-4 w-4"
          />
        </label>

        <label className="flex items-center justify-between p-4 cursor-pointer">
          <div>
            <div className="text-sm font-medium">Activity shifts Calm → Busy</div>
            <div className="text-xs text-[var(--text-muted)]">
              Alerts when expected range jumps above the 67th percentile.
            </div>
          </div>
          <input
            type="checkbox"
            checked={alertRules.calmToBusy}
            onChange={(e) => setAlertRule("calmToBusy", e.target.checked)}
            className="h-4 w-4"
          />
        </label>

        <label className="flex items-center justify-between p-4 cursor-pointer">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium">Spread exceeds 25% of expected move</span>
              <Badge variant="neutral">Cost guard</Badge>
            </div>
            <div className="text-xs text-[var(--text-muted)]">
              Flags rollover or quiet hours where spread cost dominates.
            </div>
          </div>
          <input
            type="checkbox"
            checked={alertRules.costTooHigh}
            onChange={(e) => setAlertRule("costTooHigh", e.target.checked)}
            className="h-4 w-4"
          />
        </label>

        <label className="flex items-center justify-between p-4 cursor-pointer">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium">Live hit-rate drift (outside 87%–93%)</span>
              <Badge variant="neutral">Monitor</Badge>
            </div>
            <div className="text-xs text-[var(--text-muted)]">
              Alerts if any session bucket drifts outside the 87%–93% calibration band.
            </div>
          </div>
          <input
            type="checkbox"
            checked={alertRules.liveDrift}
            onChange={(e) => setAlertRule("liveDrift", e.target.checked)}
            className="h-4 w-4"
          />
        </label>
      </Card>

      <Card className="p-4 space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-medium">Active conditions right now</h2>
          <Badge variant={fired.length ? "warn" : "ok"}>
            {fired.length ? `${fired.length} triggered` : "All clear"}
          </Badge>
        </div>
        {fired.length === 0 ? (
          <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
            <CheckCircle2 className="h-4 w-4 text-[var(--ok)]" />
            <span>No alert rules triggered on the current snapshot.</span>
          </div>
        ) : (
          <ul className="space-y-1.5 text-xs">
            {fired.map((a) => (
              <li key={a.id} className="rounded-[var(--radius-sm)] border border-[var(--warn)]/40 bg-[var(--warn)]/10 px-3 py-2">
                <strong className="text-[var(--text)]">{a.title}</strong> —{" "}
                <span className="text-[var(--text-muted)]">{a.body}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
