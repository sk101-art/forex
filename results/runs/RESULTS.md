# FX Volatility & Conformal Interval Benchmark — Verified Results (2020–2025)

## 1. Phase 1 Verification (`verify_events.py`)

```text
=== CHECK 1: TOTAL COUNT & PER-YEAR BREAKDOWN ===
Total events: 663 (2020-01-10T13:30:00Z -> 2025-12-23T13:30:00Z)
time_utc
2020    116
2021    111
2022    111
2023    111
2024    108
2025    106

=== CHECK 2: CURRENCY COVERAGE ===
currency
AUD    133
CHF     24
EUR     48
GBP    122
JPY     50
USD    286

By event:
currency  event 
AUD       AU_EMP    72
          RBA       61
CHF       SNB       24
EUR       ECB       48
GBP       BoE       50
          UK_CPI    72
JPY       BoJ       50
USD       FOMC      48
          US_CPI    71
          US_GDP    24
          US_NFP    71
          US_PPI    72

=== CHECK 3: SPOT CHECK (HOME LOCAL TIME vs UTC) ===
  USD US_NFP | local=2024-01-05 08:30 EST | utc=2024-01-05T13:30:00Z
  USD US_NFP | local=2024-07-05 08:30 EDT | utc=2024-07-05T12:30:00Z
  USD US_CPI | local=2024-02-13 08:30 EST | utc=2024-02-13T13:30:00Z
  USD US_CPI | local=2024-07-11 08:30 EDT | utc=2024-07-11T12:30:00Z
  USD FOMC   | local=2024-01-31 14:00 EST | utc=2024-01-31T19:00:00Z
  USD FOMC   | local=2024-09-18 14:00 EDT | utc=2024-09-18T18:00:00Z
  USD US_GDP | local=2024-07-25 08:30 EDT | utc=2024-07-25T12:30:00Z
  EUR ECB    | local=2021-06-10 13:45 CEST | utc=2021-06-10T11:45:00Z
  EUR ECB    | local=2024-06-06 14:15 CEST | utc=2024-06-06T12:15:00Z
  EUR ECB    | local=2024-12-12 14:15 CET | utc=2024-12-12T13:15:00Z
  GBP BoE    | local=2024-02-01 12:00 GMT | utc=2024-02-01T12:00:00Z
  GBP BoE    | local=2024-08-01 12:00 BST | utc=2024-08-01T11:00:00Z
  GBP UK_CPI | local=2024-07-17 07:00 BST | utc=2024-07-17T06:00:00Z
  AUD RBA    | local=2024-02-06 14:30 AEDT | utc=2024-02-06T03:30:00Z
  AUD RBA    | local=2024-08-06 14:30 AEST | utc=2024-08-06T04:30:00Z
  AUD AU_EMP | local=2024-08-15 11:30 AEST | utc=2024-08-15T01:30:00Z
  CHF SNB    | local=2024-06-20 09:30 CEST | utc=2024-06-20T07:30:00Z
  JPY BoJ    | local=2024-03-19 12:00 JST | utc=2024-03-19T03:00:00Z

=== CHECK 4: FORMATTING & MONOTONICITY ===
  NaNs: 0 | Valid ISO-8601 UTC: True | Sorted: True | Duplicates: 0

=== CHECK 5: PRICE-JUMP SANITY CHECK (5-MIN POST-EVENT RV vs SAME-MINUTE NON-EVENT WEEKDAY RV) ===
  AUD AU_EMP (n=72): event_rv= 83.524 vs baseline_rv= 7.536 | ratio=11.08x
  AUD RBA    (n=61): event_rv=205.582 vs baseline_rv= 1.960 | ratio=104.89x
  CHF SNB    (n=24): event_rv=414.332 vs baseline_rv= 3.071 | ratio=134.92x
  EUR ECB    (n=48): event_rv= 71.522 vs baseline_rv= 2.572 | ratio=27.81x
  GBP BoE    (n=50): event_rv=164.849 vs baseline_rv= 4.881 | ratio=33.78x
  GBP UK_CPI (n=72): event_rv= 43.312 vs baseline_rv= 4.708 | ratio= 9.20x
  JPY BoJ    (n=50): event_rv= 46.556 vs baseline_rv= 1.546 | ratio=30.12x
  USD FOMC   (n=48): event_rv=129.898 vs baseline_rv= 2.927 | ratio=44.38x
  USD US_CPI (n=71): event_rv=217.396 vs baseline_rv=10.480 | ratio=20.74x
  USD US_GDP (n=24): event_rv= 24.447 vs baseline_rv=15.068 | ratio= 1.62x
  USD US_NFP (n=71): event_rv=187.665 vs baseline_rv=11.172 | ratio=16.80x
  USD US_PPI (n=72): event_rv= 40.224 vs baseline_rv=14.729 | ratio= 2.73x
```

---

## 2. `real6_h60_ev` Summary (`H = 60`, `deploy = "Online blend"`, OOS 2023–2025)

| Pair | Deployed Model | `news` Hit Rate (Model) | `news` Hit Rate (`retail_atr`) | `n` (news) | Session Spread (Model) | Session Spread (`retail_atr`) | Median Width vs `retail_atr` | QLIKE | `% vs SEWMA+cal` | `mcs_stability` |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| AUDUSD | Online blend | 91.0% | 68.5% | 422 | 0.96 pts | 30.96 pts | -9.19% | 0.1963 | -23.10% | 15/15 |
| EURGBP | Online blend | 90.3% | 76.7% | 421 | 0.42 pts | 19.77 pts | -8.83% | 0.1853 | -20.58% | 15/15 |
| EURUSD | Online blend | 90.5% | 67.3% | 422 | 0.84 pts | 31.41 pts | -5.28% | 0.1976 | -18.15% | 15/15 |
| GBPUSD | Online blend | 90.5% | 65.2% | 422 | 0.79 pts | 33.10 pts | -4.77% | 0.1725 | -21.06% | 15/15 |
| USDCHF | Online blend | 91.0% | 65.6% | 421 | 1.21 pts | 30.98 pts | -4.61% | 0.1900 | -15.83% | 15/15 |
| USDJPY | Online blend | 90.8% | 64.2% | 422 | 0.79 pts | 34.23 pts | -6.82% | 0.2812 | -12.81% | 15/15 |

