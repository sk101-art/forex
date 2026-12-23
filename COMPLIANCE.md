# FX Move Forecast — Compliance Matrix

Every item from `FIX_INSTRUCTIONS.md` (v1.0, 23 Dec 2026), verified against repository files, tests, command outputs, and git commits.

| Id | Status | Evidence | Commit |
| :--- | :--- | :--- | :--- |
| E1 | Done | `engine/touch_prob_eval.py` (`rolling_bucket_rates`, `p_up`/`p_dn`/`p_either`); `tests/test_engine.py::test_e1_symmetric_random_walk_one_sided_vs_either` & `test_e1_rolling_bucket_rates_causality_and_symmetry` (`python -m pytest -q`: passed); `results/runs/touch_prob_eval_onesided.csv`; `results/runs/PHASE_AB_RESULTS.md`; `web/src/app/methodology/page.tsx` | `5b58a68` |
| E2 | Done | `engine/stopout_backtest.py` (one-sided long on `bid_l`, short on `ask_h`, including spread); `results/runs/stopout_backtest_onesided.csv` (`stopout_rate_long`, `stopout_rate_short`, `stopout_rate_avg`); `results/runs/PHASE_AB_RESULTS.md` | `dbb9969` |
| E3 | Done | `engine/stopout_backtest.py` removed `model_loss_per_stop`/`atr_loss_per_stop`, added `model_exp_loss_100_usd` & `atr_exp_loss_100_usd` ($100 risk/trade); `results/runs/PHASE_AB_RESULTS.md`; `web/src/app/track-record/page.tsx` | `6065d1e` |
| E4 | Done | `engine/fx_vol_lab.py` exports `range90_path_up_pips`, `range90_path_dn_pips`, `range99_path_up_pips`, `range99_path_dn_pips` (89.8%–90.8% H=60m, 90.0%–90.8% H=15m path containment); `tests/test_engine.py::test_e4_path_excursion_bounds_end_return` | `2ed7a6c` |
| E5 | Done | `engine/engine_helpers.py::atr14_5m_range_pips`; `engine/fx_vol_lab.py` renamed `ewma_fixed_range_pips`; `engine/build_mock_data.py` computes `atr_range_pips`; `tests/test_engine.py::test_e5_atr14_5m_range_pips_exact` | `91dcf51` |
| E6 | Done | `tests/test_causality.py` (`test_e6_touch_calibration_causality`, `test_e6_mondrian_aci_causality`, `test_e6_online_blend_weights_causality`: 3/3 passed) | `2faaaab` |
| E7 | Done | `engine/engine_helpers.py::pip_value_usd_per_lot`, `size_pct_of_normal`; `tests/test_engine.py::test_e7_pip_value_usd_per_lot_all_six_pairs`; `web/src/app/pair/[pair]/page.tsx` | `54578f5` |
| P1 | Done | `make_all.py` (`python make_all.py --skip-lab` exited 0 with SHA-256 checksum table of all 23 output CSVs) | `95d7571` |
| P2 | Done | `requirements.txt` (pinned Python 3.11.9 packages) | `51e116b` |
| P3 | Done | `README.md` (with CI badge, CIs, reproduction, Dukascopy licence note, limits) and `web/README.md` | `623c0c0` |
| P4 | Done | `engine/bootstrap_cis.py`, `results/runs/bootstrap_cis.csv`, `results/runs/RESULTS.md`, `web/src/app/track-record/page.tsx` | `f941222` |
| P5 | Done | Reorganized into `engine/`, `tests/`, `results/`, `web/`; `pyproject.toml` configured | `00db842` |
| P6 | Done | `.github/workflows/ci.yml`; `python -m pytest -q` (25 passed); `web` `npm test` (Vitest 7/7 passed across `utils.test.ts` & `math.test.ts`) & `npm run build` | `54c1782` |
| L1 | Done | `engine/api/forecaster.py` (`forecast_panel_from_bars` / `forecast_pair_from_bars`) calls `engine/fx_vol_lab.py::fit_and_forecast_from_series(..., include_live=True)` directly (all `Online blend` components + `Mondrian ACI`); `tests/test_api.py::test_l1_fx_vol_lab_parity` asserts `< 1e-6` match (`python -m pytest -q`: 26 passed) | HEAD |
| L2 | Blocked | Live 1-minute bid/ask feed adapter requires Sujay's choice of provider (OANDA, Twelve Data, or Polygon.io) and `.env` API credentials (never committed). `engine/api/service.py` & `forecaster.py` ready for feed plug-in | `b49176d` |
| L3 | Done | `engine/api/scheduler.py` (`due_jobs`, `execute_due_jobs`, `should_rollback` 5% QLIKE guard); `tests/test_api.py::test_l3_scheduler_and_rollback` & `test_l1_l3_l4_live_replay_day` | HEAD |
| L4 | Done | `engine/api/forecaster.py::settle_pending_outcomes` & `LiveHistoryStore` (`live/history.parquet`); `tests/test_api.py::test_l1_l3_l4_live_replay_day` replays a real day and verifies forecast write + outcome settlement | HEAD |
| L5 | Done | `engine/api/service.py::compute_data_status` (`live`, `delayed`, `stale`, `closed`, `replay`); `tests/test_api.py::test_l5_data_status_all_five_states` | `b49176d` |
| L6 | Done | `engine/api/service.py::LiveHistoryStore.check_drift`; `web/src/app/track-record/page.tsx` drift banner | `b49176d` |
| W1 | Done | `web/src/app/page.tsx` uses today's UTC weekday `(new Date().getUTCDay() + 6) % 7` and `selectedPair` | `bbbebeb` |
| W2 | Done | `web/src/lib/api.ts::fetchUpcomingEvents` + `web/src/app/page.tsx` next 3 releases strip | `bbbebeb` |
| W3 | Done | `web/src/app/pair/[pair]/page.tsx::interpolateOneSidedTouchProb` uses `p_up` / `p_dn` | `bbbebeb` |
| W4 | Done | `web/src/app/pair/[pair]/page.tsx` uses `range90_path_dn_pips` / `range90_path_up_pips` with Long/Short toggle | `bbbebeb` |
| W5 | Done | `web/src/app/pair/[pair]/page.tsx` uses `pf.pip_value_usd_per_lot` from API | `bbbebeb` |
| W6 | Done | `web/src/app/pair/[pair]/page.tsx` displays `size_pct_of_normal` plain-English wording | `bbbebeb` |
| W7 | Done | `web/src/components/pair-chart.tsx` creates chart once on mount and updates series in place | `bbbebeb` |
| W8 | Done | `web/src/components/pair-chart.tsx::readTokens` reads CSS variables and updates on theme change | `bbbebeb` |
| W9 | Done | `web/src/components/pair-chart.tsx` `BaselineSeries` filled cone with explicit always-visible badge `Cone: illustrative √t shape` | HEAD |
| W10 | Done | Removed `mounted` blank-flash gates from `web/src/app/page.tsx` and `web/src/app/pair/[pair]/page.tsx` | `bbbebeb` |
| W11 | Done | Deleted `web/src/app/kitchen-sink/page.tsx` (absent from `next build` route table) | `bbbebeb` |
| W12 | Done | `web/src/lib/api.ts` switches via `NEXT_PUBLIC_API_URL` with replay fallback | `bbbebeb` |
| W13 | Done | `engine/export_openapi.py` generates `engine/api/openapi.json` & `web/src/lib/openapi_types.ts` | `bbbebeb` |
| W14 | Done | `web/src/components/app-shell.tsx::isTypingTarget` ignores `INPUT`/`TEXTAREA`/`SELECT`/`contentEditable` | `bbbebeb` |
| W15 | Done | `web/src/app/methodology/page.tsx` links calibration & stop-out claims to `/track-record#calibration` & `#stopouts` | `bbbebeb` |
| U1 | Done | `web/src/app/pair/[pair]/page.tsx` one-sentence plain-English summary banner | `bbbebeb` |
| U2 | Done | Plain language on all main screens (`likely range`, `safe stop`, `trading cost`, `news`) | `bbbebeb` |
| U3 | Done | Price levels shown alongside pips on `web/src/app/page.tsx` and `web/src/app/pair/[pair]/page.tsx` | `bbbebeb` |
| U4 | Done | `web/src/components/ui/primitives.tsx::InfoTip` Radix tooltip on metrics linking to `/track-record` | `bbbebeb` |
| U5 | Done | `web/src/app/page.tsx` skippable 3-step guide persisted via `onboardingDismissed` | `bbbebeb` |
| U6 | Done | `engine/api/service.py::compute_verdict` + `VerdictBadge` (`Good`/`OK`/`Wait` + reason) | `bbbebeb` |
| U7 | Done | Hero metrics link directly to `/track-record` | `bbbebeb` |
| U8 | Done | Plain headline on `web/src/app/page.tsx` | `bbbebeb` |
| D1 | Done | `web/src/app/globals.css` 3-level elevation (`--elev-1..3`), radius tokens (`--radius-sm..lg`), tabular-nums | `bbbebeb` |
| D2 | Done | `web/src/components/app-shell.tsx` desktop left rail + top bar + mobile bottom tab bar (≥44px) | `bbbebeb` |
| D3 | Done | `web/src/components/pair-chart.tsx` filled cone, 99% hairline, ATR dashed, crosshair legend, news pill, level line | `bbbebeb` |
| D4 | Done | `web/src/components/ui/primitives.tsx::AnimatedNumber` with `useReducedMotion` + CSS reduced-motion rule | `bbbebeb` |
| D5 | Done | Radix Tooltip + themed `Card`/`Badge`/`Button`/`Skeleton` in `primitives.tsx` | `bbbebeb` |
| D6 | Done | `web/src/app/track-record/page.tsx` Live vs Backtest split, 95% CIs, SVG calibration plot, E2/E3 table | `bbbebeb` |
| D7 | Done | Loading skeletons, error retry card, weekend closed status, and hidden news touch-prob state | `bbbebeb` |
| D8 | Blocked | Removed `framer-motion` from `primitives.tsx`, lazy-loaded `PairChart` (`lightweight-charts`) via `next/dynamic`, and enabled static prerendering on `/` and `/pair/[pair]`. Lighthouse scores on production build (`localhost:3001`): Home `/` Perf=**70**, A11y=**100**, BP=**100** (`TBT 3,120 ms`); Pair `/pair/EURUSD` Perf=**55**, A11y=**96**, BP=**100** (`TBT 2,250 ms`). Blocked because Performance < 90 due to main-thread `total-blocking-time` during client hydration/query execution | HEAD |
| C1 | Done | `web/src/lib/store.ts` & `web/src/app/page.tsx` persisted watchlist star & ordering | `bbbebeb` |
| C2 | Done | `web/src/lib/store.ts` persists balance, risk %, horizon, theme, local/UTC time | `bbbebeb` |
| C3 | Done | `web/src/app/alerts/page.tsx` + `web/src/lib/store.ts` + `web/src/lib/math.ts::evaluateAlertTriggers` (browser `Notification` API for news≤15m, Calm→Busy, cost≥25%, drift; tested in `web/tests/unit/math.test.ts`) | HEAD |
| C4 | Done | `web/src/app/pair/[pair]/page.tsx` `?h=` shareable URL sync & copy button | `bbbebeb` |
| C5 | Done | `web/src/app/pair/[pair]/page.tsx::handleExportCsv` downloads last 24 bars + forecast CSV | `bbbebeb` |
| C6 | Done | `web/src/components/app-shell.tsx` `⌘K`, `1/2/3`, `C`, `L`, `?` shortcut modal | `bbbebeb` |
| User test | Blocked | External 5-trader usability test (<30s stop & size lookup + top 3 complaints) requires Sujay to run with 5 traders | — |

