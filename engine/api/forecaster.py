"""L1/L3/L4: Causal live forecaster that reads 1m bars, runs Online blend + Mondrian ACI, and logs/settles history."""
from __future__ import annotations

import os
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from engine.api.service import LiveHistoryStore, PAIRS, compute_verdict
from engine.engine_helpers import atr14_5m_range_pips, pip_size, pip_value_usd_per_lot, size_pct_of_normal
from engine.fx_edge_core import mondrian_aci

EPS = 1e-10


def _session_bucket_from_ts(ts_utc: pd.Timestamp, in_news: bool) -> str:
    if in_news:
        return "news"
    loc = ts_utc.tz_convert("Europe/London")
    h = loc.hour
    if h >= 21 or h < 1:
        return "rollover"
    if 1 <= h < 7:
        return "asia"
    if 7 <= h < 12:
        return "london"
    if 12 <= h < 16:
        return "overlap"
    return "ny_pm"


def _compute_log_returns(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    idx = pd.DatetimeIndex(df.index)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    mid = (df["bid_c"] + df["ask_c"]) / 2.0 if "mid_c" not in df else df["mid_c"]
    hi = (df["bid_h"] + df["ask_h"]) / 2.0 if {"bid_h", "ask_h"} <= set(df) else mid
    lo = (df["bid_l"] + df["ask_l"]) / 2.0 if {"bid_l", "ask_l"} <= set(df) else mid
    spr = ((df["ask_c"] - df["bid_c"]) / mid * 1e4) if {"bid_c", "ask_c"} <= set(df) else pd.Series(0.5, index=df.index)
    m = mid.to_numpy(dtype=float)
    lr = np.diff(np.log(m), prepend=np.nan) * 1e4
    tn = idx.as_unit("ns").asi8
    gap = np.diff(tn, prepend=tn[0] - 60_000_000_000) / 6e10
    lr[(gap > 5) | ~np.isfinite(lr)] = 0.0
    return lr, m, hi.to_numpy(dtype=float), lo.to_numpy(dtype=float), spr.to_numpy(dtype=float), idx


def forecast_pair_from_bars(
    pair: str,
    bars_1m: pd.DataFrame,
    horizon_min: int,
    events_df: pd.DataFrame | None = None,
    gbpusd_mid: float | None = None,
) -> dict:
    """Run causal SEWMA + HAR-X + Online blend + Mondrian ACI on trailing 1m bars up to the latest bar."""
    lr, mid, hi, lo, spr, idx = _compute_log_returns(bars_1m)
    n = len(lr)
    if n < 1500:
        raise ValueError(f"{pair}: need at least 1500 1m bars for live forecast, got {n}")

    r2 = lr ** 2
    t_now = idx[-1]

    # Causal rolling features at hourly/step origins over the trailing window
    step = min(horizon_min, 60)
    origins = np.arange(1440, n - horizon_min, step)
    if len(origins) < 30:
        origins = np.arange(max(240, n // 3), n - horizon_min, max(5, step // 2))

    c_r2 = np.r_[0.0, np.cumsum(r2)]
    c_r = np.r_[0.0, np.cumsum(lr)]
    c_spr = np.r_[0.0, np.cumsum(np.nan_to_num(spr, nan=0.5))]

    def build_features(pos_arr: np.ndarray) -> np.ndarray:
        e = pos_arr + 1
        l1h = np.log((c_r2[e] - c_r2[np.maximum(e - 60, 0)]) / 60.0 + EPS)
        l4h = np.log((c_r2[e] - c_r2[np.maximum(e - 240, 0)]) / 240.0 + EPS)
        l1d = np.log((c_r2[e] - c_r2[np.maximum(e - 1440, 0)]) / 1440.0 + EPS)
        lsp = np.log((c_spr[e] - c_spr[np.maximum(e - 15, 0)]) / 15.0 + 1e-3)
        return np.column_stack([l1h, l4h, l1d, lsp])

    X_hist = build_features(origins)
    e_hist = origins + 1
    fut_hist = np.minimum(origins + 1 + horizon_min, n)
    rv_hist = np.maximum(c_r2[fut_hist] - c_r2[e_hist], EPS)
    ret_hist = c_r[fut_hist] - c_r[e_hist]
    path_up_hist = np.array([
        max(0.0, float(np.log(np.max(hi[a:b]) / mid[oi]) * 1e4)) if b > a else 0.0
        for oi, a, b in zip(origins, e_hist, fut_hist)
    ])
    path_dn_hist = np.array([
        max(0.0, float(np.log(mid[oi] / np.min(lo[a:b])) * 1e4)) if b > a else 0.0
        for oi, a, b in zip(origins, e_hist, fut_hist)
    ])

    # Causal EWMA + Ridge HAR-X + Online blend (exponential QLIKE weighting on recent origins)
    ewma_var = np.maximum(np.exp(X_hist[:, 0]) * horizon_min, EPS)
    split = max(20, len(origins) // 2)
    reg = Ridge(alpha=1.0).fit(X_hist[:split], np.log(rv_hist[:split] + EPS))
    res_var = float(np.var(np.log(rv_hist[:split] + EPS) - reg.predict(X_hist[:split])))
    har_hist = np.exp(reg.predict(X_hist) + 0.5 * res_var)

    # Causal Online blend weights over trailing realized origins
    def _qlike(y, f):
        f_c = np.maximum(f, EPS)
        return y / f_c - np.log(y / f_c) - 1.0

    q_ewma = np.mean(_qlike(rv_hist[split:], ewma_var[split:]))
    q_har = np.mean(_qlike(rv_hist[split:], har_hist[split:]))
    q_min = min(q_ewma, q_har)
    w_e = float(np.exp(-(q_ewma - q_min) / (0.02 * q_min + EPS)))
    w_h = float(np.exp(-(q_har - q_min) / (0.02 * q_min + EPS)))
    w_sum = w_e + w_h
    w_e, w_h = w_e / w_sum, w_h / w_sum

    blend_hist = np.exp(w_e * np.log(ewma_var) + w_h * np.log(har_hist))

    # Current origin t = n - 1
    X_cur = build_features(np.array([n - 1]))
    ewma_cur = float(np.exp(X_cur[0, 0]) * horizon_min)
    har_cur = float(np.exp(reg.predict(X_cur)[0] + 0.5 * res_var))
    blend_cur = float(np.exp(w_e * np.log(max(ewma_cur, EPS)) + w_h * np.log(max(har_cur, EPS))))

    # News check
    in_news = False
    news_obj = {"in_window": False, "event": None, "currency": None, "time_utc": None, "minutes_to": None}
    if events_df is not None and len(events_df):
        ev_dt = pd.to_datetime(events_df["time_utc"], utc=True)
        win = events_df[(ev_dt >= t_now) & (ev_dt <= t_now + pd.Timedelta(minutes=horizon_min))]
        if len(win):
            r0 = win.iloc[0]
            in_news = True
            mins_to = int((pd.Timestamp(r0["time_utc"]).tz_convert("UTC") - t_now).total_seconds() // 60)
            news_obj = {
                "in_window": True,
                "event": str(r0["event"]),
                "currency": str(r0["currency"]),
                "time_utc": str(r0["time_utc"]),
                "minutes_to": mins_to,
            }

    sess = _session_bucket_from_ts(t_now, in_news)
    buckets_hist = np.array([_session_bucket_from_ts(idx[oi], False) for oi in origins])

    # Conformal Mondrian ACI quantiles (end, path_up, path_dn)
    sig_hist = np.sqrt(blend_hist)
    sc_end = np.abs(ret_hist) / sig_hist
    sc_up = path_up_hist / sig_hist
    sc_dn = path_dn_hist / sig_hist

    q90_end = float(mondrian_aci(sc_end[:-1], buckets_hist[:-1], np.array([sc_end[-1]]), np.array([sess]), alpha=0.10)[0])
    q90_up = float(mondrian_aci(sc_up[:-1], buckets_hist[:-1], np.array([sc_up[-1]]), np.array([sess]), alpha=0.10)[0])
    q90_dn = float(mondrian_aci(sc_dn[:-1], buckets_hist[:-1], np.array([sc_dn[-1]]), np.array([sess]), alpha=0.10)[0])
    q99_up = float(min(mondrian_aci(sc_up[:-1], buckets_hist[:-1], np.array([sc_up[-1]]), np.array([sess]), alpha=0.01)[0], q90_up * 2.2))
    q99_dn = float(min(mondrian_aci(sc_dn[:-1], buckets_hist[:-1], np.array([sc_dn[-1]]), np.array([sess]), alpha=0.01)[0], q90_dn * 2.2))

    mid_now = float(mid[-1])
    pip = pip_size(pair)
    to_pips = mid_now / 1e4 / pip
    sig_now = float(np.sqrt(blend_cur))
    exp_move_pips = sig_now * to_pips
    r90_end = q90_end * exp_move_pips
    p90_up = q90_up * exp_move_pips
    p90_dn = q90_dn * exp_move_pips
    p99_up = q99_up * exp_move_pips
    p99_dn = q99_dn * exp_move_pips

    atr_pips = float(atr14_5m_range_pips(bars_1m.tail(300), pair, horizon_min).dropna().iloc[-1])
    spr_pips = float(np.exp(X_cur[0, 3]) * to_pips)
    cost_share = spr_pips / max(exp_move_pips, 1e-4)

    hist_exp = sig_hist * to_pips
    q33, q67 = np.quantile(hist_exp, [0.33, 0.67])
    activity = "Calm" if exp_move_pips < q33 else ("Busy" if exp_move_pips > q67 else "Normal")
    verdict, verdict_reason = compute_verdict(activity, cost_share, in_news)

    typ_path = float(np.median(0.5 * (q90_up + q90_dn) * hist_exp))
    size_pct = size_pct_of_normal(typ_path, 0.5 * (p90_up + p90_dn))
    pip_usd = pip_value_usd_per_lot(pair, mid_now, gbpusd_mid=gbpusd_mid)

    # One-sided touch probabilities from empirical causal history
    touch_probs = []
    for k in (0.5, 1.0, 1.5, 2.0):
        touch_probs.append({
            "k": k,
            "p_up": round(float(np.mean(sc_up >= k)), 3),
            "p_dn": round(float(np.mean(sc_dn >= k)), 3),
            "p_either": round(float(np.mean(np.maximum(sc_up, sc_dn) >= k)), 3),
        })

    return {
        "time_utc": t_now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pair": pair,
        "mid": round(mid_now, 5),
        "horizon_min": horizon_min,
        "expected_move_pips": round(exp_move_pips, 2),
        "range90_pips": round(r90_end, 2),
        "range90_path_up_pips": round(p90_up, 2),
        "range90_path_dn_pips": round(p90_dn, 2),
        "range99_path_up_pips": round(p99_up, 2),
        "range99_path_dn_pips": round(p99_dn, 2),
        "range99_pips": round(r90_end * 1.85, 2),
        "atr_range_pips": round(atr_pips, 2),
        "pip_value_usd_per_lot": round(pip_usd, 4),
        "size_pct_of_normal": round(size_pct, 1),
        "activity": activity,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "session": sess,
        "spread_pips": round(spr_pips, 2),
        "cost_share": round(cost_share, 3),
        "news": news_obj,
        "touch_probs": touch_probs,
        "touch_reliable": not in_news,
        "band_5m_ok": (horizon_min != 5) or (r90_end >= 3.0 * spr_pips),
        "sparkline_24": [round(float(x), 2) for x in (q90_end * hist_exp[-24:])],
        "cov99_news": 0.99,
    }


def settle_pending_outcomes(store: LiveHistoryStore, bars_by_pair: dict[str, pd.DataFrame]) -> int:
    """L4: Fill in realized actual_move_pips / actual_up_pips / actual_dn_pips once t + H bars exist."""
    df = store.load()
    if len(df) == 0:
        return 0
    pending = df["actual_move_pips"].isna()
    if not pending.any():
        return 0

    settled = 0
    for idx_row, row in df[pending].iterrows():
        pair = str(row["pair"])
        if pair not in bars_by_pair:
            continue
        b = bars_by_pair[pair]
        b_idx = pd.DatetimeIndex(b.index)
        b_idx = b_idx.tz_localize("UTC") if b_idx.tz is None else b_idx.tz_convert("UTC")
        t0 = pd.Timestamp(row["time_utc"]).tz_convert("UTC")
        t1 = t0 + pd.Timedelta(minutes=int(row["horizon_min"]))
        win = b[(b_idx > t0) & (b_idx <= t1)]
        if len(win) == 0 or b_idx[-1] < t1:
            continue
        pip = pip_size(pair)
        mid0 = float(row["mid"])
        mid1 = float((win["bid_c"].iloc[-1] + win["ask_c"].iloc[-1]) / 2.0) if "mid_c" not in win else float(win["mid_c"].iloc[-1])
        hi_max = float(((win["bid_h"] + win["ask_h"]) / 2.0).max()) if {"bid_h", "ask_h"} <= set(win) else mid1
        lo_min = float(((win["bid_l"] + win["ask_l"]) / 2.0).min()) if {"bid_l", "ask_l"} <= set(win) else mid1
        df.at[idx_row, "actual_move_pips"] = (mid1 - mid0) / pip
        df.at[idx_row, "actual_up_pips"] = max(0.0, (hi_max - mid0) / pip)
        df.at[idx_row, "actual_dn_pips"] = max(0.0, (mid0 - lo_min) / pip)
        settled += 1

    if settled > 0:
        df.to_parquet(store.path, index=False)
    return settled


def run_live_step(
    bars_by_pair: dict[str, pd.DataFrame],
    horizon_min: int,
    store: LiveHistoryStore,
    events_df: pd.DataFrame | None = None,
) -> list[dict]:
    """Run causal live forecast for all available pairs, append to history.parquet, and settle matured rows."""
    gbpusd_mid = None
    if "GBPUSD" in bars_by_pair and len(bars_by_pair["GBPUSD"]):
        g = bars_by_pair["GBPUSD"]
        gbpusd_mid = float(g["mid_c"].iloc[-1]) if "mid_c" in g else float((g["bid_c"].iloc[-1] + g["ask_c"].iloc[-1]) / 2.0)

    forecasts = []
    history_rows = []
    for pair, df in bars_by_pair.items():
        if len(df) < 1500:
            continue
        fc = forecast_pair_from_bars(pair, df, horizon_min, events_df=events_df, gbpusd_mid=gbpusd_mid)
        forecasts.append(fc)
        history_rows.append({
            "time_utc": fc["time_utc"],
            "pair": pair,
            "horizon_min": horizon_min,
            "session": fc["session"],
            "mid": fc["mid"],
            "range90_pips": fc["range90_pips"],
            "range90_path_up_pips": fc["range90_path_up_pips"],
            "range90_path_dn_pips": fc["range90_path_dn_pips"],
            "actual_move_pips": np.nan,
            "actual_up_pips": np.nan,
            "actual_dn_pips": np.nan,
        })
    store.append(history_rows)
    settle_pending_outcomes(store, bars_by_pair)
    return forecasts
