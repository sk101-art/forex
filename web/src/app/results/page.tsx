"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Clock3, Lock } from "lucide-react";
import { BASE_PATH } from "@/lib/api";
import { Card, Badge, Skeleton } from "@/components/ui/primitives";

type Primary = {
  candidate: string;
  reference: string;
  event_days: number;
  event_origins: number;
  winkler_change_pct: number;
  ci95: [number, number];
  overall_coverage: number;
  success: boolean;
};
type Row = {
  pair: string;
  H: number;
  event_n: number;
  change_pct: number;
  cov_event_kernel: number;
  cov_event_current: number;
  tier0_n?: number;
  cov_tier0_kernel?: number;
  cov_tier0_current?: number;
};
type Frozen = {
  frozen_tag: string;
  frozen_commit: string;
  protocol: string;
  repo: string;
  backward: { label: string; fit: string; scored: string; primary: Primary; secondary: Record<string, Primary>; per_pair: Row[] };
  forward: { label: string; scored: string; status: string };
};

const NAMES: Record<string, string> = {
  cond_conformal: "Conditional conformal (Gibbs, Cherian & Candès)",
  spci: "SPCI (Xu & Xie)",
  pid: "Conformal PID (Angelopoulos et al.)",
  global_aci: "Plain ACI (Gibbs & Candès)",
  hybrid: "Hybrid (SPCI in calm hours)",
};

const pct = (x: number) => `${x > 0 ? "+" : ""}${x.toFixed(1)}%`;
const cov = (x?: number) => (x === undefined ? "—" : `${(100 * x).toFixed(0)}%`);

