# Live data and verification plan (free tier only)

**Goal:** a forecast record that anyone can check, built only on free services. Every forecast is written down before its outcome exists, scored later against the same data source as the backtest, and published in a form that makes quiet edits detectable.

Checked on 23 Dec 2026. Free tiers and terms change; recheck before building and record the date in `config/feeds.yml`.

---

## 1. The key design choice: two clocks

| Lane | Job | Source | Why |
| --- | --- | --- | --- |
| **Fast lane** | Inputs for each new forecast, in real time | TrueFX (primary), OANDA practice (if eligible), Dukascopy near-live (fallback) | Forecasts must use data available at the forecast time |
| **Truth lane** | Settle every forecast and compute coverage | **Dukascopy 1-minute bid/ask**, about one hour behind | Same source and format as the 2020–2025 backtest, so live scores and backtest scores mean the same thing |

Scoring live forecasts on the backtest's own data source removes the biggest objection to any live record ("your live feed differs from your test data"). The fast-lane vs truth-lane gap is itself logged and shown as a data-quality metric.

---

## 2. Free sources compared

| Source | What you get free | Fits | Catches |
| --- | --- | --- | --- |
| **TrueFX** (Integral) | Real-time, top-of-book, dealable interbank bid/ask; free account needs only an email | **Fast lane, primary** | Snapshot polling (no official streaming in the common clients); check its terms for personal / non-commercial use; confirm all six pairs are in its list |
| **Dukascopy datafeed** (`dukascopy-node`, `dukascopy-python`) | Free 1-minute and tick history, the same source as the backtest | **Truth lane** | Recent hours may be missing for a while; one Rust client documents roughly a one-hour lag; check terms before republishing anything derived |
| **OANDA fxTrade Practice** (v20 API) | Free demo account with real-time streaming bid/ask | Fast lane, alternative | The v20 API is not offered in every OANDA division; eligibility depends on country of residence, so check for India first |
| **Twelve Data, Basic** | 8 credits a minute, 800 a day, for evaluation only, not commercial use | Backup for the 15- and 60-minute horizons only | 6 pairs every minute would need 8,640 credits a day, so free only covers one snapshot of six pairs about every 11 minutes |
| Alpha Vantage free | Very low daily limit | Not suitable | — |
| OANDA Exchange Rates API, XE, Xignite | Short free trials, then paid | Not suitable | — |

**Recommended:** TrueFX for inputs and Dukascopy for settlement. Use OANDA practice instead of TrueFX if OANDA accepts your account. Keep Twelve Data as a backup for the 60-minute horizon only.

---

## 3. Architecture (all free)

```
            ┌───────────── fast lane ─────────────┐
TrueFX ──► collector (polls every 5 s, 6 pairs)   │
            └─► 1-min bars (bid/ask OHLC, gaps marked, never filled)
                     │
                     ▼
            forecaster (same fx_vol_lab code as the backtest; parity test)
                     │   at each origin: write forecast BEFORE the horizon ends
                     ▼
            forecast log (append-only JSONL, hash-chained)
                     │
Dukascopy ─► settler (runs hourly; scores forecasts whose horizon + 90 min has passed)
            truth lane    │
                          ▼
            settled log ─► daily publish job ─► GitHub repo + GitHub Release + OpenTimestamps proof
                          │
                          ▼
            website (Vercel free) reads the published files: live coverage, n, intervals
```

**Where it runs.** A forecaster that must fire on time needs an always-on machine:
- **Primary:** Oracle Cloud Always Free ARM VM (always on; sign-up asks for a card for identity checks).
- **Fallback:** GitHub Actions on a schedule, used **only for the 60-minute horizon**. Scheduled Actions can start several minutes late, so the record uses the actual run time and the last bar actually seen, never the intended time.
- Your laptop is not acceptable as the primary: gaps when it sleeps would be gaps in the record.

---

## 4. Making the record hard to fake

