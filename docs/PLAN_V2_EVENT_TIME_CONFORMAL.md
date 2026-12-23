# FX-Edge v2: event-time conformal intervals

**Status:** plan v2.1, 23 Dec 2026. Simulation evidence only; no real-data result yet.
**Owner:** Sujay K. **Code:** `research/sims/sim_event_kernel_v2.py`, results in `research/sims/RESULTS_V2.md`. Live data: `docs/LIVE_DATA_PLAN.md`.

> **Corrections in v2.1 (after external review).** The v1 simulation (`sim_event_kernel.py`) had an event-ordering bug: 90 of 7,200 events (1.25%) were out of order, so some were missed or mispositioned. **All v1 numbers are withdrawn.** v2 fixes the ordering with assertions, uses a realistic calendar (about 95 releases a year on weekdays), adds three adversarial worlds, scores a real hybrid instead of an estimate, uses 20 seeds per world, and reports paired bootstrap intervals. The novelty wording is now a hypothesis: event-conditioned calibration already exists in the conformal literature (section 2). The ±2-point per-tier gate is dropped because the sample can't support it (section 5). The baselines are labelled as simplified versions.

This plan replaces "add more models and features" with one testable contribution, one locked test, and a product that shows its own record. A score can't be promised before the data comes in. What this plan does is remove every weakness that is under our control, and make sure that whatever the locked test shows is reported as it is.

---

## 1. Where the project really stands

| Area | Honest state | What is holding it back |
| --- | --- | --- |
| Uniqueness | Combination of known parts | "News bucket + ACI" is a known recipe. No method claim that a reviewer can't find elsewhere. |
| Research evidence | Development-test only | 2023–2025 shaped the design; event types were pruned with price data from that period; no locked holdout. |
| Versus established methods | Partial | Fair ablation vs plain ACI exists. Missing: SPCI, conformal PID, GARCH, and per-event-type coverage. |
| Product credibility | Honest replay | No live record, no public link. |
| Product validation | None | No trader has used it. |

### A refinement worth testing

The news bucket was already flagged as something to break down. What is new here is checking how much it hides. In your data the reported five-minute volatility ratios range from about 9× (UK CPI) to about 135× (SNB). Those figures come from `verify_events.py` with a small number of events per type, so treat them as rough until they are re-estimated with counts, a stated baseline window, and intervals (Phase 1, item 5). In the simulation (section 3), one news bucket covered **70%** of the biggest-tier event hours and **98%** of the smallest-tier ones, while reporting about 90% for news overall.

---

## 2. Literature: what is known and where the gap is

| Thread | Key work | What it gives us | What it leaves open |
| --- | --- | --- | --- |
| Realized-volatility forecasting | Corsi (2009) HAR-RV; Andersen, Bollerslev, Diebold & Labys (2003) | Strong, simple benchmarks (HAR, HAR-Q, seasonal EWMA) | Point forecasts only; no calibrated ranges |
| Intraday FX seasonality and announcements | Andersen & Bollerslev (1998); Andersen, Bollerslev, Diebold & Vega (2003); Chaboud et al. (2004); Evans & Speight (2007/2010); Neely (2012 survey) | Announcements dominate intraday FX volatility; effects differ by release; pre-announcement behaviour exists | Used inside volatility models, not as a calibration conditioning variable with coverage guarantees |
| Which events matter | 2024 arXiv study using spike-and-slab priors over hundreds of US/AU announcements | Event selection can be learned instead of hand-picked | Bayesian SV, not distribution-free intervals |
| Adaptive conformal | Gibbs & Candès (2021) ACI | Long-run coverage under shift | Marginal coverage only; one quantile for all regimes |
| Sequential conformal | Xu & Xie (2023) SPCI | Uses dependence in past scores to shrink width | Doesn't know about scheduled events (a known, future regime change) |
| Control-based conformal | Angelopoulos, Candès & Tibshirani (2023) conformal PID | Stable long-run coverage, a "scorecaster" slot | Same: blind to scheduled events |
| Group-conditional conformal | Mondrian CP (Vovk); Bastani et al. (2022) multivalid CP; Jung et al. (2023) batch multivalid | Coverage per group | Groups are usually static features, not event type × time-to-release |
| Volatility loss functions | Patton (2011) | QLIKE is robust to noisy volatility proxies | — |
| Selection bias | Hansen, Lunde & Nason (2011) MCS; Bailey et al. PBO / deflated Sharpe | Account for trying many models | Need a locked holdout too |

