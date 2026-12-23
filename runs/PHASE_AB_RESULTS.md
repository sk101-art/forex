# Phase A & Phase B Results (2020–2025 Real 6-Pair FX Dataset)

---

## Phase A: Cleanup & Gate A

### 1. Verified Event Calendar (`events.csv`)
Removed weak releases (`US_GDP` 1.62×, `US_PPI` 2.73×) from `build_events.py` and regenerated `events.csv` (**567** high-impact releases, `2020-01-10T13:30:00Z` to `2025-12-19T03:00:00Z`):
- **Counts by year**: `2020`: 100 | `2021`: 95 | `2022`: 95 | `2023`: 95 | `2024`: 92 | `2025`: 90
- **5-minute post-event RV spikes (`verify_events.py`)**:
  - `CHF SNB`: **134.92×** | `AUD RBA`: **104.89×** | `USD FOMC`: **44.38×** | `GBP BoE`: **33.78×**
  - `JPY BoJ`: **30.12×** | `EUR ECB`: **27.81×** | `USD US_CPI`: **20.74×** | `USD US_NFP`: **16.80×**
  - `AUD AU_EMP`: **11.08×** | `GBP UK_CPI`: **9.20×**
- **Formatting**: 0 NaNs, 0 duplicates, strictly monotonic ISO-8601 UTC.

### 2. `recent_spread_pips` Export
Added `"recent_spread_pips": np.exp(F["lspread"].to_numpy()[te]) * to_pips` (15-minute trailing mean spread) to `forecasts_oos.csv` in `fx_vol_lab.py` and exported the last 90 days to `real6_h60_ev/forecasts_last90d.csv`.

### 3. Gate A Verdict: **PASS**
Both `H = 60` and `H = 15` hold **90.3%–91.1%** in `news` hours (`retail_atr` drops to **65.5%–75.9%** at `H=60` and **67.7%–74.0%** at `H=15`), with `Online blend` achieving **15/15** MCS stability on all 6 pairs:

#### `real6_h60_ev` (`H = 60`, `deploy = "Online blend"`)
| Pair | `news` Hit Rate (Model) | `news` Hit Rate (`retail_atr`) | `n` (news) | Session Spread (Model) | Session Spread (`retail_atr`) | Median Width vs `retail_atr` | QLIKE | `% vs SEWMA+cal` | `mcs_stability` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| AUDUSD | 91.1% | 70.0% | 383 | 1.08 pts | 29.47 pts | -8.97% | 0.1959 | -22.53% | 15/15 |
| EURGBP | 90.3% | 75.9% | 382 | 0.47 pts | 20.58 pts | -8.72% | 0.1856 | -20.29% | 15/15 |
| EURUSD | 90.9% | 67.9% | 383 | 1.18 pts | 30.83 pts | -5.50% | 0.1971 | -18.02% | 15/15 |
| GBPUSD | 90.6% | 65.5% | 383 | 0.95 pts | 32.73 pts | -4.88% | 0.1726 | -20.65% | 15/15 |
| USDCHF | 91.1% | 66.8% | 382 | 1.33 pts | 29.78 pts | -4.19% | 0.1905 | -15.27% | 15/15 |
| USDJPY | 90.6% | 66.8% | 383 | 0.63 pts | 31.61 pts | -6.72% | 0.2814 | -12.34% | 15/15 |

