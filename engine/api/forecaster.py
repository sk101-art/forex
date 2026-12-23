"""L1/L3/L4: Causal live forecaster that reads 1m bars, runs Online blend + Mondrian ACI, and logs/settles history."""
from __future__ import annotations

import os
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from engine.api.service import LiveHistoryStore, PAIRS, compute_verdict
from engine.engine_helpers import atr14_5m_range_pips, pip_size, pip_value_usd_per_lot, size_pct_of_normal
from engine.fx_vol_lab import (
    SESSION_NAMES,
    fit_and_forecast_from_series,
    mondrian_aci,
    session_bucket,
)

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


def _bars_to_series(bars_1m: pd.DataFrame) -> tuple[pd.Series, pd.Series | None, pd.Series | None, pd.Series | None]:
    df = bars_1m.copy()
    if "time_utc" in df.columns:
        df["time_utc"] = pd.to_datetime(df["time_utc"], utc=True)
        df = df.set_index("time_utc")
    else:
        df.index = pd.to_datetime(df.index, utc=True)
    df = df.sort_index()
    mid = df["mid_c"] if "mid_c" in df.columns else (df["bid_c"] + df["ask_c"]) / 2.0
    spr = None
    if "spread" in df.columns:
        spr = (df["spread"] / mid) * 1e4
    elif "ask_c" in df.columns and "bid_c" in df.columns:
        spr = ((df["ask_c"] - df["bid_c"]) / mid) * 1e4
    hi = df["high"] if "high" in df.columns else (df["bid_h"] if "bid_h" in df.columns else mid)
    lo = df["low"] if "low" in df.columns else (df["bid_l"] if "bid_l" in df.columns else mid)
    return mid.astype(float), (spr.astype(float) if spr is not None else None), hi.astype(float), lo.astype(float)


