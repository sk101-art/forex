"""Shared fixtures.

`eurusd_m1` returns real Dukascopy EURUSD 1-minute bars when `download/` exists,
otherwise deterministic synthetic bars with the same schema, so CI exercises the
same code paths instead of silently skipping.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd
import pytest

REAL_PQ = "download/EURUSD_M1_2020_2025.parquet"


def make_synthetic_m1(start: str = "2024-01-01", end: str = "2024-02-15", seed: int = 7) -> pd.DataFrame:
    """Weekday-only 1m bid/ask bars with intraday seasonality and volatility clustering."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end, freq="1min", tz="UTC", inclusive="left")
    idx = idx[~((idx.dayofweek == 5) | ((idx.dayofweek == 6) & (idx.hour < 22)) | ((idx.dayofweek == 4) & (idx.hour >= 22)))]
    n = len(idx)
    hour = idx.hour.to_numpy() + idx.minute.to_numpy() / 60.0
    season = 0.6 + 0.8 * np.exp(-((hour - 14.0) ** 2) / 8.0) + 0.4 * np.exp(-((hour - 8.5) ** 2) / 4.0)
    # GARCH-like clustering on log-vol
    lv = np.zeros(n)
    eps = rng.standard_normal(n)
    for i in range(1, n):
        lv[i] = 0.995 * lv[i - 1] + 0.07 * eps[i]
    sig = 0.6e-4 * season * np.exp(lv)
    ret = sig * rng.standard_normal(n)
    mid = 1.10 * np.exp(np.cumsum(ret))
    wig = np.abs(rng.standard_normal((n, 2))) * sig[:, None] * mid[:, None] * 0.8
    half = 0.4e-4 * mid * (1.0 + 0.5 * (hour < 1).astype(float))
    o = np.r_[mid[0], mid[:-1]]
    h = np.maximum(o, mid) + wig[:, 0]
    l = np.minimum(o, mid) - wig[:, 1]
    df = pd.DataFrame(
        {
            "bid_o": o - half, "bid_h": h - half, "bid_l": l - half, "bid_c": mid - half,
            "ask_o": o + half, "ask_h": h + half, "ask_l": l + half, "ask_c": mid + half,
        },
        index=idx,
    )
    df["mid_c"] = (df["bid_c"] + df["ask_c"]) / 2.0
    return df


@pytest.fixture(scope="session")
def eurusd_m1() -> pd.DataFrame:
    if os.path.exists(REAL_PQ):
        df = pd.read_parquet(REAL_PQ)
        idx = pd.DatetimeIndex(df.index)
        df.index = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        return df
    return make_synthetic_m1()