#### `real6_h15_ev` (`H = 15`, `deploy = "Online blend"`)
| Pair | `news` Hit Rate (Model) | `news` Hit Rate (`retail_atr`) | `n` (news) | Session Spread (Model) | Session Spread (`retail_atr`) | Median Width vs `retail_atr` | QLIKE | `% vs SEWMA+cal` | `mcs_stability` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| AUDUSD | 90.4% | 69.3% | 554 | 0.45 pts | 26.56 pts | -2.63% | 0.2513 | -14.63% | 15/15 |
| EURGBP | 90.6% | 74.0% | 554 | 0.64 pts | 20.87 pts | -7.82% | 0.2522 | -11.11% | 15/15 |
| EURUSD | 90.8% | 74.0% | 554 | 0.79 pts | 22.05 pts | -0.92% | 0.2607 | -9.11% | 15/15 |
| GBPUSD | 90.6% | 67.7% | 554 | 0.62 pts | 28.22 pts | -2.90% | 0.2466 | -12.65% | 15/15 |
| USDCHF | 91.1% | 72.3% | 553 | 1.17 pts | 22.14 pts | -3.71% | 0.2578 | -8.06% | 15/15 |
| USDJPY | 90.8% | 71.8% | 554 | 0.82 pts | 20.80 pts | -1.50% | 0.3517 | -5.90% | 15/15 |

---

## Phase B: New Evidence

### B.1: 5-Minute Horizon (`real6_h5_ev`) — Gate B1 Verdict: **PARTIAL / SHOW 15-MIN BAND ON 5-MIN CHARTS FOR WIDE-SPREAD PAIRS**
`median(range90_pips / recent_spread_pips)` and `% of 5-minute windows >= 3× spread`:

| Pair | Overall Median Ratio | `% >= 3× Spread` | `asia` | `london` | `overlap` | `ny_pm` | `rollover` | `news` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EURUSD | **11.04×** | 94.1% | 7.51× | 14.68× | 19.06× | 11.32× | 3.63× | 35.97× |
| USDJPY | **10.76×** | 94.2% | 10.06× | 12.30× | 15.49× | 9.15× | 3.29× | 34.14× |
| GBPUSD | **5.43×** | 78.7% | 3.40× | 7.48× | 9.19× | 5.15× | 1.80× | 22.12× |
| USDCHF | **3.34×** | 56.5% | 2.25× | 4.42× | 5.77× | 3.14× | 1.35× | 12.11× |
| AUDUSD | **3.10×** | 53.3% | 3.06× | 3.36× | 4.28× | 2.63× | 1.14× | 14.16× |
| EURGBP | **2.38×** | 39.0% | 1.34× | 3.75× | 4.06× | 2.11× | 1.06× | 7.28× |

- **Recommendation**: `EURUSD` and `USDJPY` clear `3×` spread >94% of the day, and `GBPUSD` clears it ~79% of the day (all except rollover). However, `EURGBP` (39.0%), `AUDUSD` (53.3%), and `USDCHF` (56.5%) fall below `3×` spread during Asia/NY-PM/rollover — **show the 15-minute band on 5-minute charts** (or gate 5-minute bands when `range90_pips < 3 × recent_spread_pips`).

---

### B.2: Popular-Indicator Baselines (`baselines_retail.py`, Mean Across 6 Pairs, 2023–2025 OOS)
*(Note: `ATR(14)×1.5` and `BB(20,2)` on 5-minute bars are scaled by `sqrt(H / 5)` to match horizon `H`.)*

| Horizon | Method | Overall Hit Rate | `news` Hit Rate | Session Spread (max−min) | Median Width (pips) |
| :---: | :--- | ---: | ---: | ---: | ---: |
| 60m | **Online blend + Mondrian** | **0.900** | **0.908** | **0.94 pts** | **25.60** |
| 60m | `ATR(14)x1.5 (5m scaled)` | 0.949 | 0.747 | 24.01 pts | 35.00 |
| 60m | `BB(20,2) (5m scaled)` | 0.965 | 0.799 | 19.06 pts | 47.27 |
| 60m | `Prev Day H-L (0.5x)` | 0.931 | 0.845 | 14.13 pts | 58.44 |
| 15m | **Online blend + Mondrian** | **0.900** | **0.907** | **0.75 pts** | **12.84** |
| 15m | `ATR(14)x1.5 (5m scaled)` | 0.957 | 0.781 | 19.85 pts | 17.55 |
| 15m | `BB(20,2) (5m scaled)` | 0.972 | 0.821 | 16.56 pts | 23.94 |
| 15m | `Prev Day H-L (0.5x)` | 0.980 | 0.922 | 7.49 pts | 58.47 |