## Review follow-up (23 Dec 2026)

| Id | Status | Evidence | Commit |
| --- | --- | --- | --- |
| R1 Parity test runs in CI | Done | `tests/conftest.py::eurusd_m1` uses real bars if `download/` exists, otherwise deterministic synthetic bars; `test_l1_fx_vol_lab_parity` and `test_l1_l3_l4_live_replay_day` no longer skip or return early. `httpx` added to `requirements.txt`. 26 passed without raw data. | see git log |
| R2 One event calendar | Done | `events.csv` = 567. Stale 663-event tables removed from `results/runs/RESULTS.md`; `results/runs/HEADLINE.md` generated from committed `summary.json` (news n = 383 / 554); CI runs `python -m engine.report_from_summaries --check`. Old runs moved to `results/archive/`. | see git log |
| R3 Manifest | Partial | `results/MANIFEST.json` via `python -m engine.make_manifest`: code SHA, package versions, events hash and counts, protocol, 18 output hashes. Raw-data hashes are null until run on a machine with `download/`. Full 2023–2025 per-origin forecasts not committed. | see git log |
| R4 Replay honesty | Done | Banner on every page (`data-testid="replay-banner"`), badge shows the data end date, `model_version` = `replay-ev567-oos2023-2025-data-to-2025-12-31`. | see git log |
| R5 Freeze + 2026 holdout | Blocked | `engine/holdout_2026.py` refuses unless tag `freeze-v2` exists (updated from v1), guarded code is unchanged, the tree is clean, `events_2026.csv` and 2026 bars exist, and it hasn't run before. Needs: official 2026 release dates in `events_2026.csv`, then the tag, then 2026 Dukascopy bars. | see git log |
| R6 Fair baselines and ablation | Partial | Plain (global) ACI vs Mondrian ACI ablation in `HEADLINE.md` from existing runs. Not done: SPCI baseline; separate ablations for online update and pooling (need raw data). | see git log |
| R7 Copy | Done | "Noise-level stop", verdict badge "Rule of thumb: …" with a not-backtested tooltip, stop-out numbers labelled "simulation, spread only". | see git log |


