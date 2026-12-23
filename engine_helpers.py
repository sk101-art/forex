"""Shared engine helpers for ATR(14)x1.5 5m (E5) and exact USD pip values / sizing (E7)."""
import numpy as np
import pandas as pd


def pip_size(pair: str) -> float:
    return 0.01 if "JPY" in pair.upper() else 0.0001


def atr14_5m_range_pips(bars_1m: pd.DataFrame, pair: str, horizon_min: int) -> pd.Series:
    """E5: Causal ATR(14) * 1.5 on 5-minute bars, scaled by sqrt(H / 5), in pips."""
    idx = pd.DatetimeIndex(bars_1m.index)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    df = bars_1m.copy()
    df.index = idx.as_unit("ns")
    hi = ((df["bid_h"] + df["ask_h"]) / 2.0) if {"bid_h", "ask_h"} <= set(df) else df["mid_c"]
    lo = ((df["bid_l"] + df["ask_l"]) / 2.0) if {"bid_l", "ask_l"} <= set(df) else df["mid_c"]
    c = df["mid_c"] if "mid_c" in df else (df["bid_c"] + df["ask_c"]) / 2.0

    m5 = (
        pd.DataFrame({"h": hi, "l": lo, "c": c})
        .resample("5min", label="right", closed="left")
        .agg({"h": "max", "l": "min", "c": "last"})
        .dropna()
    )
    prev_c = m5["c"].shift(1)
    tr = pd.concat(
        [m5["h"] - m5["l"], (m5["h"] - prev_c).abs(), (m5["l"] - prev_c).abs()],
        axis=1,
    ).max(axis=1)
    atr14 = tr.rolling(14).mean()
    scale = np.sqrt(horizon_min / 5.0)
    return (1.5 * atr14 * scale / pip_size(pair)).rename("atr_range_pips")


def pip_value_usd_per_lot(pair: str, pair_mid: float, gbpusd_mid: float | None = None) -> float:
    """E7: Exact USD value of 1 pip per 100,000-unit standard lot."""
    p = pair.upper()
    if p in ("EURUSD", "GBPUSD", "AUDUSD"):
        return 10.0
    if p == "USDJPY":
        return 1000.0 / float(pair_mid)
    if p == "USDCHF":
        return 10.0 / float(pair_mid)
    if p == "EURGBP":
        if gbpusd_mid is None or gbpusd_mid <= 0:
            raise ValueError("gbpusd_mid is required to compute EURGBP pip value in USD")
        return 10.0 * float(gbpusd_mid)
    raise ValueError(f"Unsupported pair: {pair}")


def size_pct_of_normal(typical_path_range_pips: float, current_path_range_pips: float) -> float:
    """E7: Percentage of normal position size (100 * typical / current) at constant dollar risk."""
    if current_path_range_pips <= 0:
        return 100.0
    return float(100.0 * typical_path_range_pips / current_path_range_pips)
