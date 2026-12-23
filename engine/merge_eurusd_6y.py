import pandas as pd


def load_side(path, prefix):
    df = pd.read_csv(path)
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


bid_20_24 = load_side("download/eurusd-m1-bid-2020-01-01-2025-01-01.csv", "bid")
ask_20_24 = load_side("download/eurusd-m1-ask-2020-01-01-2025-01-01.csv", "ask")

m1_20_24 = bid_20_24.join(ask_20_24, how="inner").dropna()
m1_20_24["mid_c"] = (m1_20_24["bid_c"] + m1_20_24["ask_c"]) / 2.0
m1_20_24["spread"] = m1_20_24["ask_c"] - m1_20_24["bid_c"]

m1_25 = pd.read_parquet("download/EURUSD_M1_2025.parquet")

# Combine, deduplicate any overlap at the 2025-01-01 boundary, and sort
m1_all = pd.concat([m1_20_24, m1_25])
m1_all = m1_all[~m1_all.index.duplicated(keep="last")].sort_index()

assert m1_all.index.is_monotonic_increasing, "Timestamps not monotonic!"
assert pd.DatetimeIndex(m1_all.index).tz is not None, "Timestamps must be UTC!"

out_path = "download/EURUSD_M1_2020_2025.parquet"
m1_all.to_parquet(out_path)
print(f"Saved {out_path}: {len(m1_all):,} bars")
print(f"Date range: {m1_all.index.min()} -> {m1_all.index.max()}")
print(f"Avg spread: {m1_all['spread'].mean()*1e4:.2f} pips | median: {m1_all['spread'].median()*1e4:.2f} pips")