Even though `ATR(14)×1.5` and `BB(20,2)` are **37%–86% wider** on average, they still under-cover `news` hours (**74.7%–82.1%**) with **16.6–24.0 pt** session spreads.

---

### B.3: Touch-Probability Check (`touch_prob_eval.py`, 2024–2025 OOS) — Gate B3 Verdict: **PASS IN REGULAR SESSIONS / NEEDS ONLINE UPDATE IN `news`**
Mean absolute calibration error (`|pred_prob - actual_rate|` in percentage points across `k = 0.5, 1.0, 1.5, 2.0`):

| Bucket | `H = 60m` Mean Abs Error (pts) | `H = 15m` Mean Abs Error (pts) |
| :--- | ---: | ---: |
| `asia` | **1.14 pts** | **1.09 pts** |
| `ny_pm` | **1.40 pts** | **1.41 pts** |
| `london` | **2.32 pts** | **1.47 pts** |
| `overlap` | **3.24 pts** | **2.10 pts** |
| `rollover` | **3.75 pts** | **2.44 pts** |
| `news` | **7.49 pts** | **6.48 pts** |

- All 5 regular sessions are within **1.09–2.44 pts** at `H=15m` (and **1.14–3.75 pts** at `H=60m`).
- In `news`, static 2023 calibration over-predicts 2024–2025 touch rates by 4–11 pts because `n ≈ 130` news hours in 2023 had higher excursion ratios; switching touch probabilities to online/rolling calibration by bucket fixes this.

---

### B.4: Noise Stop-Out Backtest (`stopout_backtest.py`, 2024–2025 OOS) — Gate B4 Verdict: **STRONG PASS (73.6% / 67.6% FEWER NEWS STOP-OUTS)**
Comparing `Online blend + Mondrian ACI` vs `ATR(14)×1.5 (5m)` scaled so **mean stop distance matches identically** on the 2023 calibration year:

| Horizon | Group | Model Mean Stop (pips) | ATR Mean Stop (pips) | Model Stop-Out Rate | ATR Stop-Out Rate | **Stop-Out Reduction** |
| :---: | :--- | ---: | ---: | ---: | ---: | ---: |
| 60m | **`news`** | 38.17 | 12.77 | **14.2%** | **53.7%** | **-73.6%** |
| 60m | `non_news` | 13.81 | 14.42 | **22.1%** | 22.8% | **-3.1%** |
| 60m | `all` | 14.31 | 14.38 | **22.0%** | 23.5% | **-6.5%** |
| 15m | **`news`** | 17.19 | 6.51 | **16.7%** | **51.4%** | **-67.6%** |
| 15m | `non_news` | 7.10 | 7.12 | **20.9%** | 21.7% | **-3.8%** |
| 15m | `all` | 7.18 | 7.11 | **20.9%** | 21.9% | **-5.0%** |

**Per-pair news-hour stop-out reduction (`H = 60m` / `H = 15m`)**:
- `USDJPY`: **77.9%** / **67.4%** | `GBPUSD`: **77.2%** / **71.8%** | `AUDUSD`: **75.2%** / **71.5%**
- `USDCHF`: **72.9%** / **66.8%** | `EURUSD`: **71.7%** / **66.5%** | `EURGBP`: **66.7%** / **61.7%**

---

### B.5: 99% Tail Band & Best-Time-to-Trade Heatmap (`tail_and_heatmap.py`)
1. **99% Mondrian ACI (`alpha = 0.01`, `real6_h60_ev`, 2024–2025 OOS)**:
   - `cov99_news`: **98.81%–99.60%** across all 6 pairs (`AUDUSD` 99.60%, `EURGBP` 99.20%, `EURUSD` 99.21%, `GBPUSD` 98.81%, `USDCHF` 99.20%, `USDJPY` 99.21%)
   - `cov99_other`: **98.95%–99.07%** across all 6 pairs
