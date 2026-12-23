"""E1: Causal rolling one-sided (p_up, p_dn) and two-sided (p_either) touch-probability evaluation."""
import os
import numpy as np
import pandas as pd

PAIRS = ["AUDUSD", "EURGBP", "EURUSD", "GBPUSD", "USDCHF", "USDJPY"]
KS = [0.5, 1.0, 1.5, 2.0]
SESSIONS = ["asia", "london", "overlap", "ny_pm", "rollover", "news"]
DAY_NS = 86_400_000_000_000


def rolling_bucket_rates(
    ts_o: np.ndarray,
    sess: np.ndarray,
    valid: np.ndarray,
    te: np.ndarray,
    touched: np.ndarray,
    h_ns: int,
    win_ns: int,
    min_obs: int,
):
    """Causal rolling mean per bucket using only windows closed at or before origin t."""
    out = {}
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
        pred_arr = np.where(n_win >= 10, (cs[end_idx] - cs[st_idx]) / np.maximum(n_win, 1), np.nan)
        ok = np.isfinite(pred_arr)
        if not ok.any():
            continue
        out[b] = (
            int(ok.sum()),
            float(np.mean(pred_arr[ok])),
            float(np.mean(touched[mt][ok])),
        )
    return out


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
        up_exc = np.array([
            (np.max(hi[a:b]) - m) / pip if b > a else np.nan
            for a, b, m in zip(i0, i1, mid_o)
        ])
        dn_exc = np.array([
            (m - np.min(lo[a:b])) / pip if b > a else np.nan
            for a, b, m in zip(i0, i1, mid_o)
        ])
        either_exc = np.maximum(up_exc, dn_exc)

        yr = pd.to_datetime(sub["time_utc"], utc=True).dt.year.to_numpy()
        valid = np.isfinite(up_exc) & np.isfinite(dn_exc) & (exp_pips > 0)
        te = (yr >= 2024) & valid

        for k in KS:
            r_up = rolling_bucket_rates(ts_o, sess, valid, te, (up_exc / exp_pips >= k).astype(float), h_ns, win_ns, min_obs)
            r_dn = rolling_bucket_rates(ts_o, sess, valid, te, (dn_exc / exp_pips >= k).astype(float), h_ns, win_ns, min_obs)
            r_ei = rolling_bucket_rates(ts_o, sess, valid, te, (either_exc / exp_pips >= k).astype(float), h_ns, win_ns, min_obs)
            for b in SESSIONS:
                if b not in r_up or b not in r_dn or b not in r_ei:
                    continue
                n, pu, au = r_up[b]
                _, pdn, adn = r_dn[b]
                _, pe, ae = r_ei[b]
                all_rows.append(dict(
                    H=H, pair=pair, k=k, bucket=b, n=n,
                    pred_up=pu, actual_up=au, abs_err_up_pts=abs(pu - au) * 100.0,
                    pred_dn=pdn, actual_dn=adn, abs_err_dn_pts=abs(pdn - adn) * 100.0,
                    pred_either=pe, actual_either=ae, abs_err_either_pts=abs(pe - ae) * 100.0,
                ))
    return pd.DataFrame(all_rows)


if __name__ == "__main__":
    os.makedirs("results/runs", exist_ok=True)
    df = pd.concat([eval_touch(60, "results/real6_h60_ev"), eval_touch(15, "results/real6_h15_ev")], ignore_index=True)
    df.to_csv("results/runs/touch_prob_eval_onesided.csv", index=False)
    for H in (60, 15):
        print(f"\n=== E1 ONE-SIDED vs EITHER-SIDE TOUCH PROBABILITY (H={H}m, 2024-2025 OOS, mean across 6 pairs) ===")
        piv = df[df["H"] == H].groupby(["bucket", "k"])[
            ["pred_up", "actual_up", "pred_dn", "actual_dn", "pred_either", "actual_either", "abs_err_up_pts", "abs_err_dn_pts"]
        ].mean().reset_index()
        print(piv.round(3).to_string(index=False))
        print("Mean abs err up (pts):", df[df["H"] == H].groupby("bucket")["abs_err_up_pts"].mean().round(2).to_dict())
        print("Mean abs err dn (pts):", df[df["H"] == H].groupby("bucket")["abs_err_dn_pts"].mean().round(2).to_dict())
