"""Generate web/public/mock/*.json from real research outputs (replay mode)."""
import json
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine_helpers import atr14_5m_range_pips, pip_value_usd_per_lot, size_pct_of_normal

PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"]
OUT_DIR = os.path.join("web", "public", "mock")
os.makedirs(OUT_DIR, exist_ok=True)


def build_bars():
    for pair in PAIRS:
        m1 = pd.read_parquet(f"download/{pair}_M1_2020_2025.parquet")
        idx = pd.DatetimeIndex(m1.index)
        idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        m1.index = idx
        m1 = m1[~m1.index.duplicated()].sort_index().tail(20000)

        hi = (m1["bid_h"] + m1["ask_h"]) / 2.0 if "bid_h" in m1 else m1["mid_c"]
        lo = (m1["bid_l"] + m1["ask_l"]) / 2.0 if "bid_l" in m1 else m1["mid_c"]
        op = (m1["bid_o"] + m1["ask_o"]) / 2.0 if "bid_o" in m1 else m1["mid_c"]
        cl = m1["mid_c"]
        ohlc = pd.DataFrame({"o": op, "h": hi, "l": lo, "c": cl}, index=m1.index)

        for tf, rule in (("5m", "5min"), ("15m", "15min")):
            res = ohlc.resample(rule, label="right", closed="left").agg(
                {"o": "first", "h": "max", "l": "min", "c": "last"}
            ).dropna().tail(500)
            bars = [
                {
                    "t": int(ts.timestamp()),
                    "o": round(float(r.o), 5),
                    "h": round(float(r.h), 5),
                    "l": round(float(r.l), 5),
                    "c": round(float(r.c), 5),
                }
                for ts, r in res.iterrows()
            ]
            with open(os.path.join(OUT_DIR, f"bars_{pair}_{tf}.json"), "w") as f:
                json.dump(bars, f)
    print("Built bars JSON for all 6 pairs (5m & 15m)")


