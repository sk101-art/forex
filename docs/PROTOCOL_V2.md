# Protocol v2 (pre-registration)

**Written:** 23 Dec 2026, before any 2010–2019 or 2026 price data has been downloaded for this project.
**Frozen by:** git tag `freeze-v2`. After the tag, any change to this file, `engine/`, `events*.csv`, `config/` or `requirements.txt` makes the holdout runner refuse to run.

## 1. Question

Does an event-time scale adjustment (event type × release minute inside the forecast window, known before the forecast) plus per-tier online calibration give better FX range forecasts in scheduled-event hours than established online conformal methods, at matched overall coverage?

This is a hypothesis. A "no" will be published the same way as a "yes".

## 2. Data

| Item | Fixed choice |
| --- | --- |
| Pairs | EURUSD, GBPUSD, USDJPY, AUDUSD, USDCHF, EURGBP |
| Prices | Dukascopy 1-minute bid/ask, UTC, weekdays; gaps marked, never filled |
| Horizons | 60 min (hourly origins) and 15 min (15-minute origins) |
| Target | 90% two-sided interval for the end-of-horizon move |
| Base volatility forecast | The deployed Online blend in `engine/fx_vol_lab.py` at the tag, unchanged |
| Event taxonomy | US_NFP, US_CPI, FOMC, US_GDP, US_PPI, ECB, BoE, UK_CPI, BoJ, RBA, AU_EMP, SNB. **GDP and PPI are back in.** Weak types get small weights from the kernel instead of being removed by hand. |
| Event times | Official release calendars only, one source URL per row. Calendars are built before the matching price data is downloaded. |

## 3. Tiers (fixed once, never re-estimated)

`python -m engine.benchmark_v2 --build-tiers` on **2020-01-01 to 2022-12-31 only**:
- response ratio = realised variance in the 5 minutes after release ÷ median of the same weekday-minute window over the previous 20 weeks, per pair whose currency matches the event;
- tier by the median ratio per event type: **≥ 30 → tier 0; ≥ 10 → tier 1; else tier 2**;
- the output `results/v2_dev/event_tiers.csv` (with counts and bootstrap intervals) is committed **before** the tag.

## 4. Methods compared (all on identical origins and the same base forecast)

| Name | Description |
| --- | --- |
| `global_aci` | ACI, one stream |
| `mondrian_news` | ACI per session plus one news bucket (current FX-Edge method; reference) |
| `pid` | Conformal PID: quantile tracker + saturated integrator, no scorecaster |
| `spci` | SPCI: quantile random forest on the last 10 scores |
| `cond_conformal` | Online approximation of conditional conformal (Gibbs, Cherian & Candès) with function class {1, tier indicators, kernel weight} |
| `kernel_tier` | Event kernel scale + ACI per session / tier (**candidate**) |
| `hybrid` | SPCI in non-event hours + `kernel_tier` in event hours (**candidate**) |

All tuning constants are the defaults in `engine/conformal_methods.py` at the tag. No method gets extra tuning.

## 5. Periods

| Period | Price files | Fit window | Scored | Status |
| --- | --- | --- | --- | --- |
| Development | 2020–2025 | 2020–2022 | 2023–2025 | Open; already seen |
| **Backward holdout** | 2010–2019 | 2010–2013 | **2014–2019** (includes the Jan 2015 SNB floor removal and the 2016 Brexit vote) | Locked; run once after the tag |
| **Forward holdout** | 2020–2026 | 2020–2025 | **2026** | Locked; run once after the tag and after 2026 data is complete |

The backward holdout tests whether the method transfers to an older period it has never seen. Tiers stay as estimated on 2020–2022; only the kernel's multipliers and half-life are refitted on each period's own fit window, which is part of the method.

## 6. Selection rule (decided now)

On the development period, pooled over all pairs and both horizons, for `kernel_tier` and `cond_conformal`:
1. keep the candidates whose overall coverage is within 89–91%;
2. of those, the lowest event-hour Winkler score wins; an exact tie is broken by the lower all-hours Winkler score;
3. if none pass the coverage gate, the one closest to 90% is selected and flagged in the report.

