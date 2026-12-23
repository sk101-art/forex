# FX Move Forecast

[![CI](https://github.com/sk101-art/forex/actions/workflows/ci.yml/badge.svg)](https://github.com/sk101-art/forex/actions/workflows/ci.yml)

**FX Move Forecast** estimates how far major FX pairs (`EURUSD`, `GBPUSD`, `USDJPY`, `AUDUSD`, `USDCHF`, `EURGBP`) are likely to move over the next **5, 15, or 60 minutes**, with session- and news-aware conformal intervals.

> **What it does NOT do:** It does **not** predict price direction (up vs. down), generate buy/sell signals, or promise trading profits.

---

## Status

- **The website is a historical replay** (data through 2025-12-31). No live feed is connected yet.
- **2023–2025 is out-of-sample for model fitting but was used while designing the method**, so treat it as a development test. The untouched test is a 2026 holdout (`engine/holdout_2026.py`), which has not been run yet.
- **Event selection used past price data.** US GDP and US PPI were removed from the "high-impact" calendar after measuring their 2020–2025 volatility spikes (1.6× and 2.7×, against 9×–135× for the rest). News-hour results for 2023–2025 therefore depend partly on outcomes from that period. The event taxonomy (10 types in `events.csv`) is frozen for the 2026 holdout, and the holdout will also report results with GDP and PPI added back.
- **Green CI = software tests, not market evidence.** CI runs on synthetic bars because the licensed data isn't in the repo. The empirical results are checked by `python -m engine.report_from_summaries --check` (tables vs committed run summaries) and reproduced in full only with the raw data (`python make_all.py`).
- **What the API outputs mean:** 90% and 99% bands are each calibrated directly (no fixed multiples or caps). `cov99_news_backtest` is a 2024–2025 backtest rate with its `n`, not live coverage. `touch_reliable` is true only when the measured calibration error in the current bucket is 3 pts or less over at least 100 origins. The conditions label (lower / moderate / event-or-high cost) is a fixed rule on spread share and news timing; it is not backtested and not a trade signal.
- Provenance: [`results/MANIFEST.json`](results/MANIFEST.json). Generated tables: [`results/runs/HEADLINE.md`](results/runs/HEADLINE.md). Old runs: `results/archive/` (do not quote).
- **Next test is pre-registered:** [`docs/PROTOCOL_V2.md`](docs/PROTOCOL_V2.md) fixes the method, the selection rule and the primary test for two locked holdouts: **2014–2019 (backward, includes the Jan 2015 SNB shock)** and 2026 (forward). Both runners refuse to start without the `freeze-v2` tag, if anything guarded changed, or if the holdout price files were downloaded before the tag.

## Headline Results (2023–2025, 95% Day-Block Bootstrap CIs)

- **Fair ablation, same forecasts:** plain ACI without session/news buckets covers **78.1%–85.7%** in news hours; with buckets, **90.3%–91.1%**, and the Winkler interval score improves in **12 of 12** pair-horizons (−1.7% to −12.9%). See `HEADLINE.md`.

- **News-hour 90% end-range calibration:** **90.77%** `[88.68%, 92.81%]` at `H=60m` (`n=2,296`) and **90.73%** `[89.19%, 92.41%]` at `H=15m` (`n=3,323`), vs. **68.82%** `[65.84%, 72.00%]` and **71.53%** `[69.47%, 73.77%]` for `EWMA × fixed multiplier`.
- **One-sided path containment (stops & chart cones, E4):** **89.8%–90.8%** (`H=60m`) and **90.0%–90.8%** (`H=15m`) across all 6 session/news buckets.
- **Stop-out simulation (spread only, not real trading results; E2–E3):**
  - Across **all hours** at equal average stop size (`0.994×`), stop-out rates are virtually tied (**16.8% vs. 16.8%**, reduction `+0.81%` `[-3.51%, +4.75%]` at `60m`).
  - During **news hours**, widening the stop automatically (`2.83×`) and reducing lot size proportionally cuts one-sided stop-outs from **36.4% → 8.3%** (`+77.27%` reduction `[73.28%, 80.44%]`), lowering expected stop-out loss per 100 trades (at `$100` risk/trade) from **$3,636 → $835** at `H=60m`.
- **One-sided touch probability calibration error (E1):** **0.55 pts** `[0.48, 0.63]` in regular sessions and **1.85 pts** `[1.46, 2.23]` in news hours at `H=60m`.

---

## Project Layout

```text
├── engine/          # Core volatility, conformal ACI, evaluation, and FastAPI backend
├── tests/           # Pytest unit & causality tests
├── results/         # Benchmark tables, CIs, and verified results summaries
├── web/             # Next.js 16 + TypeScript + Lightweight Charts frontend
├── make_all.py      # One-command pipeline reproduction + SHA-256 checksums
├── requirements.txt # Pinned Python 3.11.9 dependencies
└── events.csv       # 567 verified high-impact macro releases (2020–2025)
```

---

## How to Reproduce

1. **Install Python dependencies** (Python 3.11):
   ```powershell
   pip install -r requirements.txt
   ```
2. **Place Dukascopy 1-minute Parquet files** in `download/` (`EURUSD_M1_2020_2025.parquet`, etc.).
   *Data licence note:* Raw Dukascopy historical tick/M1 data is **not** redistributed in this repository; download directly from Dukascopy via `dukascopy-node` and merge with `engine/merge_all_pairs.py`.
3. **Run tests & reproduce all outputs:**
   ```powershell
   python -m pytest -q
   python make_all.py          # full rebuild (or --skip-lab to reuse forecasts_oos.csv)
   ```

---

## Known Limits

- Unscheduled geopolitical shocks or flash crashes outside the 567 scheduled macro releases can exceed even the 99% band.
- On 5-minute horizons for wider-spread pairs (`EURGBP`, `AUDUSD`, `USDCHF`), the 90% range can be smaller than `3×` the trailing spread; the UI flags this and recommends the 15-minute band.
- Touch probabilities are hidden whenever rolling calibration error exceeds 3 percentage points.