**Closer prior work the first draft missed:**

| Work | Relevance |
| --- | --- |
| Tibshirani, Barber, Candès & Ramdas (2019), weighted conformal under covariate shift | Weighting calibration points by test-point features |
| Guan (2023, *Biometrika*), localized conformal prediction | Calibrating on a local region around the test point |
| Hore & Barber (2024), randomly-localized conformal | Local coverage guarantees |
| **Gibbs, Cherian & Candès (2023/2024), conformal prediction with conditional guarantees** | Exact finite-sample coverage over any finite-dimensional class of shifts, which includes event-type indicators. This is the closest method. |
| Romano, Patterson & Candès (2019), conformalized quantile regression; normalised (scaled) scores | Heteroscedastic intervals from a scale estimate, which is what the event kernel feeds |

**So the method is not new in kind.** Using a known-in-advance feature to rescale the score and then calibrating by group is covered in principle by normalised scores plus conditional conformal. What could still be a contribution is narrower:
1. the online, time-series version with **scheduled** shifts (event type plus release minute), where SPCI, ACI and PID only react after errors appear;
2. the evidence: a frozen FX test of whether this beats those methods and the conditional-conformal baseline at matched coverage.

**Hypothesis to test (not a claim):**

> On a frozen FX evaluation, an event-time scale adjustment (event type × release position in the window, ex-ante only) plus per-tier online calibration gives a lower news-hour interval score than global ACI, session/news Mondrian ACI, SPCI, conformal PID and conditional conformal (Gibbs et al.) with event-tier indicators, at matched overall coverage, across six pairs and two horizons.

If the frozen test says no, that is the result.

---

## 3. Simulation: which features earn their place

`research/sims/sim_event_kernel_v2.py`: 20 seeds per world, 6 years of weekday 1-minute data (3 to fit, 3 to score), about 95 scheduled releases a year at :00/:15/:30/:45, 15% sharing a timestamp, hourly forecasts for the next 60 minutes, 90% target. Each seed's test period has only about 40 / 90 / 120 event hours in tiers 0 / 1 / 2, so per-tier coverage is noisy (about ±5–9 points).

Worlds:
- **hetero:** tiers really differ (40× / 12× / 3×).
- **null_uniform:** every release has the same spike; tier labels carry nothing (release minute still varies).
- **null_shuffled:** spikes differ, but tier labels are random, so the labels are useless.
- **misspec:** hetero plus a two-speed decay the kernel can't represent, 10% of calendar times wrong by 5–20 minutes, and about 30 unannounced shocks a year.

Baselines are **simplified**: "SPCI-style" is linear quantile regression on the last 5 scores (the published SPCI uses random-forest quantile regression); "PID" is the quantile tracker plus integrator without a scorecaster. They can show a pattern, not whether the published methods fail.

### Results: mean paired change in Winkler score vs the current method, with 95% bootstrap interval over 20 seeds (negative = better)

| World | Kernel + per-tier ACI, news hours | Hybrid, all hours | SPCI-style, calm hours | PID, all hours |
| --- | --- | --- | --- | --- |
| hetero | **−10.9% [−13.2, −8.8]**, 20/20 | **−7.5% [−8.0, −6.9]**, 20/20 | −7.1% [−7.6, −6.3] | −1.7% [−2.2, −1.1] |
| misspec | **−13.3% [−16.1, −10.7]**, 20/20 | −7.5% [−7.9, −7.1] | −7.3% [−7.7, −6.8] | −1.4% [−1.9, −0.8] |
| null_uniform | −3.3% [−4.5, −2.1], 18/20 | −7.3% [−7.7, −6.9] | −7.1% [−7.5, −6.7] | −1.4% [−1.8, −1.1] |
| null_shuffled | −1.2% [−2.1, −0.3], 15/20 | −7.4% [−7.6, −7.1] | −7.4% [−7.6, −7.1] | −1.8% [−2.1, −1.5] |

