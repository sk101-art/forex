import pandas as pd

PAIRS = ["GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"]


def load_side(path, prefix):
    df = pd.read_csv(path)
    df["ts"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True) + pd.Timedelta(minutes=1)
    df = df.set_index("ts").sort_index()
    rename = {
        "open": f"{prefix}_o",
        "high": f"{prefix}_h",
        "low": f"{prefix}_l",
        "close": f"{prefix}_c",
        "volume": f"{prefix}_v",
    }
    return df[[c for c in rename if c in df.columns]].rename(columns=rename)


for pair in PAIRS:
    p_low = pair.lower()
    bid_path = f"download/{p_low}-m1-bid-2020-01-01-2026-01-01.csv"
    ask_path = f"download/{p_low}-m1-ask-2020-01-01-2026-01-01.csv"
    out_path = f"download/{pair}_M1_2020_2025.parquet"

    bid = load_side(bid_path, "bid")
    ask = load_side(ask_path, "ask")
    m1 = bid.join(ask, how="inner").dropna()
    m1 = m1[~m1.index.duplicated(keep="last")].sort_index()
    m1["mid_c"] = (m1["bid_c"] + m1["ask_c"]) / 2.0
    m1["spread"] = m1["ask_c"] - m1["bid_c"]
    m1.index = pd.DatetimeIndex(m1.index).as_unit("ns")

    assert m1.index.is_monotonic_increasing, f"{pair}: timestamps not monotonic!"
    assert pd.DatetimeIndex(m1.index).tz is not None, f"{pair}: timestamps must be UTC!"

    m1.to_parquet(out_path)
    spr_bps = (m1["spread"] / m1["mid_c"]) * 1e4
    print(f"Saved {out_path}: {len(m1):,} bars | {m1.index.min().date()} -> {m1.index.max().date()} | "
          f"spread avg={spr_bps.mean():.2f} bps, med={spr_bps.median():.2f} bps")
