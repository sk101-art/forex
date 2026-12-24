import Link from "next/link";
import { Card } from "@/components/ui/primitives";

export default function MethodologyPage() {
  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Methodology & limits</h1>
        <p className="text-sm text-[var(--text-muted)]">
          How FX Move Forecast estimates range width, calibrates intervals, and avoids hindsight bias.
        </p>
      </div>

      <Card className="space-y-3 p-5 text-sm leading-relaxed">
        <h2 className="text-base font-medium">What it does — and does not do</h2>
        <p className="text-[var(--text-muted)]">
          FX Move Forecast predicts the <strong className="text-[var(--text)]">magnitude</strong> of price movement over the next 5, 15, or 60 minutes. It does <strong className="text-[var(--text)]">not</strong> predict direction, generate buy/sell signals, or promise profits.
        </p>
      </Card>

      <Card className="space-y-3 p-5 text-sm leading-relaxed">
        <h2 className="text-base font-medium">Model & Calibration</h2>
        <ul className="list-disc space-y-2 pl-5 text-[var(--text-muted)]">
          <li>
            <strong className="text-[var(--text)]">What you are seeing:</strong> a historical replay with data through 31 Dec 2025, not a live feed. The research runs and the live API call the same model code (<code className="font-mono text-xs">fit_and_forecast_from_series</code> in <code className="font-mono text-xs">fx_vol_lab.py</code>), and a test checks they agree to 1e-6. Results from 2023–2025 were also used while designing the method. The event-time method was then frozen (tag freeze-v2) and tested once on untouched 2014–2019 data: news-hour interval score −12.5% (95% interval −16.4% to −8.4%) at 90.0% coverage. See the Frozen test page. A second frozen test on 2026 runs in January 2027.
          </li>
          <li>
            <strong className="text-[var(--text)]">Point volatility forecast (Online blend):</strong> causally combines gradient-boosted trees (GBM), rolling HAR-X, static HAR, Panel HAR-X, and seasonal EWMA using exponentially weighted QLIKE performance weights updated strictly out-of-sample.
          </li>
          <li>
            <strong className="text-[var(--text)]">Session-aware conformal intervals (Mondrian ACI):</strong> Adaptive Conformal Inference is run separately inside each London-DST session bucket (<code className="font-mono text-xs">asia</code>, <code className="font-mono text-xs">london</code>, <code className="font-mono text-xs">overlap</code>, <code className="font-mono text-xs">ny_pm</code>, <code className="font-mono text-xs">rollover</code>) and a dedicated <code className="font-mono text-xs">news</code> bucket.
          </li>
          <li>
            <strong className="text-[var(--text)]">Data source:</strong> 6 full years (2020–2025) of 1-minute Dukascopy bid/ask bars across EURUSD, GBPUSD, USDJPY, AUDUSD, USDCHF, and EURGBP, plus 567 verified high-impact macro releases.
          </li>
        </ul>
      </Card>

      <Card className="space-y-3 p-5 text-sm leading-relaxed">
        <h2 className="text-base font-medium">Known limits</h2>
        <ul className="list-disc space-y-2 pl-5 text-[var(--text-muted)]">
          <li>Unscheduled geopolitical shocks or flash crashes outside the 567 scheduled releases can exceed even the 99% band.</li>
          <li>During 5-minute horizons on wider-spread pairs (EURGBP, AUDUSD, USDCHF), the 90% range can be smaller than 3× the trailing spread; the UI flags this automatically.</li>
          <li>
            <strong className="text-[var(--text)]">One-sided touch probabilities (E1, updated 23 Dec 2026):</strong> Touch probabilities report the chance of price reaching a <em>single</em> target level (+k or −k, ~26% at 1× expected move), not either side (~51%). Both directions are calibrated separately via causal trailing 365-day per-bucket empirical rates.{" "}
            <Link href="/track-record#calibration" className="text-[var(--accent-text,var(--accent))] underline underline-offset-2">
              See calibration plot &amp; bucket errors →
            </Link>
          </li>
          <li>
            <strong className="text-[var(--text)]">End range vs. Path range (E4, updated 23 Dec 2026):</strong> The 90% end range (<code className="font-mono text-xs">range90_pips</code>) describes where price is likely to <em>end</em> at the horizon close. Because intrahour excursions exceed the close, stops, position sizing, and chart cones use separate one-sided <strong>path</strong> conformal intervals (<code className="font-mono text-xs">range90_path_up_pips</code> / <code className="font-mono text-xs">range90_path_dn_pips</code>) calibrated to 90% one-sided path containment per session and news.
          </li>
          <li>
            <strong className="text-[var(--text)]">One-sided stop-out evaluation &amp; expected loss (E2–E3, updated 23 Dec 2026):</strong> Stop-out backtests evaluate long stops (triggering on bid low) and short stops (triggering on ask high) separately including spread, and report expected loss from stop-outs per 100 trades (<code className="font-mono text-xs">stopout_rate × loss_per_stop</code>) at equal dollar risk per trade.{" "}
            <Link href="/track-record#stopouts" className="text-[var(--accent-text,var(--accent))] underline underline-offset-2">
              See one-sided stop-out results →
            </Link>
          </li>
          <li>
            <strong className="text-[var(--text)]">Exact pip values & constant-risk sizing (E7):</strong> USD pip value per standard lot is computed from live prices (<code className="font-mono text-xs">10</code> for USD-quoted pairs, <code className="font-mono text-xs">1000/mid</code> for USDJPY, <code className="font-mono text-xs">10/mid</code> for USDCHF, <code className="font-mono text-xs">10×GBPUSD</code> for EURGBP). Position size adjusts automatically to keep dollar risk constant.
          </li>
          <li>
            Touch probabilities are hidden in any session or news bucket where the measured calibration error exceeds 3 percentage points, or where fewer than 100 recent origins exist to check it (live: older half of the window predicts, newer half is the check; replay: 2024–2025 backtest error per pair and bucket). The 99% bands are calibrated directly at 1% miss rate with no cap, and the 99% news coverage shown is a backtest figure with its sample size, not a live rate. Event types were chosen partly by looking at 2020–2025 price reactions: US GDP and US PPI were dropped because their spikes were small (1.6× and 2.7×), so news-hour results on 2023–2025 are not fully independent of that choice (2024–2025 backtest news error: 1.85 pts;{" "}
            <Link href="/track-record#calibration" className="text-[var(--accent-text,var(--accent))] underline underline-offset-2">
              see Track record calibration →
            </Link>
            ).
          </li>
        </ul>
      </Card>
    </div>
  );
}