Worst event-tier coverage gap from 90% (median over seeds): current method **20.3 pts** (hetero) and 19.6 (misspec); kernel + per-tier ACI **4.3** and 3.9. In the null worlds both are about 4–5 points, which is the noise level at this sample size. Hybrid coverage over all hours: 89.9%.

### What this says

1. **The tier effect holds after the bug fix, on a realistic calendar, and with a misspecified kernel**, and shrinks to almost nothing when the tier labels are useless (null_shuffled −1.2%). The small gains that remain in the null worlds come from the release *position* inside the window, which is real information in those worlds too.
2. **The kernel never hurt** news-hour scores in any world.
3. **SPCI-style wins about 7% in calm hours in every world**, because the simple base forecast leaves predictable structure in the errors. Your real blend (GBM + HAR-X) may leave less, so expect a smaller gain on real data.
4. **The hybrid (SPCI-style in calm hours, kernel in news hours) is now a real method on the same origins**: −7.5% overall, 20 of 20 seeds, in every world.
5. **Limits:** the tier sizes are planted by construction; there's no spread widening, no cross-pair correlation, and no realistic missing data. This decides what to build and test, not what is true for FX.

### Feature decisions

| Feature | Decision | Why |
| --- | --- | --- |
| Event-time kernel (type × release minute in window) | **Build, primary** | Simulation: −9% news Winkler, tier gap 12.8 → 2.9 pts; falsification passes |
| Per-tier calibration buckets | **Build** | Needed for the per-tier coverage claim |
| SPCI for non-event hours | **Build, secondary** | −7.6% calm-hour Winkler, 12/12 |
| Keep all event types, learn weights (no pruning) | **Build** | Fixes the GDP/PPI selection bias; weak events just get small weights |
| Pre-release quiet period inside the kernel | Build (part of kernel) | Known effect in the literature, free with the kernel |
| Conformal PID | Skip | No gain over ACI in simulation |
| Cross-pair volatility factor | Test as one ablation | Plausible (shared USD news); not simulated here |
| Consensus "surprise" | Later, only with point-in-time data | Surprise is known only after release; useful for post-release hours only; data is paywalled |
| GNN / transformer / LLM | Don't | Adds tuning burden with no identified gap |

---

## 4. What the reviews got right, and where I'd push back

The second review was right about the ordering bug, the overclaimed novelty, the unachievable ±2-point gate, the `freeze-v1` guard mismatch, the estimated hybrid, and the simplified baselines. All six are fixed or reworded here.

Where I'd push back:
1. The fixed simulation **strengthens** the main finding instead of overturning it, so "do not rely on it" now means "don't treat it as FX evidence", which this plan already says.
2. The first review's own synthetic screen had no null world. v2 has three.

---

## 5. The plan

Each phase ends with a gate. Gates are pass/fail; a failed gate triggers the listed fallback, not a quiet retry.

### Phase 0 — Write the protocol and freeze it (2–3 days)

