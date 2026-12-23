"use client";

import { Card, Badge, Button, Skeleton, ActivityBadge, CostChip, DataStatusBadge } from "@/components/ui/primitives";
import { useUIStore } from "@/lib/store";

const TOKENS = [
  { name: "--bg", hex: "#0B0D10 / #FFFFFF" },
  { name: "--panel", hex: "#12151A / #F7F8FA" },
  { name: "--panel-raised", hex: "#181C22 / #FFFFFF" },
  { name: "--border", hex: "#232830 / #E5E7EB" },
  { name: "--text", hex: "#E8EAED / #0F1115" },
  { name: "--text-muted", hex: "#8B93A1 / #5B6472" },
  { name: "--accent", hex: "#4C8DFF" },
  { name: "--ok", hex: "#2FBF71" },
  { name: "--warn", hex: "#F5A524" },
  { name: "--bad", hex: "#F04D4D" },
];

export default function KitchenSinkPage() {
  const { theme, toggleTheme } = useUIStore();

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Design System & Tokens (Phase F1 Gate)</h1>
          <p className="text-sm text-[var(--text-muted)]">
            Current theme: <strong className="text-[var(--text)]">{theme}</strong>. Green and red indicate conditions only, never direction.
          </p>
        </div>
        <Button onClick={toggleTheme}>Switch to {theme === "dark" ? "light" : "dark"}</Button>
      </div>

      <section className="space-y-3">
        <h2 className="text-lg font-medium">Color Tokens</h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          {TOKENS.map((t) => (
            <Card key={t.name} className="p-3">
              <div
                className="mb-2 h-10 w-full rounded-[8px] border border-[var(--border)]"
                style={{ backgroundColor: `var(${t.name})` }}
              />
              <div className="font-mono text-xs font-medium">{t.name}</div>
              <div className="text-[11px] text-[var(--text-muted)]">{t.hex}</div>
            </Card>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-medium">Badges, Chips & Status</h2>
        <Card className="flex flex-wrap items-center gap-3 p-4">
          <ActivityBadge activity="Calm" />
          <ActivityBadge activity="Normal" />
          <ActivityBadge activity="Busy" />
          <CostChip costShare={0.07} session="overlap" />
          <CostChip costShare={0.16} session="asia" />
          <CostChip costShare={0.65} session="rollover" />
          <DataStatusBadge status="live" generatedAt="2026-12-22T14:15:10Z" />
          <DataStatusBadge status="delayed" generatedAt="2026-12-22T14:13:00Z" />
          <DataStatusBadge status="stale" generatedAt="2026-12-22T13:55:00Z" />
          <DataStatusBadge status="replay" generatedAt="2025-12-31T21:00:00Z" />
          <Badge variant="warn">News in 12m</Badge>
        </Card>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-medium">Buttons & Skeletons</h2>
        <Card className="flex flex-wrap items-center gap-3 p-4">
          <Button variant="primary">Primary Action</Button>
          <Button variant="secondary">Secondary Action</Button>
          <Button variant="ghost">Ghost Action</Button>
          <Skeleton className="h-8 w-36" />
          <Skeleton className="h-8 w-24" />
        </Card>
      </section>
    </div>
  );
}