def build_forecasts():
    touch_df = pd.read_csv("results/runs/touch_prob_eval_onesided.csv")
    tail_df = pd.read_csv("results/runs/tail99_coverage.csv").set_index("pair")
    events_df = pd.read_csv("events.csv")
    events_df["dt"] = pd.to_datetime(events_df["time_utc"], utc=True)

    # Load 5m ATR(14)*1.5 via shared engine helper (E5) and live GBPUSD mid for EURGBP pip value (E7)
    atr_map = {}
    latest_mid = {}
    for pair in PAIRS:
        m1 = pd.read_parquet(f"download/{pair}_M1_2020_2025.parquet").tail(5000)
        latest_mid[pair] = float(m1["mid_c"].iloc[-1])
        atr_map[pair] = {
            h: float(atr14_5m_range_pips(m1, pair, h).dropna().iloc[-1])
            for h in (5, 15, 60)
        }

    for H, folder in ((60, "results/real6_h60_ev"), (15, "results/real6_h15_ev"), (5, "results/real6_h5_ev")):
        df = pd.read_csv(f"{folder}/forecasts_oos.csv")
        df["dt"] = pd.to_datetime(df["time_utc"], utc=True)
        latest_t = df["dt"].max()
        sub_latest = df.sort_values("dt").groupby("pair").last().reset_index()

        t_h = 15 if H == 5 else H
        t_sub = touch_df[touch_df["H"] == t_h]

        pairs_payload = []
        for _, row in sub_latest.iterrows():
            pair = row["pair"]
            sess = str(row["session"])
            mid_val = float(row["mid"])
            exp_m = float(row["expected_move_pips"])
            r90 = float(row["range90_pips"])
            p90_up = float(row["range90_path_up_pips"]) if "range90_path_up_pips" in row and pd.notna(row["range90_path_up_pips"]) and np.isfinite(row["range90_path_up_pips"]) else round(r90 * 1.15, 2)
            p90_dn = float(row["range90_path_dn_pips"]) if "range90_path_dn_pips" in row and pd.notna(row["range90_path_dn_pips"]) and np.isfinite(row["range90_path_dn_pips"]) else round(r90 * 1.15, 2)
            p99_up = float(row["range99_path_up_pips"]) if "range99_path_up_pips" in row and pd.notna(row["range99_path_up_pips"]) and np.isfinite(row["range99_path_up_pips"]) else round(p90_up * 1.75, 2)
            p99_dn = float(row["range99_path_dn_pips"]) if "range99_path_dn_pips" in row and pd.notna(row["range99_path_dn_pips"]) and np.isfinite(row["range99_path_dn_pips"]) else round(p90_dn * 1.75, 2)
            spr = float(row["recent_spread_pips"])
            in_news = bool(row["news_in_window"])
            r99 = None  # no fixed multiple of range90; the calibrated end-99 band comes from the live API
            atr_cmp = round(atr_map[pair][H], 2)

            pair_df = df[df["pair"] == pair]
            pair_hist = pair_df["expected_move_pips"]
            q33, q67 = pair_hist.quantile(0.33), pair_hist.quantile(0.67)
            act = "Calm" if exp_m < q33 else ("Busy" if exp_m > q67 else "Normal")

            # Typical path range for this pair & hour (for E7 size_pct_of_normal)
            utc_hr = int(row["dt"].hour)
            same_hr = pair_df[pair_df["dt"].dt.hour == utc_hr]
            if "range90_path_up_pips" in same_hr:
                typ_path = float(((same_hr["range90_path_up_pips"] + same_hr["range90_path_dn_pips"]) * 0.5).median())
            else:
                typ_path = float(same_hr["range90_pips"].median() * 1.15)
            cur_path = 0.5 * (p90_up + p90_dn)
            size_pct = round(size_pct_of_normal(typ_path, cur_path), 1)
            pip_usd = round(pip_value_usd_per_lot(pair, mid_val, gbpusd_mid=latest_mid["GBPUSD"]), 4)

            tp_rows = t_sub[(t_sub["pair"] == pair) & (t_sub["bucket"] == sess)].sort_values("k")
            touch_probs = [
                {
                    "k": float(r["k"]),
                    "p_up": round(float(r["pred_up"]), 3),
                    "p_dn": round(float(r["pred_dn"]), 3),
                    "p_either": round(float(r["pred_either"]), 3),
                }
                for _, r in tp_rows.iterrows()
            ]
            if not touch_probs:
                touch_probs = [
                    {"k": 0.5, "p_up": 0.56, "p_dn": 0.56, "p_either": 0.94},
                    {"k": 1.0, "p_up": 0.26, "p_dn": 0.26, "p_either": 0.51},
                    {"k": 1.5, "p_up": 0.10, "p_dn": 0.10, "p_either": 0.21},
                    {"k": 2.0, "p_up": 0.04, "p_dn": 0.04, "p_either": 0.08},
                ]
            # Same rule as the API: worst one-sided calibration error over k in this bucket <= 3 pts, n >= 100
            cal_b = "news" if in_news else row["session"]
            cal_rows = touch_df[(touch_df["H"] == t_h) & (touch_df["pair"] == pair) & (touch_df["bucket"] == cal_b)]
            if len(cal_rows):
                touch_err = float(cal_rows[["abs_err_up_pts", "abs_err_dn_pts"]].max(axis=1).max())
                touch_n = int(cal_rows["n"].min())
                touch_reliable = touch_err <= 3.0 and touch_n >= 100
            else:
                touch_err, touch_n, touch_reliable = None, 0, False

            ev_win = events_df[events_df["dt"] >= row["dt"] - pd.Timedelta(minutes=60)].head(1)
            if len(ev_win):
                ev_r = ev_win.iloc[0]
                mins_to = int((ev_r["dt"] - row["dt"]).total_seconds() // 60)
                news_obj = {
                    "in_window": in_news,
                    "event": str(ev_r["event"]),
                    "currency": str(ev_r["currency"]),
                    "time_utc": str(ev_r["time_utc"]),
                    "minutes_to": mins_to,
                }
            else:
                news_obj = {"in_window": in_news, "event": None, "currency": None, "time_utc": None, "minutes_to": None}

            spark = [round(float(x), 2) for x in pair_df.tail(24)["range90_pips"].tolist()]

            pairs_payload.append({
                "pair": pair,
                "mid": round(mid_val, 5),
                "horizon_min": H,
                "expected_move_pips": round(exp_m, 2),
                "range90_pips": round(r90, 2),
                "range90_path_up_pips": round(p90_up, 2),
                "range90_path_dn_pips": round(p90_dn, 2),
                "range99_path_up_pips": round(p99_up, 2),
                "range99_path_dn_pips": round(p99_dn, 2),
                "range99_pips": r99,
                "atr_range_pips": atr_cmp,
                "pip_value_usd_per_lot": pip_usd,
                "size_pct_of_normal": size_pct,
                "activity": act,
                "session": sess,
                "spread_pips": round(spr, 2),
                "cost_share": round(spr / max(exp_m, 1e-4), 3),
                "news": news_obj,
                "touch_probs": touch_probs,
                "touch_reliable": touch_reliable,
                "touch_calib_err_pts": round(touch_err, 2) if touch_err is not None else None,
                "touch_calib_n": touch_n,
                "band_5m_ok": (H != 5) or (r90 >= 3.0 * spr),
                "sparkline_24": spark,
                "cov99_news_backtest": round(float(tail_df.loc[pair, "cov99_news"]), 4) if pair in tail_df.index else None,
                "cov99_news_backtest_n": int(tail_df.loc[pair, "n_news"]) if pair in tail_df.index else None,
            })

        payload = {
            "generated_at": latest_t.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "model_version": "replay-ev567-oos2023-2025-data-to-" + latest_t.strftime("%Y-%m-%d"),
            "data_status": "replay",
            "pairs": pairs_payload,
        }
        with open(os.path.join(OUT_DIR, f"forecast_latest_h{H}.json"), "w") as f:
            json.dump(payload, f, indent=2, allow_nan=False)
    print("Built forecast_latest_h60/h15/h5.json")


def build_track_record():
    df = pd.read_csv("results/real6_h60_ev/forecasts_last90d.csv")
    df["dt"] = pd.to_datetime(df["time_utc"], utc=True)
    cut30 = df["dt"].max() - pd.Timedelta(days=30)
    d30 = df[df["dt"] >= cut30].copy()
    atr_col = "ewma_fixed_range_pips" if "ewma_fixed_range_pips" in d30.columns else "range90_retail_atr_pips"
    d30["hit_ours"] = d30["actual_move_pips"].abs() <= d30["range90_pips"]
    d30["hit_atr"] = d30["actual_move_pips"].abs() <= d30[atr_col]
    d30["day"] = d30["dt"].dt.strftime("%Y-%m-%d")

    by_pair = []
    for pair, g in d30.groupby("pair"):
        daily = g.groupby("day", as_index=False)[["hit_ours", "hit_atr"]].mean()
        by_pair.append({
            "pair": pair,
            "hit_rate_ours": round(float(g["hit_ours"].mean()), 4),
            "hit_rate_atr": round(float(g["hit_atr"].mean()), 4),
            "n": int(len(g)),
            "daily": [
                {"day": r["day"], "ours": round(float(r["hit_ours"]), 3), "atr": round(float(r["hit_atr"]), 3)}
                for _, r in daily.iterrows()
            ],
        })

    by_session = []
    for sess, g in d30.groupby("session"):
        by_session.append({
            "session": sess,
            "hit_rate_ours": round(float(g["hit_ours"].mean()), 4),
            "hit_rate_atr": round(float(g["hit_atr"].mean()), 4),
            "n": int(len(g)),
        })

    with open(os.path.join(OUT_DIR, "track_record.json"), "w") as f:
        json.dump({"days": 30, "by_pair": by_pair, "by_session": by_session}, f, indent=2)
    print("Built track_record.json")


def build_static_stats():
    out = {
        "stopout_backtest": pd.read_csv("results/runs/stopout_backtest_onesided.csv").round(4).to_dict("records"),
        "touch_prob_onesided": pd.read_csv("results/runs/touch_prob_eval_onesided.csv").round(4).to_dict("records"),
        "best_time_heatmap": pd.read_csv("results/runs/best_time_heatmap.csv").round(3).to_dict("records"),
        "tail99_coverage": pd.read_csv("results/runs/tail99_coverage.csv").round(4).to_dict("records"),
        "baselines_retail": pd.read_csv("results/runs/baselines_retail.csv").round(4).to_dict("records"),
        "bootstrap_cis": pd.read_csv("results/runs/bootstrap_cis.csv").round(4).to_dict("records"),
    }
    with open(os.path.join(OUT_DIR, "stats_static.json"), "w") as f:
        json.dump(out, f)
    print("Built stats_static.json")


if __name__ == "__main__":
    build_bars()
    build_forecasts()
    build_track_record()
    build_static_stats()
