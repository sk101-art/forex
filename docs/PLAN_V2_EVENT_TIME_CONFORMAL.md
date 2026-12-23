# FX-Edge v2: event-time conformal intervals

**Status:** plan, 23 Dec 2026. Simulation evidence only; no real-data result yet.
**Owner:** Sujay K. **Code:** `research/sims/sim_event_kernel.py` (results in `research/sims/sim_event_kernel.json`).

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

### A flaw nobody has flagged yet

The current method treats every news hour the same. In your own data the five-minute volatility jump ranges from **9× (UK CPI) to 135× (SNB)**, and a release can land in minute 1 or minute 59 of the hour. One "news" bucket averaging all of that can hit 90% overall while badly missing on the big events and wasting width on the small ones. That is a conditional-coverage failure hidden by a good average.

The simulation (section 3) shows exactly this: the current method covers **77%** in the biggest event tier and **97%** in the smallest, while reporting about 90% for "news" overall.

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

**The gap:** online conformal methods adapt to shifts *after* they show up in the errors. Scheduled macro releases are shifts we know about **in advance**: the event type and its exact minute are public before the forecast is made. No method in the table uses that ex-ante schedule inside the conformal score *and* reports coverage per event type against SPCI and PID.

**Claim to test (narrow on purpose):**

> Using only information known before the forecast (event type and release minute), scaling the conformal score by a learned event-time kernel and calibrating per event tier gives (a) coverage within ±2 points of target in every event tier and (b) a lower interval score in news hours than global ACI, Mondrian-news ACI, SPCI and conformal PID, at matched overall coverage, across six pairs and two horizons.

If the locked test says no, we report no.

---

## 3. Simulation: which features earn their place

`research/sims/sim_event_kernel.py`, 12 replications per world, 500 days of 1-minute data each, hourly forecasts for the next 60 minutes, target 90%. The base forecast is a seasonal EWMA that knows nothing about events (the same base forecast for every method). The first half of each run is used for fitting, the second half for scoring.

Two worlds:
- **Mixed events** (the realistic case): three event tiers with spikes of 40×, 12× and 3×, a quiet spell before each release, decay afterwards, and a release minute that varies within the hour.
- **Uniform events** (falsification test): one tier, always at minute 30. Here the new method *should not* help. If it did, that would mean it's fitting noise.

Methods: global ACI; Mondrian ACI with session + one news bucket (**current FX-Edge**); SPCI-lite (quantile regression on the last 5 scores); conformal PID; **event kernel with one global ACI**; **event kernel with ACI per session and tier** (new).

### Results (medians over 12 runs; Winkler score relative to the current method, negative = better)

**Mixed-event world**

| Method | News coverage | News Winkler | Biggest-tier coverage | Smallest-tier coverage | Worst tier off target | All-hours Winkler |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Global ACI | 77.7% | +7.3% | 55.7% | 89.1% | 34.3 pts | +0.9% |
| **Current (Mondrian news)** | 90.6% | 0 | 77.2% | 97.0% | 12.8 pts | 0 |
| Conformal PID | 77.5% | +7.5% | 55.6% | 89.1% | 34.4 pts | +0.7% |
| SPCI-lite | 76.1% | +5.0% | 55.4% | 88.1% | 34.6 pts | **−6.4% (12/12)** |
| Kernel, global ACI | 86.8% | −9.6% | 84.0% | 88.9% | 7.9 pts | −0.9% |
| **Kernel, per-tier ACI (new)** | **90.9%** | **−9.0% (11/12)** | **90.1%** | **91.1%** | **2.9 pts** | −0.7% |
| SPCI in calm hours + kernel in news hours (estimated) | — | — | — | — | — | **−7.3% (12/12)** |

**Uniform-event world (falsification):** the kernel with per-tier ACI matches the current method (news Winkler 0.0%, better in only 4 of 12 runs). It adds nothing when there is nothing to find. ✔

### What this says

1. **Event kernel + per-tier calibration is the contribution.** The worst event tier goes from 12.8 points off target to 2.9, and news-hour Winkler improves about 9%. It only helps when events really differ, which matches your data (9× to 135×).
2. **Surprise: SPCI wins in calm hours.** The past errors still hold predictable structure that ACI throws away. SPCI fails badly in news hours (76%) because it can't see a release coming. **The two are complementary**: SPCI for ordinary hours plus the kernel for event hours was the best combination (−7.3% on all hours, 12 of 12 runs). The hybrid figure is estimated by combining the two methods' per-group scores, so it must be confirmed with a real implementation.
3. **Conformal PID doesn't help here:** it behaves like global ACI.
4. **Caveats.** I built the tier differences into the simulated world, so the mixed-event result is partly by construction; the falsification world is the check against that. The kernel's half-life was poorly identified (it jumped between 4 and 32 minutes across runs), so on real data fit it on 1-minute returns around each release, not on hourly ratios. On real data the SPCI gain may be smaller, because your blend (GBM + HAR-X) already captures more of the clustering than the simple EWMA used here.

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

## 4. Critique of the review you received

Mostly right. Where it falls short:

1. **Its synthetic test can't fail.** It added features to a world where it had planted their signal, with no world where the feature should *not* help. The simulation above includes that falsification world.
2. **"Compare with SPCI" is right, but it misses why that matters:** SPCI and the event method win in different hours. The useful finding is the combination, not a contest.
3. **"Wait until 2026 ends" costs one week.** That's fine, but the freeze must happen **before** the 2026 price data is downloaded, or the holdout is contaminated.
4. **It accepts the news bucket as the method's core strength.** That bucket hides a tier-coverage failure (simulation: 77% vs 97% inside "news").
5. **On surprises it is right that they leak if used before release.** It doesn't say the practical point: consensus data is paywalled, so this isn't a v2 feature.