- `docs/PROTOCOL_V2.md`: the claim from section 2, verbatim; primary metric = news-hour Winkler at 90%; co-primary = worst-tier coverage gap; secondary = overall Winkler, coverage per session, QLIKE.
- Event taxonomy: **all** event types including US_GDP and US_PPI. Tiers are set from **2020–2022 data only** (median 5-minute spike), never from 2023+.
- Fixed: 6 pairs, H = 15 and 60, hourly and 15-minute origins, cleaning rules, tuning budget per method (same grid size for every method).
- Dev period 2020–2025 (open for building). Locked holdout: **2026-01-01 → 2026-12-31**.
- **Gate 0:** protocol committed, `freeze-v2` tag created **before** any 2026 bars are on disk. `engine/holdout_2026.py` now requires `freeze-v2` and refuses if anything changed since the tag in: `engine/` (models, scoring, report generator), `events*.csv`, `docs/PROTOCOL_V2.md` (including the selection rule and cleaning rules), `config/`, or `requirements.txt`. Record the download date of the 2026 data in the manifest.

### Phase 1 — Build the methods (1 week)

1. `engine/event_kernel.py`: per event type, estimate the excess-variance multiplier `m_type` and a decay half-life from 1-minute returns around releases in the training window; weight `w(position)` = share of the decay inside the forecast window; pre-release quiet factor. Ex-ante inputs only. Unit test: shifting a future price never changes the kernel.
2. `engine/conformal_methods.py`: global ACI, Mondrian-news ACI (current), per-tier ACI, conformal PID **from the authors' public code** (github.com/aangelopoulos/conformal-time-series), SPCI **as published** (random-forest quantile regression on past residuals; the simplified version stays as a labelled extra), **conditional conformal (Gibbs, Cherian & Candès) with event-tier indicators and kernel weight as the function class**, localized conformal as a sensitivity check, and **Hybrid = SPCI in non-event hours + kernel/per-tier ACI in event hours**.
5. Re-estimate the per-event-type volatility ratios with event counts, a stated pre-event baseline window, bootstrap intervals, overlapping releases handled explicitly, and two volatility proxies (1- and 5-minute). Replace the 9×/135× figures everywhere with these.
3. Baselines for the volatility forecast: EWMA, seasonal EWMA, HAR-RV, HAR-Q, GARCH(1,1) and EGARCH on 5-minute returns (`arch` package), the current online blend.
4. Port `research/sims/sim_event_kernel.py` into `tests/` as a regression test: in the mixed world the kernel must beat Mondrian-news on news Winkler; in the uniform world it must not.
- **Gate 1:** all methods run on the same origins; a causality test (perturb future bars) passes for every method; simulation regression test passes.
- **Fallback:** if SPCI is too slow at 1-minute scale, run it on 15-minute origins only and say so.

### Phase 2 — Development benchmark on 2020–2025 (1 week)

- Run every method × every base forecast on identical origins.
- Report per pair × horizon × bucket × tier: coverage, mean width, Winkler, n; QLIKE for the base forecasts.
- Uncertainty: day-block bootstrap 95% intervals on Winkler differences; Diebold-Mariano on Winkler loss with Newey-West errors; Model Confidence Set across all calibration methods.
- Ablation table, one component removed at a time: kernel, per-tier buckets, SPCI, pre-release quiet, session buckets, pooling across pairs, online blend vs best single model.
- Sensitivity: with and without GDP/PPI; with 5-minute vs 1-minute volatility proxy.
- Commit full per-origin predictions as compressed parquet (`results/v2_dev/predictions/*.parquet`) **only after checking Dukascopy's terms on derived data**; if unclear, publish forecasts and hit/miss outcomes without prices. Check size (target < 100 MB; otherwise Git LFS or a release asset).
- **Gate 2 (go/no-go for the holdout):** the **pre-registered selection rule** (written in `PROTOCOL_V2.md` before Phase 2 runs) picks one method for the holdout: the method with the lowest pooled news-hour Winkler on 2020–2025 among {Mondrian-news, kernel per-tier, hybrid, conditional conformal}. No other choice after seeing results.
- **Primary holdout test:** paired day-block bootstrap of the news-hour Winkler difference, selected method vs Mondrian-news, pooled over pairs and horizons (pairs reacting to the same release are clustered by release, not counted as independent). Success = the 95% interval is entirely below 0.
- **Per-tier coverage is a diagnostic, not a gate:** reported with n and Wilson intervals. At 90% coverage, ±2 points needs roughly 865 independent hours per tier, which 2026 won't provide; tier 0 may have fewer than 100.
- **Fallback:** if the selected method is not better on dev, do not tune further on 2023–2025. Report the failure in `results/v2_dev/README.md`, keep the current method as the product, and send whichever method is best on dev into the holdout anyway, labelled as the pre-registered candidate.