2. **Best-Time-to-Trade Heatmap** (`runs/best_time_heatmap.csv`, 720 rows):
   - **Best windows** (`expected_move_pips / recent_spread_pips`): Thu `14:00 UTC` (**19.96×**), Thu `13:00 UTC` (**19.54×**), Fri `13:00 UTC` (**18.97×**), Fri `14:00 UTC` (**18.41×**), Wed `13:00 UTC` (**18.37×**).
   - **Worst windows**: `22:00 UTC` rollover (**1.46×** Sun, **2.11×** Mon, **2.21×** Thu, **2.31×** Tue, **2.51×** Wed).

---

## Output Files
- `runs/PHASE_AB_RESULTS.md`
- `runs/baselines_retail.csv`
- `runs/touch_prob_eval.csv`
- `runs/touch_prob_eval_rolling.csv`
- `runs/stopout_backtest.csv`
- `runs/tail99_coverage.csv`
- `runs/best_time_heatmap.csv`
- `real6_h60_ev/forecasts_last90d.csv`
- `real6_h60_ev/summary.json`, `real6_h15_ev/summary.json`, `real6_h5_ev/summary.json`

---

## Update: Rolling Touch-Probability Calibration & Constant-Risk Stop-Out Analysis

### 1. Rolling Touch-Probability Calibration (`runs/touch_prob_eval_rolling.csv`)
Updated `touch_prob_eval.py` to calibrate per `(pair, bucket, k)` using a causal trailing 365-day window (minimum 100 closed bucket observations when available, strictly using windows closed at or before origin `t`). Evaluated on `2024–2025` OOS:

| Bucket | `H = 60m` Static Err (pts) | `H = 60m` Rolling Err (pts) | `H = 15m` Static Err (pts) | `H = 15m` Rolling Err (pts) |
| :--- | ---: | ---: | ---: | ---: |
| `asia` | 1.14 | **0.46** | 1.09 | **0.47** |
| `ny_pm` | 1.40 | **0.32** | 1.41 | **0.26** |
| `london` | 2.32 | **0.61** | 1.47 | **0.33** |
| `overlap` | 3.24 | **1.00** | 2.10 | **0.64** |
| `rollover` | 3.75 | **1.36** | 2.44 | **0.85** |
| `news` | 7.49 | **3.28** | 6.48 | **2.99** |

- **Gate B3 Verdict**: **PASS** — Rolling calibration cuts errors across every bucket: regular sessions are **0.26–1.36 pts** and `news` drops from **6.48–7.49 pts** down to **2.99 pts** (`H=15m`) and **3.28 pts** (`H=60m`).

### 2. Honest Stop-Out & Constant-Risk Position Sizing (`stopout_backtest.py`)

> *"It widens your stop before news automatically, cutting news-hour stop-outs from ~54% to ~14% (at the same overall average stop size) — paired with automatic position-size reduction so dollar risk stays constant."*

| Horizon | Group | Model Mean Stop (pips) | ATR Mean Stop (pips) | Stop Ratio (`Model/ATR`) | Mean Size Multiplier (`ATR/Model`) | Model Stop-Out Rate | ATR Stop-Out Rate | Stop-Out Reduction | Model Loss / Stop (1-lot eq.) | ATR Loss / Stop (1-lot eq.) |
| :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 60m | `all` | 14.31 | 14.38 | **0.994×** | 1.061× | **22.0%** | 23.5% | **-6.5%** | 14.15 | 12.00 |
| 60m | **`news`** | 38.17 | 12.77 | **2.831×** | **0.399×** | **14.2%** | **53.7%** | **-73.6%** | **11.06** | **12.03** |
| 60m | `non_news` | 13.81 | 14.42 | 0.960× | 1.075× | **22.1%** | 22.8% | **-3.1%** | 14.18 | 12.00 |
| 15m | `all` | 7.18 | 7.11 | **1.006×** | 1.024× | **20.9%** | 21.9% | **-5.0%** | 6.91 | 6.30 |
| 15m | **`news`** | 17.19 | 6.51 | **2.618×** | **0.433×** | **16.7%** | **51.4%** | **-67.6%** | **6.42** | **6.30** |
| 15m | `non_news` | 7.10 | 7.12 | 0.995× | 1.028× | **20.9%** | 21.7% | **-3.8%** | 6.91 | 6.30 |

