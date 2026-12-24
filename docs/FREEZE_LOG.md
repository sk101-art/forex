# Freeze log

| When (IST) | What |
| --- | --- |
| 2026-12-24 12:40 | Tag `freeze-v2` created and pushed at `b4a76d7` (raw-data hashes recorded; no 2010–2019 price files present). |
| 2026-12-24 ~13:00–14:30 | 2010–2019 Dukascopy bid/ask downloaded (USDJPY ask failed once with "fetch failed" and was resumed). Merged with `engine/merge_pairs.py`. |
| 2026-12-24 14:37 | First `holdout_backward.py` attempt **crashed before scoring** (`LinAlgError: SVD did not converge`). Cause: crossed quotes (ask < bid) in the 2010–2019 files make the frozen `lspread` feature `log(negative)` = NaN. No result was produced or seen; `RUN.json` was not written. |
| 2026-12-24 | Fix applied to the **data only**, not the frozen code: `analysis/clean_crossed_quotes.py` drops bars with ask_c < bid_c (counts per pair recorded below). Then the holdout is run again. |

## Crossed bars removed

(paste the script output here)

EURUSD 0, GBPUSD 0, USDJPY 0, AUDUSD 1,897 of 4,417,577 (0.0429%), USDCHF 0, EURGBP 0.