### Phase 3 — Locked 2026 holdout (after 1 Jan 2027, one day)

- Download 2026 bars **after** `freeze-v2`. Build `events_2026.csv` from official calendars (Fed, ECB, BoE, BoJ, RBA, SNB, BLS, ONS, ABS, BEA) with source URLs per row, committed before the price data.
- Run `engine/holdout_2026.py` once (it already refuses reruns without a published reason).
- Publish `results/holdout_2026/` and a one-page `HOLDOUT_REPORT.md` with the same tables as Phase 2, whatever they show.
- **Gate 3:** report committed within 48 hours of the run, unedited numbers.
- **Fallback:** if the claim fails on 2026, the headline becomes "pre-registered test: did not hold on 2026" with the numbers. That is still a strong, honest portfolio result.

### Phase 4 — Live paper-forecast record (start now, runs in parallel)

Full design in `docs/LIVE_DATA_PLAN.md`: TrueFX (free) for real-time inputs, **Dukascopy for settlement** (the same source as the backtest), a hash-chained forecast log with daily OpenTimestamps proofs, and "missed" records so hard hours can't be skipped. A GitHub CSV on its own is **not** tamper-proof; the hash chain and independent timestamps make edits detectable.
- **Gate 4:** 30 consecutive trading days settled with under 1% missed. This proves the system runs and forecasts in advance; it is **not** evidence of performance across regimes.

### Phase 5 — Product that proves itself (2 weeks, in parallel with Phase 2)

1. **Public demo** on Vercel, labelled "Historical replay" until Phase 4 is live.
2. **Event replay mode:** the page shows the band as forecast before a real release, then plays the actual minute-by-minute price through it, beside ATR and plain ACI. Replays are drawn by a seeded random sample from **all** eligible events, the seed and the full list of eligible events are published, and a "show me a failure" button picks from the misses.
3. **Track record page:** coverage per event tier and per session (the new claim), with n and bootstrap intervals; separate tabs for Backtest 2020–25, Holdout 2026, Live paper.
4. **Plain outputs:** "Next 60 min: likely to stay between X and Y (9 in 10 times in this kind of hour)." The "9 in 10" text appears only when that session or tier has at least 400 settled forecasts and the 95% Wilson interval for coverage lies within 85–95%; otherwise "calibration still being checked (n = …)".
5. Keep the honest labels already in place (noise-level stop, estimated cost, simulation only).
- **Gate 5:** Lighthouse performance ≥ 90 on the deployed site (measure on the deploy, not a slow local machine); axe clean.

### Phase 6 — Usability pilot (1 week)

This tests whether people read the outputs correctly. It is not product-market validation; that would need repeat use over weeks.

- Recruit 5–8 people who trade FX (college trading club, r/Forex volunteers, LinkedIn).
- Same scripted tasks for everyone, recorded with consent: (1) say whether the data is live or replay; (2) read the 60-minute range for EUR/USD; (3) find the noise-level stop for a long; (4) explain what "event or high cost" means; (5) say whether the site tells them which direction to trade (correct answer: no).
- Measure task success, time, and misreadings. Publish `docs/USER_STUDY.md` with the raw notes and what changed because of them.
- **Gate 6:** at least 4 of 5 complete tasks 1–3 unaided; nobody reads the range as a direction signal. Otherwise fix the UI and retest with new people.

### Phase 7 — Write-up

- `docs/PAPER.md` (4–6 pages): problem, related work table, method, protocol, dev results, **holdout results**, ablations, limits. Optionally submit to an arXiv q-fin.ST preprint or a student workshop.
- README and résumé lines quote only numbers from the holdout and the live log.