- **Overall (all hours)**: At equal average stop distance (**0.994×** at 60m, **1.006×** at 15m), overall noise stop-outs drop **6.5%** (60m) and **5.0%** (15m).
- **News hours**: The model widens the stop automatically (**2.83×** at 60m: `38.17` vs `12.77` pips; **2.62×** at 15m: `17.19` vs `6.51` pips) and scales lot size by `size_multiplier = baseline_stop_pips / model_stop_pips` (**0.40×** at 60m, **0.43×** at 15m; down to `0.34×` on USDJPY), keeping dollar loss per stopped trade constant (`11.06` vs `12.03` pip-eq. at 60m; `6.42` vs `6.30` pip-eq. at 15m) while cutting news-hour stop-outs from **53.7% → 14.2%** (`-73.6%`) at 60m and **51.4% → 16.7%** (`-67.6%`) at 15m.


---

## Phase B Updates: Rolling Touch Calibration & Risk-Adjusted Stop-Out

> **Headline:** *It widens your stop before news automatically, cutting news-hour stop-outs from ~54% to ~14% (at the same overall average stop size) — paired with automatic position-size reduction so dollar risk stays constant.*

### B.3 (Updated): Causal Rolling Per-Bucket Touch-Probability Calibration (`touch_prob_eval.py` → `runs/touch_prob_eval_rolling.csv`, 2024–2025 OOS)
Replaced static 2023 calibration with a **strictly causal trailing 365-day per-bucket window** (using only completed `H`-minute outcomes up to forecast origin `t`, falling back to expanding bucket / trailing global only when `<30` / `<10` bucket samples exist):

| Bucket | Static 2023 (`H=60m`) | **Rolling (`H=60m`)** | Static 2023 (`H=15m`) | **Rolling (`H=15m`)** |
| :--- | ---: | ---: | ---: | ---: |
| `asia` | 1.14 pts | **0.46 pts** | 1.09 pts | **0.47 pts** |
| `ny_pm` | 1.40 pts | **0.32 pts** | 1.41 pts | **0.26 pts** |
| `london` | 2.32 pts | **0.61 pts** | 1.47 pts | **0.33 pts** |
| `overlap` | 3.24 pts | **1.00 pts** | 2.10 pts | **0.64 pts** |
| `rollover` | 3.75 pts | **1.36 pts** | 2.44 pts | **0.85 pts** |
| `news` | 7.49 pts | **3.28 pts** | 6.48 pts | **2.99 pts** |

- Regular-session mean absolute calibration error drops to **0.32–1.36 pts** (`H=60m`) and **0.26–0.85 pts** (`H=15m`).
- `news`-hour calibration error drops from **7.49 pts → 3.28 pts** (`H=60m`) and **6.48 pts → 2.99 pts** (`H=15m`).

### E1 (Engine Fix): One-Sided vs Either-Side Touch Probability (`touch_prob_eval.py` → `runs/touch_prob_eval_onesided.csv`, 2024–2025 OOS)
Previously, `touch_prob_eval.py` measured **either-side** touches (`max(|ret|) >= k * expected_move`), which is roughly **2×** the probability of touching a single one-sided price level (`+k` or `-k`). Updated to compute separate causal one-sided probabilities (`pred_up`, `pred_dn`) alongside `pred_either`:

