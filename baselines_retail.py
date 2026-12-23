"""Phase B.2: Popular-indicator retail baselines vs Online blend + Mondrian ACI."""
import os
import numpy as np
import pandas as pd

PAIRS = ["AUDUSD", "EURGBP", "EURUSD", "GBPUSD", "USDCHF", "USDJPY"]
SESSIONS = ["asia", "london", "overlap", "ny_pm", "rollover", "news"]


def load_5m_indicators(pair: str):
    path = f"download/{pair}_M1_2020_2025.parquet"
    df = pd.read_parquet(path)
    idx = pd.DatetimeIndex(df.index)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    df.index = idx.as_unit("ns")
    df = df[~df.index.duplicated()].sort_index()

    pip = 0.01 if "JPY" in pair else 0.0001
    mid_h = (df["bid_h"] + df["ask_h"]) / 2.0 if "bid_h" in df else df["mid_c"]
    mid_l = (df["bid_l"] + df["ask_l"]) / 2.0 if "bid_l" in df else df["mid_c"]
    mid_c = df["mid_c"]

    m5 = pd.DataFrame({"h": mid_h, "l": mid_l, "c": mid_c}).resample("5min", label="right", closed="left").agg(
        {"h": "max", "l": "min", "c": "last"}
    ).dropna()

    prev_c = m5["c"].shift(1)
    tr = pd.concat([m5["h"] - m5["l"], (m5["h"] - prev_c).abs(), (m5["l"] - prev_c).abs()], axis=1).max(axis=1)
    atr14_pips = (tr.rolling(14).mean() / pip).to_numpy()
    bb_std_pips = (m5["c"].rolling(20).std(ddof=1) / pip).to_numpy()

    # Previous UTC day's H-L range in pips (strictly causal: shifted by 1 day)
    daily = pd.DataFrame({"h": mid_h, "l": mid_l}).resample("1D", label="right", closed="left").agg(
        {"h": "max", "l": "min"}
    ).dropna()
    prev_day_hl_pips = ((daily["h"] - daily["l"]) / pip).shift(1)
    # Map each 5m bar's date to previous UTC day's H-L
    m5_dates = m5.index.normalize()
    daily_map = pd.Series(prev_day_hl_pips.to_numpy(), index=daily.index.normalize())
    prev_hl = m5_dates.map(daily_map).to_numpy(dtype=float)

    return m5.index.as_unit("ns").asi8, atr14_pips, bb_std_pips, prev_hl


def summarize(hit: np.ndarray, half: np.ndarray, sess: np.ndarray):
    overall = float(np.nanmean(hit))
    by_s = {s: float(np.nanmean(hit[sess == s])) for s in SESSIONS if np.any(sess == s)}
    news_hr = by_s.get("news", np.nan)
    spread_pts = 100.0 * (max(by_s.values()) - min(by_s.values()))
    med_w = float(np.nanmedian(2.0 * half))
    return overall, news_hr, spread_pts, med_w


def eval_horizon(H: int, folder: str):
    oos = pd.read_csv(f"{folder}/forecasts_oos.csv")
    oos["ts_ns"] = pd.DatetimeIndex(pd.to_datetime(oos["time_utc"], utc=True)).as_unit("ns").asi8
    rows = []
    for pair in PAIRS:
        sub = oos[oos["pair"] == pair].copy()
        tn5, atr14, bb_std, prev_hl = load_5m_indicators(pair)
        pos = np.searchsorted(tn5, sub["ts_ns"].to_numpy(), side="right") - 1
        valid = pos >= 0
        sub = sub[valid].copy()
        pos = pos[valid]

        act = np.abs(sub["actual_move_pips"].to_numpy())
        sess = sub["session"].to_numpy()

        scale = np.sqrt(H / 5.0)
        baselines = {
            "Online blend + Mondrian": sub["range90_pips"].to_numpy(),
            "ATR(14)x1.5 (5m scaled)": 1.5 * atr14[pos] * scale,
            "BB(20,2) (5m scaled)": 2.0 * bb_std[pos] * scale,
            "Prev Day H-L (0.5x)": 0.5 * prev_hl[pos],
        }
        for name, half in baselines.items():
            ok = np.isfinite(half) & np.isfinite(act)
            ov, nw, sp, mw = summarize(act[ok] <= half[ok], half[ok], sess[ok])
            rows.append(dict(H=H, pair=pair, method=name, hit_rate=ov, news_hit=nw,
                             sess_spread_pts=sp, med_width_pips=mw))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    os.makedirs("runs", exist_ok=True)
    res = pd.concat([eval_horizon(60, "real6_h60_ev"), eval_horizon(15, "real6_h15_ev")], ignore_index=True)
    res.to_csv("runs/baselines_retail.csv", index=False)
    for H in (60, 15):
        print(f"\n=== RETAIL BASELINES (H={H}m, 2023-2025 OOS, mean across 6 pairs) ===")
        agg = res[res["H"] == H].groupby("method", sort=False)[
            ["hit_rate", "news_hit", "sess_spread_pts", "med_width_pips"]
        ].mean()
        print(agg.round(3).to_string())
