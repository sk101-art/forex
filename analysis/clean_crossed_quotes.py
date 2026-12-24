"""Drop physically invalid bars (crossed quotes: ask close < bid close) from holdout price files.

Why: the 2010-2019 Dukascopy files contain some minutes where ask < bid. The frozen spread feature takes
log(mean spread), which is undefined for a negative spread, so the run crashed before scoring anything.
Rule (decided before any holdout result exists): remove bars with ask_c < bid_c; never fill, never adjust
other bars. Gaps stay as gaps, exactly like missing minutes. Writes a count per pair to stdout.

Usage: python analysis/clean_crossed_quotes.py download/*_M1_2010_2019.parquet
"""
import sys
from pathlib import Path

import pandas as pd

for f in sys.argv[1:]:
    p = Path(f)
    df = pd.read_parquet(p)
    bad = df["ask_c"] < df["bid_c"]
    n_bad, n = int(bad.sum()), len(df)
    if n_bad:
        df = df[~bad]
        df.to_parquet(p)
    print(f"{p.name}: removed {n_bad} crossed bars of {n:,} ({100 * n_bad / n:.4f}%)")