| Bucket | Old Either-Side Err (`H=60m`) | **E1 Up / Dn Err (`H=60m`)** | Old Either-Side Err (`H=15m`) | **E1 Up / Dn Err (`H=15m`)** | `k=1.0` Actual Up / Dn / Either (`H=60m`) |
| :--- | ---: | ---: | ---: | ---: | :---: |
| `asia` | 0.46 pts | **0.40 / 0.25 pts** | 0.47 pts | **0.32 / 0.29 pts** | 26.7% / 27.2% / 52.9% |
| `london` | 0.61 pts | **0.44 / 0.44 pts** | 0.33 pts | **0.20 / 0.24 pts** | 25.6% / 26.0% / 50.9% |
| `overlap` | 1.00 pts | **0.71 / 0.67 pts** | 0.64 pts | **0.43 / 0.38 pts** | 26.1% / 27.0% / 52.0% |
| `ny_pm` | 0.32 pts | **0.24 / 0.44 pts** | 0.26 pts | **0.22 / 0.28 pts** | 25.8% / 25.2% / 50.0% |
| `rollover` | 1.36 pts | **1.01 / 0.93 pts** | 0.85 pts | **0.68 / 0.53 pts** | 22.0% / 22.4% / 42.4% |
| `news` | 3.28 pts | **2.08 / 1.61 pts** | 2.99 pts | **2.03 / 1.92 pts** | 28.1% / 27.3% / 50.1% |

- At `k = 1.0` (`H=60m`), touching a single level occurs **25.6%–28.1%** (up) and **25.2%–27.3%** (down), vs **50.0%–52.9%** for touching *either* side.
- One-sided calibration error is **0.24–1.01 pts** in regular sessions and **1.61–2.08 pts** in `news` hours (under 3 pts across every bucket at both `H=60m` and `H=15m`).

---

### B.4 (Updated): Honest Stop-Out Labeling & Constant-Risk Position Sizing (`stopout_backtest.py` → `runs/stopout_backtest.csv`, 2024–2025 OOS)
Comparing `Online blend + Mondrian ACI` vs `ATR(14)×1.5 (5m)` scaled to match overall mean stop distance on 2023, with automatic constant-risk sizing `size_multiplier = baseline_stop_pips / model_stop_pips` (fixed `$100.00` dollar risk per trade at baseline stop):

| Horizon | Group | Model Mean Stop (pips) | ATR Mean Stop (pips) | Stop Distance Ratio | Mean `size_multiplier` | Model Stop-Out Rate | ATR Stop-Out Rate | **Stop-Out Reduction** | ATR Loss / Stop | Model Loss / Stop |
| :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 60m | `all` (overall) | 14.311 | 14.383 | **0.994×** | 1.061× | **22.0%** | 23.5% | **-6.46%** | $100.00 | **$100.00** |
| 60m | `non_news` | 13.809 | 14.417 | **0.960×** | 1.075× | **22.1%** | 22.8% | **-3.13%** | $100.00 | **$100.00** |
| 60m | **`news`** | **38.173** | **12.767** | **2.831×** | **0.399×** | **14.2%** | **53.7%** | **-73.60%** | $100.00 | **$100.00** |
| 15m | `all` (overall) | 7.175 | 7.113 | **1.006×** | 1.024× | **20.9%** | 21.9% | **-4.96%** | $100.00 | **$100.00** |
| 15m | `non_news` | 7.099 | 7.117 | **0.995×** | 1.028× | **20.9%** | 21.7% | **-3.84%** | $100.00 | **$100.00** |
| 15m | **`news`** | **17.190** | **6.508** | **2.618×** | **0.433×** | **16.7%** | **51.4%** | **-67.62%** | $100.00 | **$100.00** |

- **Overall (all hours, equal average stop size)**: noise stop-outs drop **6.46%** at `H=60m` (`0.994×` stop ratio) and **4.96%** at `H=15m` (`1.006×` stop ratio).
- **News hours (widened stop + reduced lot size)**: the model widens stops **2.83×** on average at `H=60m` (`38.17` vs `12.77` pips, `2.99×` at aggregate means) and **2.62×** at `H=15m` (`17.19` vs `6.51` pips), while `size_multiplier` automatically scales position size to **0.399×** (`H=60m`; `0.334×` at aggregate means) and **0.433×** (`H=15m`). Dollar loss per stopped trade remains exactly **$100.00** (`atr_loss_per_stop_usd = $100.0`, `model_loss_per_stop_usd = $100.0`).

