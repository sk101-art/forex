"use client";

import { useEffect, useState } from "react";
import { Bell } from "lucide-react";
import { Card, Button, Badge } from "@/components/ui/primitives";

export default function AlertsPage() {
  const [news15, setNews15] = useState(true);
  const [calmBusy, setCalmBusy] = useState(true);
  const [highCost, setHighCost] = useState(false);
  const [perm, setPerm] = useState<string>("default");

  useEffect(() => {
    if (typeof Notification !== "undefined") {
      setPerm(Notification.permission);
    }
  }, []);

  const requestPerm = async () => {
    if (typeof Notification === "undefined") return;
    const res = await Notification.requestPermission();
    setPerm(res);
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Alerts</h1>
        <p className="text-sm text-[var(--text-muted)]">
          Opt-in browser alerts when market conditions change. Forecast notifications only — never trade signals.
        </p>
      </div>

      <Card className="flex items-center justify-between p-4">
        <div className="flex items-center gap-3">
          <Bell className="h-5 w-5 text-[var(--accent)]" />
          <div>
            <div className="text-sm font-medium">Browser notifications</div>
            <div className="text-xs text-[var(--text-muted)]">Status: {perm}</div>
          </div>
        </div>
        <Button size="sm" onClick={requestPerm} disabled={perm === "granted"}>
          {perm === "granted" ? "Enabled" : "Enable notifications"}
        </Button>
      </Card>

      <Card className="divide-y divide-[var(--border)]">
        <label className="flex items-center justify-between p-4 cursor-pointer">
          <div>
            <div className="text-sm font-medium">High-impact news in 15 minutes</div>
            <div className="text-xs text-[var(--text-muted)]">
              Warns before NFP, CPI, FOMC, ECB, BoE, BoJ, SNB, RBA, or AU Employment.
            </div>
          </div>
          <input type="checkbox" checked={news15} onChange={(e) => setNews15(e.target.checked)} className="h-4 w-4" />
        </label>

        <label className="flex items-center justify-between p-4 cursor-pointer">
          <div>
            <div className="text-sm font-medium">Activity shifts Calm → Busy</div>
            <div className="text-xs text-[var(--text-muted)]">
              Alerts when expected range jumps above the 67th percentile.
            </div>
          </div>
          <input type="checkbox" checked={calmBusy} onChange={(e) => setCalmBusy(e.target.checked)} className="h-4 w-4" />
        </label>

        <label className="flex items-center justify-between p-4 cursor-pointer">
          <div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-medium">Spread exceeds 25% of expected move</span>
              <Badge variant="neutral">Cost guard</Badge>
            </div>
            <div className="text-xs text-[var(--text-muted)]">
              Flags rollover or quiet hours where spread cost dominates.
            </div>
          </div>
          <input type="checkbox" checked={highCost} onChange={(e) => setHighCost(e.target.checked)} className="h-4 w-4" />
        </label>
      </Card>
    </div>
  );
}
