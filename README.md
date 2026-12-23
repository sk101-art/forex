# FX Move Forecast

[![CI](https://github.com/sk101-art/forex/actions/workflows/ci.yml/badge.svg)](https://github.com/sk101-art/forex/actions/workflows/ci.yml)

**FX Move Forecast** estimates how far major FX pairs (`EURUSD`, `GBPUSD`, `USDJPY`, `AUDUSD`, `USDCHF`, `EURGBP`) are likely to move over the next **5, 15, or 60 minutes**, with session- and news-aware conformal intervals.

> **What it does NOT do:** It does **not** predict price direction (up vs. down), generate buy/sell signals, or promise trading profits.

---

## Status

- **The website is a historical replay** (data through 2025-12-31). No live feed is connected yet.
- **2023–2025 is out-of-sample for model fitting but was used while designing the method**, so treat it as a development test. The untouched test is a 2026 holdout (`engine/holdout_2026.py`), which has not been run yet.
- Provenance: [`results/MANIFEST.json`](results/MANIFEST.json). Generated tables: [`results/runs/HEADLINE.md`](results/runs/HEADLINE.md). Old runs: `results/archive/` (do not quote).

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

1. **Install Python dependencies** (Python `3.11.9` recommended):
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