export default function ResultsPage() {
  const { data, isLoading, error } = useQuery<Frozen>({
    queryKey: ["frozen-tests"],
    queryFn: async () => {
      const r = await fetch(`${BASE_PATH}/results/frozen_tests.json`);
      if (!r.ok) throw new Error("Could not load results");
      return r.json();
    },
  });

  if (isLoading) return <Skeleton className="h-96" />;
  if (error || !data) return <Card className="p-6">Results file not found.</Card>;

  const b = data.backward;
  const p = b.primary;
  const link = (path: string) => `${data.repo}/blob/main/${path}`;

  return (
    <div className="space-y-6">
      <header className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight">Frozen-test results</h1>
        <p className="text-sm text-[var(--text-muted)] max-w-3xl">
          The method, its tuning, the event list and the pass/fail rule were written down and locked with git tag{" "}
          <a className="underline" href={`${data.repo}/releases/tag/${data.frozen_tag}`}>{data.frozen_tag}</a> before any
          of the test data below was downloaded. The test ran once. These are the numbers it produced.
        </p>
      </header>

      <Card className="p-6 space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <Lock className="h-4 w-4" aria-hidden />
          <h2 className="font-semibold">{b.label}: fitted on {b.fit}, scored on {b.scored}</h2>
          {p.success ? (
            <Badge variant="ok"><CheckCircle2 className="h-3.5 w-3.5 mr-1 inline" aria-hidden />Passed pre-registered test</Badge>
          ) : (
            <Badge variant="bad">Did not pass</Badge>
          )}
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <div className="text-3xl font-semibold tabular-nums">{pct(p.winkler_change_pct)}</div>
            <div className="text-sm text-[var(--text-muted)]">
              news-hour interval score vs the session/news method (lower is better)
            </div>
          </div>
          <div>
            <div className="text-3xl font-semibold tabular-nums">[{pct(p.ci95[0])}, {pct(p.ci95[1])}]</div>
            <div className="text-sm text-[var(--text-muted)]">95% interval, resampling whole release days</div>
          </div>
          <div>
            <div className="text-3xl font-semibold tabular-nums">{(100 * p.overall_coverage).toFixed(2)}%</div>
            <div className="text-sm text-[var(--text-muted)]">overall coverage (target 89–91%)</div>
          </div>
        </div>
        <p className="text-sm text-[var(--text-muted)]">
          {p.event_origins.toLocaleString()} scheduled-event hours on {p.event_days} release days, six FX pairs, 15- and 60-minute
          horizons. Success rule: interval entirely below 0 and coverage within 89–91%.{" "}
          <a className="underline" href={link("results/holdout_backward/PRIMARY_TEST.json")}>Raw result</a> ·{" "}
          <a className="underline" href={link(data.protocol)}>Protocol</a> ·{" "}
          <a className="underline" href={link("docs/FREEZE_LOG.md")}>Freeze log</a>
        </p>
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="font-semibold">Against established methods (same hours, same forecasts)</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-[var(--text-muted)]">
              <tr><th className="py-2 pr-4">Method</th><th className="py-2 pr-4">News-hour score vs session/news</th><th className="py-2">95% interval</th></tr>
            </thead>
            <tbody className="tabular-nums">
              <tr className="border-t border-[var(--border)] font-medium">
                <td className="py-2 pr-4">Event-time kernel (this project)</td><td className="py-2 pr-4">{pct(p.winkler_change_pct)}</td>
                <td className="py-2">[{pct(p.ci95[0])}, {pct(p.ci95[1])}]</td>
              </tr>
              {Object.entries(b.secondary).filter(([k]) => k !== "hybrid").map(([k, v]) => (
                <tr key={k} className="border-t border-[var(--border)]">
                  <td className="py-2 pr-4">{NAMES[k] ?? k}</td><td className="py-2 pr-4">{pct(v.winkler_change_pct)}</td>
                  <td className="py-2">[{pct(v.ci95[0])}, {pct(v.ci95[1])}]</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="font-semibold">Every pair and horizon, including the one that didn't improve</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-[var(--text-muted)]">
              <tr>
                <th className="py-2 pr-4">Pair</th><th className="py-2 pr-4">Horizon</th><th className="py-2 pr-4">Event hours</th>
                <th className="py-2 pr-4">Score change</th><th className="py-2 pr-4">Biggest-event coverage: before → after</th>
              </tr>
            </thead>
            <tbody className="tabular-nums">
              {b.per_pair.map((r) => (
                <tr key={`${r.pair}-${r.H}`} className="border-t border-[var(--border)]">
                  <td className="py-2 pr-4">{r.pair}</td><td className="py-2 pr-4">{r.H} min</td><td className="py-2 pr-4">{r.event_n}</td>
                  <td className="py-2 pr-4">{pct(r.change_pct)}</td>
                  <td className="py-2 pr-4">{r.tier0_n ? `${cov(r.cov_tier0_current)} → ${cov(r.cov_tier0_kernel)} (n=${r.tier0_n})` : "no top-tier events"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-sm text-[var(--text-muted)]">
          EUR/GBP shows no change: in 2014–2019 its only events were ECB and BoE decisions, both in the same tier, and the
          fitted event scaling was close to zero, so the method matched the existing one there.
        </p>
      </Card>

      <Card className="p-6 space-y-2">
        <div className="flex items-center gap-2"><Clock3 className="h-4 w-4" aria-hidden /><h2 className="font-semibold">{data.forward.label}: {data.forward.scored}</h2></div>
        <p className="text-sm text-[var(--text-muted)]">Status: {data.forward.status}. Same frozen method; only the 2026 calendar is added.</p>
      </Card>

      <Card className="p-6 space-y-2">
        <h2 className="font-semibold">What this does not show</h2>
        <ul className="list-disc pl-5 text-sm text-[var(--text-muted)] space-y-1">
          <li>It forecasts how far price may move, not which direction. It is not a trading signal.</li>
          <li>Better interval scores are not trading profits. No live trading results are claimed.</li>
          <li>UK CPI and Australian jobs releases were left out of the 2014–2019 calendar (official archives not available row by row); this was decided before the test.</li>
          <li>Simulation results in the repo were used only to design the test. They are not market evidence.</li>
        </ul>
      </Card>
    </div>
  );
}