1. **Write-before-outcome.** Each record holds: `forecast_id`, `created_utc` (machine clock, NTP-synced), `last_input_bar_utc`, `feed`, `model_version`, `git_commit`, pair, horizon, every band, the conditions label, `prev_hash`, `hash = sha256(prev_hash + canonical JSON)`.
2. **Hash chain.** Changing or deleting any old record breaks every later hash. A `verify_log.py` script anyone can run checks the chain.
3. **Independent timestamps.** Each day the latest chain hash is (a) committed to the public repo, (b) attached to a GitHub Release, and (c) stamped with **OpenTimestamps** (free, anchored in Bitcoin), which proves the hash existed by that date even if the repo's history is rewritten.
4. **Settlement is separate.** Outcomes go in a second file keyed by `forecast_id`, written only after the horizon plus a buffer. The settler refuses to score a forecast whose `created_utc` is later than its origin plus 60 seconds.
5. **Nothing is dropped.** Missed origins (feed down, machine down) get a `missed` record with the reason, so coverage can't be improved by skipping hard hours.
6. **What is published:** forecasts, settlement outcomes (realised move in pips, hit or miss), and feed-health stats. Raw TrueFX or Dukascopy prices are **not** republished until both sets of terms have been checked.

---

## 5. Live verification benchmarks shown on the site

All computed from settled records only, each with its sample size and a 95% interval (Wilson for coverage; day-block bootstrap for differences):

| Panel | What it shows |
| --- | --- |
| Live since / settled / missed | Start date, count settled, count missed with reasons |
| Coverage by session and by event tier | 90% and 99% bands, target lines, n per cell; cells with n below 100 shown greyed out as "not enough data yet" |
| Same-time baselines | ATR(14)×1.5 and plain ACI, computed at the same origins from the same inputs, logged alongside |
| Interval score | Mean Winkler score: ours vs baselines, with the paired difference and its interval |
| Feed health | Bar age at forecast time, missing bars, fast-lane vs Dukascopy mid gap (median and 99th percentile, in pips) |
| Calibration drift | Rolling 30-day coverage, with the drift alarm from L6 |

Honest wording on the page: "Live paper record since [date]: [n] forecasts. Too short to judge rare events. This is a record of forecasts, not trading results."

---

## 6. Steps

| Step | Work | Done when |
| --- | --- | --- |
| 1 | Register a TrueFX account; check its pair list and terms; check OANDA practice eligibility for India; record the results in `config/feeds.yml` | Feed chosen and terms noted |
| 2 | `engine/live/collector_truefx.py`: poll every 5 s, build 1-minute bid/ask bars, mark gaps, write parquet per day | 24 h of bars with gap stats |
| 3 | `engine/live/settler_dukascopy.py`: fetch the last 6 h hourly, score due forecasts | Scores match a manual check on 20 forecasts |
| 4 | `engine/live/ledger.py` + `verify_log.py`: hash-chained JSONL, missed records, tests that a changed record fails verification | Tamper test passes |
| 5 | Deploy collector, forecaster and settler on the Oracle VM (systemd services, auto-restart, NTP); daily publish job with OpenTimestamps | 7 days, under 1% missed |
| 6 | Website panels from section 5, reading the published files | Panels show n and intervals |
| 7 | Monthly: freeze a snapshot (tag `live-YYYY-MM`) and add it to the manifest | First monthly tag |

**Fallbacks:** if TrueFX is unusable, use OANDA practice; if neither works, run the 60-minute horizon on Twelve Data snapshots every 15 minutes (6 pairs × 96 = 576 credits a day) and label 5- and 15-minute live forecasts as unavailable.

**What this proves and what it doesn't:** it shows the system really makes forecasts in advance and how they score on fresh data. A few months of it is too short for rare events (an SNB-sized release may not happen at all), so per-tier live coverage stays a diagnostic, not a headline, until the sample is large.
