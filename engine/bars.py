import pandas as pd

BID_CSV = "download/eurusd-m1-bid-2025-01-01-2026-01-01.csv"
ASK_CSV = "download/eurusd-m1-ask-2025-01-01-2026-01-01.csv"
OUT_PARQUET = "download/EURUSD_M1_2025.parquet"

def load_side(path, prefix):
    df = pd.read_csv(path)
    # dukascopy-node outputs millisecond epoch timestamps in 'timestamp'
    df["ts"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True) + pd.Timedelta(minutes=1)  # bar CLOSE time
    df = df.set_index("ts").sort_index()
    rename = {
        "open": f"{prefix}_o",
        "high": f"{prefix}_h",
        "low": f"{prefix}_l",
        "close": f"{prefix}_c",
        "volume": f"{prefix}_v",
    }
    return df[[c for c in rename if c in df.columns]].rename(columns=rename)

bid = load_side(BID_CSV, "bid")
ask = load_side(ASK_CSV, "ask")

# Inner join keeps only minutes where both bid and ask quotes exist
m1 = bid.join(ask, how="inner").dropna()
m1["mid_c"] = (m1["bid_c"] + m1["ask_c"]) / 2.0
m1["spread"] = m1["ask_c"] - m1["bid_c"]

# Sanity checks
assert m1.index.is_monotonic_increasing, "Timestamps not monotonic!"
assert m1.index.tz is not None, "Timestamps must be UTC timezone-aware!"

m1.to_parquet(OUT_PARQUET)
print(f"Saved {OUT_PARQUET}: {len(m1):,} bars")
print(f"Date range: {m1.index.min()} -> {m1.index.max()}")
print(f"Overall avg spread: {m1['spread'].mean() * 1e4:.2f} pips | median: {m1['spread'].median() * 1e4:.2f} pips")
print("\nAverage spread (pips) by UTC hour:")
print((m1["spread"] * 1e4).groupby(m1.index.hour).mean().round(2).to_string())