---

## 5. The plan

Each phase ends with a gate. Gates are pass/fail; a failed gate triggers the listed fallback, not a quiet retry.

### Phase 0 — Write the protocol and freeze it (2–3 days)

- `docs/PROTOCOL_V2.md`: the claim from section 2, verbatim; primary metric = news-hour Winkler at 90%; co-primary = worst-tier coverage gap; secondary = overall Winkler, coverage per session, QLIKE.
- Event taxonomy: **all** event types including US_GDP and US_PPI. Tiers are set from **2020–2022 data only** (median 5-minute spike), never from 2023+.
- Fixed: 6 pairs, H = 15 and 60, hourly and 15-minute origins, cleaning rules, tuning budget per method (same grid size for every method).
- Dev period 2020–2025 (open for building). Locked holdout: **2026-01-01 → 2026-12-31**.
- **Gate 0:** protocol committed, `freeze-v2` tag created **before** any 2026 bars are on disk. Record the download date of the 2026 data in the manifest.

### Phase 1 — Build the methods (1 week)

1. `engine/event_kernel.py`: per event type, estimate the excess-variance multiplier `m_type` and a decay half-life from 1-minute returns around releases in the training window; weight `w(position)` = share of the decay inside the forecast window; pre-release quiet factor. Ex-ante inputs only. Unit test: shifting a future price never changes the kernel.
2. `engine/conformal_methods.py`: global ACI, Mondrian-news ACI (current), per-tier ACI, SPCI (quantile regression on the last 5–10 scores, refit every 250 origins), conformal PID, and **Hybrid = SPCI in non-event hours + kernel/per-tier ACI in event hours**.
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
- Commit full per-origin predictions as compressed parquet (`results/v2_dev/predictions/*.parquet`): derived numbers, not raw Dukascopy bars, so the licence isn't an issue. Check size (target < 100 MB; if larger, use Git LFS or a GitHub release asset).
- **Gate 2 (go/no-go for the holdout):** Hybrid or kernel beats Mondrian-news on news Winkler in at least 9 of 12 pair-horizons **and** worst-tier gap ≤ 3 pts.
- **Fallback:** if it fails, do not tune further on 2023–2025. Report the failure in `results/v2_dev/README.md`, keep the current method as the product, and send whichever method is best on dev into the holdout anyway, labelled as the pre-registered candidate.

### Phase 3 — Locked 2026 holdout (after 1 Jan 2027, one day)

- Download 2026 bars **after** `freeze-v2`. Build `events_2026.csv` from official calendars (Fed, ECB, BoE, BoJ, RBA, SNB, BLS, ONS, ABS, BEA) with source URLs per row, committed before the price data.
- Run `engine/holdout_2026.py` once (it already refuses reruns without a published reason).
- Publish `results/holdout_2026/` and a one-page `HOLDOUT_REPORT.md` with the same tables as Phase 2, whatever they show.
- **Gate 3:** report committed within 48 hours of the run, unedited numbers.
- **Fallback:** if the claim fails on 2026, the headline becomes "pre-registered test: did not hold on 2026" with the numbers. That is still a strong, honest portfolio result.

### Phase 4 — Paper-forecast record (start now, runs in parallel)

- Feed: pick one (OANDA practice API, Twelve Data, or Polygon). Keys in `.env`, never committed.
- Scheduler writes each forecast to an append-only log **before** the horizon ends: forecast time, inputs' last bar time, model version, all bands. A second job settles the outcome after the horizon.
- Publish the log daily as a CSV in the repo (or a GitHub release), so the record can't be edited quietly.
- Track feed age, missing bars, latency, and model errors; show them on the site.
- **Gate 4:** 30 consecutive trading days settled with fewer than 1% missing forecasts.

### Phase 5 — Product that proves itself (2 weeks, in parallel with Phase 2)

1. **Public demo** on Vercel, labelled "Historical replay" until Phase 4 is live.
2. **Event replay mode (the visible "wow"):** pick real releases (SNB Jan 2015-style days aren't in range, so use e.g. a 2024 FOMC, an NFP, a UK CPI). The page shows the band as it was forecast before the release, then plays the actual minute-by-minute price through it, beside what ATR and plain ACI would have drawn. Users *see* one band hold and the others break. Every replay is taken from committed predictions, not hand-picked: show a random draw of 10 events per tier, including the ones where our band failed.
3. **Track record page:** coverage per event tier and per session (the new claim), with n and bootstrap intervals; separate tabs for Backtest 2020–25, Holdout 2026, Live paper.
4. **Plain outputs:** "Next 60 min: likely to stay between X and Y (9 in 10 times in this kind of hour)." The "9 in 10" text appears only when the measured coverage for that tier and session is within ±2 points over at least 100 settled forecasts; otherwise "calibration still being checked".
5. Keep the honest labels already in place (noise-level stop, estimated cost, simulation only).
- **Gate 5:** Lighthouse performance ≥ 90 on the deployed site (measure on the deploy, not a slow local machine); axe clean.

### Phase 6 — User validation (1 week)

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
| Uniqueness | Narrow claim + related-work table + ablation isolating the event kernel + it beats SPCI/PID/ACI in event hours on a locked test | 0–3, 7 |
| Research evidence | Pre-registered protocol, freeze tag before data, one-shot holdout, full predictions committed, bootstrap + DM + MCS | 0–3 |
| Versus established methods | Same origins and tuning budget for HAR, GARCH, EWMA, ACI, SPCI, PID; per-pair tables; failures shown | 1–3 |
| Product credibility | Public link, append-only live paper log ≥ 30 days, feed health visible, every number linked to its source file | 4–5 |
| Product validation | Recorded study with ≥ 5 traders, published misreadings and the fixes made | 6 |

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