def forecast_panel_from_bars(
    bars_by_pair: dict[str, pd.DataFrame],
    horizon_min: int,
    events_df: pd.DataFrame | None = None,
    oos_start: str | pd.Timestamp | None = None,
) -> dict[str, dict]:
    """Run the exact fx_vol_lab.py 5-model Online blend + Mondrian ACI on trailing 1m bars."""
    pair_series = {}
    min_idx = None
    for pair, bars_1m in bars_by_pair.items():
        if len(bars_1m) < 1500:
            raise ValueError(f"{pair}: need at least 1500 1m bars for live forecast, got {len(bars_1m)}")
        mid, spr, hi, lo = _bars_to_series(bars_1m)
        pair_series[pair] = (mid, spr, hi, lo)
        if min_idx is None:
            min_idx = mid.index

    if oos_start is None:
        oos_start = min_idx[int(len(min_idx) * 0.7)]

    per_pair, use_news, live_out = fit_and_forecast_from_series(
        pair_series, oos_start=oos_start, H=horizon_min, events=events_df, include_live=True
    )

    gbpusd_mid = float(pair_series["GBPUSD"][0].iloc[-1]) if "GBPUSD" in pair_series else None

    out: dict[str, dict] = {}
    for pair, bars_1m in bars_by_pair.items():
        F, tr, te, fc, _ = per_pair[pair]
        lv = live_out[pair]
        Fl = lv["F_live"]
        t_now = Fl.index[0]
        mid_now = float(Fl["mid"].iloc[0])
        to_pips = mid_now / 1e4 / pip_size(pair)

        sig_now = float(np.sqrt(lv["rv_hat"]))
        exp_move_pips = sig_now * to_pips
        q90_end = float(lv["q90"])
        r90_end = q90_end * exp_move_pips

        cal = np.where(tr)[0][-2000:]
        sig_hist = np.sqrt(fc["Online blend"])
        sc_up = F["path_up_fwd"].to_numpy()[cal] / sig_hist[cal]
        sc_dn = F["path_dn_fwd"].to_numpy()[cal] / sig_hist[cal]
        sess_tr = session_bucket(F, use_news)
        sess_live = session_bucket(Fl, use_news)
        q90_up = float(mondrian_aci(sc_up, sess_tr[cal], np.zeros(1), sess_live, alpha=0.10)[0])
        q90_dn = float(mondrian_aci(sc_dn, sess_tr[cal], np.zeros(1), sess_live, alpha=0.10)[0])
        # 99% path and end quantiles: calibrated directly at alpha = 0.01 in the same bucket, no cap
        q99_up = float(mondrian_aci(sc_up, sess_tr[cal], np.zeros(1), sess_live, alpha=0.01)[0])
        q99_dn = float(mondrian_aci(sc_dn, sess_tr[cal], np.zeros(1), sess_live, alpha=0.01)[0])
        sc_end = np.abs(F["ret_fwd"].to_numpy()[cal]) / sig_hist[cal]
        q99_end = float(mondrian_aci(sc_end, sess_tr[cal], np.zeros(1), sess_live, alpha=0.01)[0])
        p90_up = q90_up * exp_move_pips
        p90_dn = q90_dn * exp_move_pips
        p99_up = q99_up * exp_move_pips
        p99_dn = q99_dn * exp_move_pips

        atr_pips = float(atr14_5m_range_pips(bars_1m.tail(300), pair, horizon_min).dropna().iloc[-1])
        spr_pips = float(np.exp(Fl["lspread"].iloc[0]) * to_pips)
        cost_share = spr_pips / max(exp_move_pips, 1e-4)

        in_news = bool(Fl["ev"].iloc[0] > 0)
        news_obj = {"in_window": False, "event": None, "currency": None, "time_utc": None, "minutes_to": None}
        if in_news and events_df is not None and len(events_df):
            ev_dt = pd.to_datetime(events_df["time_utc"], utc=True)
            win = events_df[(ev_dt >= t_now) & (ev_dt <= t_now + pd.Timedelta(minutes=horizon_min))]
            if len(win):
                r0 = win.iloc[0]
                mins_to = int((pd.Timestamp(r0["time_utc"]).tz_convert("UTC") - t_now).total_seconds() // 60)
                news_obj = {
                    "in_window": True,
                    "event": str(r0["event"]),
                    "currency": str(r0["currency"]),
                    "time_utc": str(r0["time_utc"]),
                    "minutes_to": mins_to,
                }

        hist_exp = sig_hist * to_pips
        q33, q67 = np.quantile(hist_exp, [0.33, 0.67])
        activity = "Calm" if exp_move_pips < q33 else ("Busy" if exp_move_pips > q67 else "Normal")
        verdict, verdict_reason = compute_verdict(activity, cost_share, in_news)

        typ_path = float(np.median(0.5 * (q90_up + q90_dn) * hist_exp))
        size_pct = size_pct_of_normal(typ_path, 0.5 * (p90_up + p90_dn))
        pip_usd = pip_value_usd_per_lot(pair, mid_now, gbpusd_mid=gbpusd_mid)

        touch_reliable, touch_err_pts, touch_n = touch_calibration_check(sc_up, sc_dn, sess_tr[cal], sess_live[0])
        cov99_bt, cov99_bt_n = backtest_cov99_news(pair)

        touch_probs = []
        for k in (0.5, 1.0, 1.5, 2.0):
            touch_probs.append({
                "k": k,
                "p_up": round(float(np.mean(sc_up >= k)), 3),
                "p_dn": round(float(np.mean(sc_dn >= k)), 3),
                "p_either": round(float(np.mean(np.maximum(sc_up, sc_dn) >= k)), 3),
            })

        out[pair] = {
            "time_utc": t_now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "pair": pair,
            "mid": round(mid_now, 5),
            "horizon_min": horizon_min,
            "expected_move_pips": round(exp_move_pips, 2),
            "range90_pips": round(r90_end, 2),
            "raw_expected_move_pips": exp_move_pips,
            "raw_range90_pips": r90_end,
            "components": lv["components"],
            "range90_path_up_pips": round(p90_up, 2),
            "range90_path_dn_pips": round(p90_dn, 2),
            "range99_path_up_pips": round(p99_up, 2),
            "range99_path_dn_pips": round(p99_dn, 2),
            "range99_pips": round(q99_end * exp_move_pips, 2),
            "atr_range_pips": round(atr_pips, 2),
            "pip_value_usd_per_lot": round(pip_usd, 4),
            "size_pct_of_normal": round(size_pct, 1),
            "activity": activity,
            "verdict": verdict,
            "verdict_reason": verdict_reason,
            "session": lv["session"],
            "spread_pips": round(spr_pips, 2),
            "cost_share": round(cost_share, 3),
            "news": news_obj,
            "touch_probs": touch_probs,
            "touch_reliable": touch_reliable,
            "touch_calib_err_pts": touch_err_pts,
            "touch_calib_n": touch_n,
            "band_5m_ok": (horizon_min != 5) or (r90_end >= 3.0 * spr_pips),
            "sparkline_24": [round(float(x), 2) for x in (q90_end * hist_exp[-24:])],
            "cov99_news_backtest": cov99_bt,
            "cov99_news_backtest_n": cov99_bt_n,
        }
    return out


TOUCH_KS = (0.5, 1.0, 1.5, 2.0)
TOUCH_MAX_ERR_PTS = 3.0
TOUCH_MIN_N = 100


def touch_calibration_check(sc_up, sc_dn, buckets, bucket_now) -> tuple[bool, float | None, int]:
    """Causal check of touch-probability calibration in the current bucket.

    Predict touch rates from the older half of the bucket's calibration window and compare them with
    what happened in the newer half. Reliable only if the worst error over k and both sides is at most
    3 percentage points and the newer half has at least 100 origins (the rule on the methodology page).
    """
    m = np.asarray(buckets) == bucket_now
    up, dn = np.asarray(sc_up)[m], np.asarray(sc_dn)[m]
    n = len(up)
    half = n // 2
    if n - half < TOUCH_MIN_N:
        return False, None, int(n - half)
    errs = []
    for k in TOUCH_KS:
        for s in (up, dn):
            errs.append(abs(np.mean(s[:half] >= k) - np.mean(s[half:] >= k)) * 100.0)
    err = float(max(errs))
    return err <= TOUCH_MAX_ERR_PTS, round(err, 2), int(n - half)


def backtest_cov99_news(pair: str) -> tuple[float | None, int | None]:
    """Measured 99% band coverage in news hours from the 2024-2025 backtest (tail_and_heatmap.py).

    This is a backtest figure, not live coverage; None if the results file is absent.
    """
    path = os.path.join(os.path.dirname(__file__), "..", "..", "results", "runs", "tail99_coverage.csv")
    if not os.path.exists(path):
        return None, None
    t = pd.read_csv(path)
    row = t[t["pair"] == pair]
    if row.empty:
        return None, None
    return round(float(row["cov99_news"].iloc[0]), 4), int(row["n_news"].iloc[0])


def forecast_pair_from_bars(
    pair: str,
    bars_1m: pd.DataFrame,
    horizon_min: int,
    events_df: pd.DataFrame | None = None,
    gbpusd_mid: float | None = None,
    oos_start: str | pd.Timestamp | None = None,
) -> dict:
    """Single-pair wrapper around forecast_panel_from_bars (calls fx_vol_lab.py directly)."""
    return forecast_panel_from_bars(
        {pair: bars_1m}, horizon_min=horizon_min, events_df=events_df, oos_start=oos_start
    )[pair]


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
    eligible = {pair: df for pair, df in bars_by_pair.items() if len(df) >= 1500}
    if not eligible:
        return []
    panel_fc = forecast_panel_from_bars(eligible, horizon_min, events_df=events_df)
    forecasts = []
    history_rows = []
    for pair, fc in panel_fc.items():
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