---

## 3. `real6_h15_ev` Summary (`H = 15`, `deploy = "Online blend"`, OOS 2023–2025)

| Pair | Deployed Model | `news` Hit Rate (Model) | `news` Hit Rate (`retail_atr`) | `n` (news) | Session Spread (Model) | Session Spread (`retail_atr`) | Median Width vs `retail_atr` | QLIKE | `% vs SEWMA+cal` | `mcs_stability` |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| AUDUSD | Online blend | 90.5% | 68.3% | 640 | 0.48 pts | 27.59 pts | -2.74% | 0.2513 | -15.30% | 15/15 |
| EURGBP | Online blend | 90.8% | 75.5% | 640 | 0.79 pts | 19.41 pts | -7.61% | 0.2528 | -11.11% | 15/15 |
| EURUSD | Online blend | 90.6% | 73.1% | 640 | 0.62 pts | 22.94 pts | -0.76% | 0.2618 | -9.08% | 15/15 |
| GBPUSD | Online blend | 90.8% | 67.3% | 640 | 0.79 pts | 28.56 pts | -2.97% | 0.2472 | -12.79% | 15/15 |
| USDCHF | Online blend | 91.1% | 71.2% | 639 | 1.11 pts | 23.27 pts | -3.81% | 0.2579 | -8.32% | 15/15 |
| USDJPY | Online blend | 90.8% | 68.8% | 640 | 0.81 pts | 23.89 pts | -1.63% | 0.3516 | -6.23% | 15/15 |

---

## 4. News-Hour Headline Confirmation

**Confirmed.** On the verified 2020–2025 calendar (`events.csv`), `retail_atr` (`EWMA × fixed multiplier`) drops well below 85% during news windows across every pair and both horizons (**64.2%–76.7%** at `H=60`, **67.3%–75.5%** at `H=15`), with cross-session hit-rate spreads of **19.4–34.2 percentage points**. Meanwhile, `Online blend` + Mondrian ACI holds **90.3%–91.0%** (`H=60`) and **90.5%–91.1%** (`H=15`) on news windows with cross-session spreads of **0.42–1.21 percentage points** (`H=60`) and **0.48–1.11 percentage points** (`H=15`), while producing narrower median ranges (**-4.61% to -9.19%** at `H=60`, **-0.76% to -7.61%** at `H=15`).

---

## 5. Engine Corrections (E1–E4) & 95% Day-Block Bootstrap CIs (P4)

| Metric | Horizon | Estimate | 95% Bootstrap CI | Sample (`n`) |
| :--- | :---: | ---: | :---: | ---: |
| News-hour end-range hit rate (`Online blend`) | 60m | **90.77%** | [88.68%, 92.81%] | 2,296 |
| News-hour end-range hit rate (`EWMA × fixed`) | 60m | **68.82%** | [65.84%, 72.00%] | 2,296 |
| News-hour end-range hit rate (`Online blend`) | 15m | **90.73%** | [89.19%, 92.41%] | 3,323 |
| News-hour end-range hit rate (`EWMA × fixed`) | 15m | **71.53%** | [69.47%, 73.77%] | 3,323 |
| One-sided stop-out reduction (`all` hours, E2) | 60m | **+0.81%** | [-3.51%, +4.75%] | 73,254 |
| One-sided stop-out reduction (`news` hours, E2) | 60m | **+77.27%** | [73.28%, 80.44%] | 1,510 |
| One-sided stop-out reduction (`all` hours, E2) | 15m | **+2.31%** | [-0.16%, +4.67%] | 292,065 |
| One-sided stop-out reduction (`news` hours, E2) | 15m | **+72.01%** | [66.21%, 75.99%] | 2,183 |
| One-sided touch abs error (`non_news`, E1) | 60m | **0.55 pts** | [0.48, 0.63 pts] | 120 |
| One-sided touch abs error (`news`, E1) | 60m | **1.85 pts** | [1.46, 2.23 pts] | 24 |
| One-sided touch abs error (`non_news`, E1) | 15m | **0.36 pts** | [0.31, 0.41 pts] | 120 |
| One-sided touch abs error (`news`, E1) | 15m | **1.98 pts** | [1.65, 2.32 pts] | 24 |

- **E4 One-sided path containment (`range90_path_up_pips` / `range90_path_dn_pips`)**: **89.84%–90.79%** (`H=60m`) and **90.00%–90.82%** (`H=15m`) across all sessions and `news`.
- **E3 Expected loss from stop-outs per 100 trades ($100 risk/trade)**: `news` **$835 vs $3,636** (`H=60m`) and **$1,143 vs $3,965** (`H=15m`); `all` **$1,677 vs $1,679** (`H=60m`) and **$1,977 vs $2,011** (`H=15m`).

---

## 6. Output Artifacts

- `results/real6_h60_ev/forecasts_last90d.csv`
- `results/real6_h60_ev/summary.json`
- `results/real6_h15_ev/summary.json`
- `results/runs/touch_prob_eval_onesided.csv`
- `results/runs/stopout_backtest_onesided.csv`
- `results/runs/bootstrap_cis.csv`