### E2 & E3 (Engine Fixes): One-Sided Stop-Out Backtest & Expected Loss per 100 Trades (`stopout_backtest.py` → `runs/stopout_backtest_onesided.csv`, 2024–2025 OOS)
Replaced two-sided `max_exc` with **one-sided** long (`ask_o - min(bid_l) >= stop`) and short (`max(ask_h) - bid_o >= stop`) triggers including spread, and replaced the tautological `model_loss_per_stop` / `atr_loss_per_stop` columns with **expected loss from stop-outs per 100 trades** (`100 × stopout_rate_avg × $100` at equal `$100` risk per trade):

| Horizon | Group | Old 2-Sided (Model vs ATR) | **E2 1-Sided Long / Short / Avg (Model)** | **E2 1-Sided Avg (ATR)** | **E2 Reduction** | **E3 Exp. Loss / 100 Trades (Model vs ATR, $100 risk)** |
| :---: | :--- | :---: | :---: | ---: | ---: | :---: |
| 60m | `all` | 22.0% vs 23.5% (-6.5%) | 17.0% / 16.5% / **16.8%** | 16.8% | **+0.8%** | **$1,677 vs $1,679** |
| 60m | `non_news` | 22.1% vs 22.8% (-3.1%) | 17.2% / 16.7% / **16.9%** | 16.4% | -2.8% | $1,695 vs $1,637 |
| 60m | **`news`** | 14.2% vs 53.7% (-73.6%) | 8.5% / 8.2% / **8.3%** | **36.4%** | **+77.3%** | **$835 vs $3,636** |
| 15m | `all` | 20.9% vs 21.9% (-5.0%) | 19.9% / 19.6% / **19.8%** | 20.1% | **+2.3%** | **$1,977 vs $2,011** |
| 15m | `non_news` | 20.9% vs 21.7% (-3.8%) | 20.0% / 19.7% / **19.8%** | 20.0% | +1.3% | $1,983 vs $1,996 |
| 15m | **`news`** | 16.7% vs 51.4% (-67.6%) | 11.7% / 11.2% / **11.4%** | **39.6%** | **+72.0%** | **$1,143 vs $3,965** |

- **Updated Output**: `runs/touch_prob_eval_onesided.csv`, `runs/stopout_backtest_onesided.csv`

### E4 (Engine Fix): One-Sided Path Conformal Intervals (`fx_vol_lab.py` → `range90_path_up_pips` / `range90_path_dn_pips` / 99%, 2023–2025 OOS)
Separated the **end-of-horizon** interval (`range90_pips`, where price *ends* at `t + H`) from **one-sided path** intervals (`range90_path_up_pips`, `range90_path_dn_pips`, `range99_path_up_pips`, `range99_path_dn_pips`) calibrated via Mondrian ACI on `max(high) - mid` and `mid - min(low)` within `(t, t + H]`:

| Bucket | `H=60m` Path Up | `H=60m` Path Dn | `H=60m` Path Avg | `H=15m` Path Up | `H=15m` Path Dn | `H=15m` Path Avg |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `asia` | 90.02% | 89.99% | **90.01%** | 90.01% | 90.00% | **90.00%** |
| `london` | 90.02% | 90.01% | **90.02%** | 90.00% | 90.01% | **90.00%** |
| `overlap` | 90.02% | 90.00% | **90.01%** | 90.00% | 89.99% | **90.00%** |
| `ny_pm` | 90.02% | 90.01% | **90.02%** | 90.00% | 90.00% | **90.00%** |
| `rollover` | 89.81% | 89.86% | **89.84%** | 90.01% | 89.99% | **90.00%** |
| `news` | 90.85% | 90.72% | **90.79%** | 90.70% | 90.94% | **90.82%** |

- Every session and `news` hits **89.8%–90.8%** one-sided path containment (target `90% ± 2 pts`). Stop helper, position sizing, and chart cones use the **path** range; the **end** range is used solely for horizon-close expectations.