Exactly one candidate goes into each holdout. No other choice is made after seeing development or holdout results. `hybrid` is reported as a secondary result (it tests SPCI in non-event hours), not as a candidate.

## 7. Primary test (per holdout)

- Statistic: mean event-hour Winkler score of the candidate minus that of `mondrian_news`, pooled over pairs and horizons, as a percentage of the `mondrian_news` score.
- Uncertainty: block bootstrap over **release days** (all pairs and horizons for one day resampled together, because six pairs reacting to one release are not independent), 10,000 draws, 95% percentile interval.
- **Success:** the whole interval is below 0 **and** overall coverage of the candidate is within 89–91%.
- Same statistic against `spci`, `pid`, `global_aci` and `cond_conformal`, reported as secondary results (no correction claimed for multiple comparisons; they are descriptive).

## 8. Secondary and diagnostic results (always reported)

- Coverage, mean width and Winkler per pair × horizon × group (all / event / non-event / tier 0–2), with n and 95% Wilson intervals for coverage.
- Per-tier coverage is a **diagnostic**: event counts per tier are too small for tight per-tier claims.
- Calm-hour Winkler of `spci` vs `mondrian_news`.
- Kernel fit per period: multipliers and half-life.
- Every event hour where the candidate missed, listed in a file.

## 9. What would change the conclusion

| Outcome | Reported as |
| --- | --- |
| Both holdouts succeed | Event-time calibration beat the stated baselines on two untouched periods |
| One succeeds | Mixed: name the period that failed and the size of the failure |
| Neither succeeds | The candidate did not beat session/news Mondrian ACI out of sample |
| Coverage outside 89–91% | Not a success, whatever the Winkler score |

## 10. Inputs still needed before the tag

1. `events.csv` extended with US_GDP and US_PPI release dates for 2020–2025 (BEA and BLS release schedules).
2. `events_2010_2019.csv` for all 12 types, from official sources.
3. `events_2026.csv` for all 12 types (can be finished later, but **must** be committed before the forward run; the tag is then moved forward by a new tag `freeze-v2.1` that changes **only** that file).
4. `results/v2_dev/event_tiers.csv` from step 3 of this protocol.
5. A development run (`--period dev`) committed, so the selection rule in section 6 has its input.

The runner refuses to start a holdout if any price file for the holdout period has a modification time earlier than the tag commit, so the record shows the data was downloaded after the freeze.

## Changelog (before the tag)

- **24 Dec 2026, after the development H = 60 run.** The first selection rule compared `kernel_tier`, `hybrid` and `cond_conformal` on event-hour Winkler alone and broke ties alphabetically. In event hours `hybrid` uses exactly `kernel_tier`'s quantile and scale, so the two always tie, and the alphabetical tie-break picked `hybrid` (overall dev coverage 88.5–88.8%, below the gate). This is a construction bug, not a data result. Fix: `hybrid` removed from the candidate set, coverage gate applied at selection, ties broken by all-hours Winkler. This change was made **after** seeing the H = 60 development output, which showed `kernel_tier` at 89.9% coverage; it is disclosed here for that reason. The H = 15 development run had not been made yet.
- **24 Dec 2026, before the tag.** (a) Unscheduled actions (`scheduled=0`, e.g. SNB 15 Jan 2015, 6 Sep 2011, 18 Dec 2014) are kept in the calendar for diagnostics but are **never** given to the forecaster: they can't be known in advance. `engine/benchmark_v2.load_events` drops them and a test checks it. (b) The **backward holdout calendar covers 10 types**: UK_CPI and AU_EMP are excluded because the official ONS and ABS release archives for 2010–2013 are not available in a form that can be sourced row by row. Both were tier 2 (weakest) in the 2020–2022 tiering. In the backward period their releases simply count as non-event hours for every method alike. This was decided before any 2010–2019 price data was downloaded.
