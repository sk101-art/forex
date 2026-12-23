"""Merge dukascopy-node bid/ask 1-minute CSVs into one parquet per pair, for any period.

Download first (one command per pair and side), e.g. for the backward holdout:
  npx dukascopy-node -i eurusd -from 2010-01-01 -to 2020-01-01 -t m1 -p bid -f csv -dir download
  npx dukascopy-node -i eurusd -from 2010-01-01 -to 2020-01-01 -t m1 -p ask -f csv -dir download

Then:
  python -m engine.merge_pairs --from 2010-01-01 --to 2020-01-01 --label 2010_2019
  python -m engine.merge_pairs --from 2026-01-01 --to 2027-01-01 --label 2026

Output: download/{PAIR}_M1_{label}.parquet with bid_o..bid_c, ask_o..ask_c, mid_c, spread (UTC, bar close time).
Same schema and timestamp convention (bar open + 1 minute) as merge_all_pairs.py used for 2020-2025.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"]
ROOT = Path(__file__).resolve().parents[1]


def load_side(path: Path, prefix: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["ts"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True) + pd.Timedelta(minutes=1)
    df = df.set_index("ts").sort_index()
    ren = {"open": f"{prefix}_o", "high": f"{prefix}_h", "low": f"{prefix}_l", "close": f"{prefix}_c", "volume": f"{prefix}_v"}
    return df[[c for c in ren if c in df.columns]].rename(columns=ren)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", required=True)
    ap.add_argument("--to", dest="end", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--pairs", nargs="+", default=PAIRS)
    a = ap.parse_args()
    for pair in a.pairs:
        p = pair.lower()
        bid = load_side(ROOT / f"download/{p}-m1-bid-{a.start}-{a.end}.csv", "bid")
        ask = load_side(ROOT / f"download/{p}-m1-ask-{a.start}-{a.end}.csv", "ask")
        m1 = bid.join(ask, how="inner").dropna()
        m1 = m1[~m1.index.duplicated(keep="last")].sort_index()
        m1["mid_c"] = (m1["bid_c"] + m1["ask_c"]) / 2.0
        m1["spread"] = m1["ask_c"] - m1["bid_c"]
        m1.index = pd.DatetimeIndex(m1.index).as_unit("ns")
        assert m1.index.is_monotonic_increasing and m1.index.tz is not None
        bad = (m1["ask_c"] < m1["bid_c"]).mean()
        assert bad < 0.001, f"{pair}: {bad:.2%} bars with ask < bid"
        out = ROOT / f"download/{pair}_M1_{a.label}.parquet"
        m1.to_parquet(out)
        gaps = (m1.index.to_series().diff() > pd.Timedelta(minutes=10)).sum()
        print(f"{out.name}: {len(m1):,} bars {m1.index.min().date()} -> {m1.index.max().date()}, gaps>10min: {gaps}")


if __name__ == "__main__":
    main()