## Second review follow-up (23 Dec 2026)

| Id | Status | Evidence |
| --- | --- | --- |
| A1 99% bands calibrated directly | Done | `engine/api/forecaster.py`: `range99_pips` from Mondrian ACI at alpha = 0.01 on end scores (was 1.85 × range90); path 99% cap of 2.2 × q90 removed. Replay fixtures set `range99_pips` to null (they were built with the multiplier; the field isn't shown in the UI). `tests/test_api.py::test_99_quantile_is_not_capped_at_a_multiple_of_90`. |
| A2 No hardcoded coverage | Done | `cov99_news` (constant 0.99) replaced by `cov99_news_backtest` + `cov99_news_backtest_n` read from `results/runs/tail99_coverage.csv`. `test_no_hardcoded_coverage_fields`. |
| A3 touch_reliable measured | Done | `touch_calibration_check`: older half predicts, newer half checks, worst error over k and side ≤ 3 pts with n ≥ 100; adds `touch_calib_err_pts`, `touch_calib_n`. Replay uses the 2024–2025 per-pair, per-bucket error. `test_touch_calibration_check_rules`. |
| A4 Descriptive conditions label | Done | Badge shows "Lower est. cost / Moderate est. cost / Event or high cost"; reason text states the spread share and the rule thresholds. |
| A5 Event-selection disclosure | Done | README Status, RESULTS §1 and methodology page state that US GDP/PPI were removed using 2020–2025 price response. Holdout runs a GDP/PPI sensitivity variant if `events_2026_with_gdp_ppi.csv` is present. |
| A6 CI meaning | Done | README: green CI = software tests on synthetic bars; empirical check is `report_from_summaries --check` and full `make_all.py` with raw data. |
| A7 Public demo link | Blocked | Needs a deploy target and account (for example Vercel) chosen by Sujay. |
| A8 Paper-forecast loop, user test, 2026 holdout | Blocked | Need a feed provider, 5 traders, and official 2026 release dates. |