---

## 6. Scorecard: what would make each area as strong as it can be

| Area | Evidence that would justify a top rating | Phase |
| --- | --- | --- |
| Uniqueness | Narrow hypothesis, related-work table including conditional and localized conformal, ablation isolating the kernel, and a frozen test against faithful baselines | 0–3, 7 |
| Research evidence | Pre-registered protocol, freeze tag before data, one-shot holdout, full predictions committed, bootstrap + DM + MCS | 0–3 |
| Versus established methods | Same origins and tuning budget for HAR, GARCH, EWMA, ACI, SPCI, PID; per-pair tables; failures shown | 1–3 |
| Product credibility | Public link, hash-chained live log with independent timestamps, feed health visible, every number linked to its source file | 4–5 |
| Product validation | Usability pilot with ≥ 5 traders and published fixes, then a 4-week follow-up of who keeps using it | 6 |

What no plan can do: guarantee the holdout passes. If it doesn't, the project still scores well on everything except the size of the effect, because the test was honest.

---

## 7. Order of work, starting tomorrow

1. Phase 0 protocol + tiers from 2020–2022 + `freeze-v2` (before any 2026 download).
2. Pick a feed and start Phase 4 now; every day of live log counts.
3. Phase 1 build, then Phase 2 benchmark.
4. Phase 5 product work alongside Phase 2.
5. 1 Jan 2027: build the 2026 calendar, download, run the holdout once, publish.
6. Phase 6 user test, Phase 7 write-up.

## References

- Gibbs, I., Cherian, J. & Candès, E. (2023/2024). Conformal prediction with conditional guarantees. arXiv:2305.12616.
- Guan, L. (2023). Localized conformal prediction: a generalized inference framework for conformal prediction. *Biometrika* 110(1).
- Hore, R. & Barber, R. F. (2024). Conformal prediction with local weights: randomization enables robust guarantees. arXiv:2310.07850.
- Romano, Y., Patterson, E. & Candès, E. (2019). Conformalized quantile regression. *NeurIPS*.
- Tibshirani, R., Barber, R. F., Candès, E. & Ramdas, A. (2019). Conformal prediction under covariate shift. *NeurIPS*.
- Andersen, T. & Bollerslev, T. (1998). Deutsche mark–dollar volatility: intraday activity patterns, macroeconomic announcements, and longer run dependencies. *Journal of Finance*.
- Andersen, T., Bollerslev, T., Diebold, F. & Vega, C. (2003). Micro effects of macro announcements: real-time price discovery in foreign exchange. *American Economic Review*.
- Angelopoulos, A., Candès, E. & Tibshirani, R. (2023). Conformal PID control for time series prediction. *NeurIPS*.
- Bastani, O. et al. (2022). Practical adversarial multivalid conformal prediction. *NeurIPS*.
- Chaboud, A. et al. (2004). The high-frequency effects of U.S. macroeconomic data releases on prices and trading activity in the global interdealer FX market. Federal Reserve IFDP 823.
- Corsi, F. (2009). A simple approximate long-memory model of realized volatility. *Journal of Financial Econometrics*.
- Evans, K. & Speight, A. (2007). International macroeconomic announcements and intraday euro exchange rate volatility. Cardiff working paper A2007/4.
- Gibbs, I. & Candès, E. (2021). Adaptive conformal inference under distribution shift. *NeurIPS*.
- Hansen, P., Lunde, A. & Nason, J. (2011). The model confidence set. *Econometrica*.
- Neely, C. (2012). Foreign exchange volatility modeling (survey). Federal Reserve Bank of St. Louis WP 2012-008.
- Patton, A. (2011). Volatility forecast comparison using imperfect volatility proxies. *Journal of Econometrics*.
- Xu, C. & Xie, Y. (2023). Sequential predictive conformal inference for time series. *ICML*.
- "What events matter for exchange rate volatility?" (2024), arXiv:2411.16244.
