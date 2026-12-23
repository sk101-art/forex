"""Phase B.3: Causal rolling per-bucket touch-probability check for ±k * expected_move_pips."""
import os
import numpy as np
import pandas as pd

PAIRS = ["AUDUSD", "EURGBP", "EURUSD", "GBPUSD", "USDCHF", "USDJPY"]
KS = [0.5, 1.0, 1.5, 2.0]
SESSIONS = ["asia", "london", "overlap", "ny_pm", "rollover", "news"]
DAY_NS = 86_400_000_000_000


def eval_touch(H: int, folder: str, lookback_days: int = 365, min_obs: int = 100):
    oos = pd.read_csv(f"{folder}/forecasts_oos.csv")
    oos["ts_ns"] = pd.DatetimeIndex(pd.to_datetime(oos["time_utc"], utc=True)).as_unit("ns").asi8
    h_ns = H * 60_000_000_000
    win_ns = lookback_days * DAY_NS

    all_rows = []
    for pair in PAIRS:
        sub = oos[oos["pair"] == pair].sort_values("ts_ns").reset_index(drop=True)
        m1 = pd.read_parquet(f"download/{pair}_M1_2020_2025.parquet")
        idx = pd.DatetimeIndex(m1.index)
        idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        m1.index = idx.as_unit("ns")
        m1 = m1[~m1.index.duplicated()].sort_index()
        tn = m1.index.asi8
        hi = ((m1["bid_h"] + m1["ask_h"]) / 2.0).to_numpy() if "bid_h" in m1 else m1["mid_c"].to_numpy()
        lo = ((m1["bid_l"] + m1["ask_l"]) / 2.0).to_numpy() if "bid_l" in m1 else m1["mid_c"].to_numpy()
        pip = 0.01 if "JPY" in pair else 0.0001

        ts_o = sub["ts_ns"].to_numpy()
        mid_o = sub["mid"].to_numpy()
        exp_pips = sub["expected_move_pips"].to_numpy()
        sess = sub["session"].to_numpy()

        i0 = np.searchsorted(tn, ts_o, side="right")
        i1 = np.searchsorted(tn, ts_o + h_ns, side="right")
        max_exc = np.array([
            max(np.max(hi[a:b]) - m, m - np.min(lo[a:b])) / pip if b > a else np.nan
            for a, b, m in zip(i0, i1, mid_o)
        ])

        yr = pd.to_datetime(sub["time_utc"], utc=True).dt.year.to_numpy()
        valid = np.isfinite(max_exc) & (exp_pips > 0)
        te = (yr >= 2024) & valid
        ratio = max_exc / exp_pips

        for k in KS:
            touched = (ratio >= k).astype(float)
            for b in SESSIONS:
                mb = valid & (sess == b)
                mt = te & (sess == b)
                if not mt.any():
                    continue
                b_ts = ts_o[mb]
                b_y = touched[mb]
                cs = np.r_[0.0, np.cumsum(b_y)]

                t_te = ts_o[mt]
                end_idx = np.searchsorted(b_ts, t_te - h_ns, side="right")
                st_365 = np.searchsorted(b_ts, t_te - win_ns, side="left")
                st_idx = np.minimum(st_365, np.maximum(0, end_idx - min_obs))
                n_win = end_idx - st_idx
                # Fallback to all prior valid observations if bucket has <10 closed points
                pred_arr = np.where(n_win >= 10, (cs[end_idx] - cs[st_idx]) / np.maximum(n_win, 1), np.nan)
                ok = np.isfinite(pred_arr)
                if not ok.any():
                    continue

                pred_p = float(np.mean(pred_arr[ok]))
                act_p = float(np.mean(touched[mt][ok]))
                all_rows.append(dict(
                    H=H, pair=pair, k=k, bucket=b, n=int(ok.sum()),
                    pred_prob=pred_p, actual_rate=act_p,
                    abs_err_pts=abs(pred_p - act_p) * 100.0,
                    signed_err_pts=(pred_p - act_p) * 100.0,
                ))
    return pd.DataFrame(all_rows)


if __name__ == "__main__":
    os.makedirs("runs", exist_ok=True)
    df = pd.concat([eval_touch(60, "real6_h60_ev"), eval_touch(15, "real6_h15_ev")], ignore_index=True)
    df.to_csv("runs/touch_prob_eval_rolling.csv", index=False)
    for H in (60, 15):
        print(f"\n=== ROLLING TOUCH PROBABILITY CALIBRATION (H={H}m, 2024-2025 OOS, mean across 6 pairs) ===")
        piv = df[df["H"] == H].groupby(["bucket", "k"])[
            ["pred_prob", "actual_rate", "abs_err_pts"]
        ].mean().reset_index()
        print(piv.round(3).to_string(index=False))
        max_b = df[df["H"] == H].groupby("bucket")["abs_err_pts"].mean()
        print("Mean abs error (pts) by bucket:", max_b.round(2).to_dict())
