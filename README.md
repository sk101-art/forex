# FX Move Forecast: event-aware ranges for intraday FX

[![Live demo](https://img.shields.io/badge/live%20demo-sk101--art.github.io%2Fforex-2ea44f)](https://sk101-art.github.io/forex/)
[![CI](https://github.com/sk101-art/forex/actions/workflows/ci.yml/badge.svg)](https://github.com/sk101-art/forex/actions/workflows/ci.yml)
[![Frozen test](https://img.shields.io/badge/frozen%20test-passed%20(2014–2019)-blue)](results/holdout_backward/PRIMARY_TEST.json)

Forecasts **how far** six major FX pairs are likely to move in the next 15 or 60 minutes, as a calibrated 90% range, and widens that range ahead of scheduled releases (FOMC, NFP, CPI, central-bank decisions) by an amount learned per event type and release time. It does **not** predict direction and is **not** a trading signal.

Built by **Sujay K** (B.E. Computer Science, New Horizon College of Engineering).

![Frozen-test results page](docs/screenshots/results.png)

---

## Result: pre-registered and frozen, then tested once

The method, its settings, the event list and the pass/fail rule were written down in [`docs/PROTOCOL_V2.md`](docs/PROTOCOL_V2.md) and locked with git tag [`freeze-v2`](https://github.com/sk101-art/forex/releases/tag/freeze-v2) **before** the 2010–2019 price data was downloaded. The test ran once. The [freeze log](docs/FREEZE_LOG.md) records every step, including a crash caused by bad quotes in the old data and how it was fixed without touching the frozen code.

**Backward holdout: fitted on 2010–2013, scored on 2014–2019** (includes the Jan 2015 SNB shock and the 2016 Brexit vote), 6 pairs, 15- and 60-minute horizons, 4,081 event hours on 514 release days:

| Method (same hours, same base forecast) | News-hour interval score vs session/news ACI | 95% interval |
| :--- | ---: | :---: |
| **Event-time kernel (this project)** | **−12.5%** | **[−16.4%, −8.4%]** |
| Conditional conformal (Gibbs, Cherian & Candès, 2023) | +2.0% | [−2.9%, +7.6%] |
| Plain ACI (Gibbs & Candès, 2021) | +20.0% | [+11.2%, +28.5%] |
| SPCI (Xu & Xie, 2023) | +21.4% | [+12.8%, +29.7%] |
| Conformal PID (Angelopoulos et al., 2023) | +21.7% | [+12.9%, +30.4%] |

Overall coverage **90.00%** (target 89–91%). Pre-registered success rule: interval entirely below 0 and coverage within 89–91%. **Passed.** Lower interval (Winkler) score means narrower ranges with fewer misses. Interval from a block bootstrap over release days, so six pairs reacting to one release count as one sample. Raw output: [`PRIMARY_TEST.json`](results/holdout_backward/PRIMARY_TEST.json).

**Per pair:** better on 5 of 6 pairs at both horizons (−8.4% to −16.5%). On the biggest events (FOMC, RBA), the current method covered 65–76% of hours; the event kernel covers 83–92%. **EUR/GBP: no change** (its only events in that period were ECB and BoE, in the same tier, and the fitted scaling was about zero). No change in calm hours.

**Forward holdout (2026):** pending. Runs once in January 2027 with the same frozen method; only the 2026 calendar is added.

## What didn't work (reported on purpose)

- **SPCI** looked strong in simulation (−7% in calm hours) but was **worse on real data** and under-covered (88.8%): the deployed base forecast leaves little pattern in its errors for SPCI to use.
- A **hybrid** (SPCI in calm hours) was dropped as a candidate before the test: in event hours it is identical to the kernel by construction, so it couldn't be tested separately. The bug and its fix are logged in the protocol changelog.
- The first **simulation** had an event-ordering bug (1.25% of events out of order). Its results were withdrawn and the simulation rebuilt with null worlds; see [`research/sims/`](research/sims/).
- **UK CPI and Australian jobs** were left out of the 2010–2019 calendar because their official archives couldn't be sourced row by row. Decided before the test.
- On development data (2023–2025) EUR/GBP got **worse** (+6% to +11%). Not tuned away; the holdout showed no change.

## How it works

```mermaid
flowchart LR
  A[Dukascopy 1-min bid/ask] --> B[Base volatility forecast<br/>online blend: GBM, HAR-X, EWMA]
  C[Official release calendar<br/>event type + minute] --> D[Event-time kernel<br/>per-tier multiplier × share of decay in window]
  B --> D
  D --> E[Online conformal calibration<br/>ACI per session and event tier]
  E --> F[90% range, noise-level stop, size]
  F --> G[FastAPI service] --> H[Next.js site]
```

1. **Base forecast:** an online blend of gradient boosting, HAR-X and seasonal EWMA volatility models (`engine/fx_vol_lab.py`).
2. **Event-time kernel:** for each scheduled release inside the forecast window, scale the expected variance by a multiplier for its tier and by how much of the post-release decay falls inside the window (`engine/event_kernel.py`). Inputs are known before the forecast: event type and calendar minute. Unscheduled events are never shown to the model.
3. **Tiers** are fixed once from 2020–2022 data (median 5-minute response: FOMC 56×, RBA 43×, … , US GDP 2×) and never re-estimated on a test period ([`event_tiers.csv`](results/v2_dev/event_tiers.csv)).
4. **Calibration:** adaptive conformal inference per session and per event tier (`engine/conformal_methods.py`).

## Leakage controls

- Freeze tag before test data; runners refuse to start if any frozen file changed, the tree is dirty, the test data is older than the tag, or the test already ran.
- Causality tests: changing future data must not change any past forecast, kernel fit or quantile (`tests/test_causality.py`, `tests/test_benchmark_v2.py`).
- Unscheduled events (e.g. SNB 15 Jan 2015) are kept in the calendar for reference but filtered out before the model sees them (tested).
- Calendars come only from official sources (BLS/BEA via the St. Louis Fed's ALFRED, Federal Reserve, ECB, BoE, BoJ, RBA, SNB), with a source URL per row, and are never checked against test-period prices ([`docs/CALENDAR_NOTES.md`](docs/CALENDAR_NOTES.md)).
- Selection rule for the tested method fixed before the test ([protocol §6](docs/PROTOCOL_V2.md)).

## Demo

**[sk101-art.github.io/forex](https://sk101-art.github.io/forex/)**. Static site on GitHub Pages, showing a **historical replay** (data through 31 Dec 2025, labelled on every page) plus the frozen-test results. No live feed is connected; see [`docs/LIVE_DATA_PLAN.md`](docs/LIVE_DATA_PLAN.md).

| Market overview | Pair view |
| :---: | :---: |
| ![Home](docs/screenshots/home.png) | ![Pair](docs/screenshots/pair.png) |

## Reproduce

```bash
pip install -r requirements.txt            # Python 3.11
python -m pytest -q                        # 38 tests; run on synthetic bars without data
python -m engine.report_from_summaries --check
```

With the data (not redistributed; download with `dukascopy-node`, merge with `engine/merge_pairs.py`):

```bash
python -m engine.benchmark_v2 --period dev                 # development run, 2023–2025
python -m engine.report_v2 results/v2_dev                  # applies the selection rule
python -m engine.report_v2 results/holdout_backward --candidate kernel_tier   # recomputes the verdict
```

Site locally: `cd web && npm ci && npm run dev`. Static build: `GITHUB_PAGES=1 npx next build`.

## Repository map

| Path | What |
| --- | --- |
| `engine/` | Models, event kernel, calibration methods, benchmark, holdout runners, FastAPI service |
| `tests/` | Unit, causality and pipeline tests (CI) |
| `results/holdout_backward/` | Frozen-test output: summaries, report, verdict, run record |
| `results/v2_dev/` | Development results and event tiers (before the freeze) |
| `docs/` | Protocol, freeze log, calendar notes, plans |
| `research/sims/` | Simulations used to design the test (not market evidence) |
| `web/` | Next.js 16 + TypeScript + Tailwind + Lightweight Charts site |

## Skills shown

Python (pandas, NumPy, scikit-learn, LightGBM, Numba) · time-series and volatility modelling (HAR, EWMA, gradient boosting) · conformal prediction and ML evaluation (Winkler score, block bootstrap, pre-registration, ablations) · leakage control · FastAPI · Next.js / TypeScript · GitHub Actions CI and Pages deployment.

## Limits

- Forecasts range, not direction. Interval scores are not trading profits; no live trading results are claimed.
- Shocks outside the scheduled calendar can exceed any band.
- Per-tier coverage is noisy: top-tier events are about 48 per pair in the holdout.
- Older v1 results (stop-out simulations, touch probabilities, 2023–2025 tables) are in [`results/runs/`](results/runs/) and [`results/archive/`](results/archive/); they are development results, not frozen tests.

Data: Dukascopy (historical quotes, not redistributed); release dates from official central-bank and statistics-office sources.
