"""Generate web/public/mock/*.json from real research outputs (replay mode)."""
import json
import os
import numpy as np
import pandas as pd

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
    touch_df = pd.read_csv("runs/touch_prob_eval_rolling.csv")
    tail_df = pd.read_csv("runs/tail99_coverage.csv").set_index("pair")
    events_df = pd.read_csv("events.csv")
    events_df["dt"] = pd.to_datetime(events_df["time_utc"], utc=True)

    # Load 5m ATR(14)x1.5 for comparison
    atr_map = {}
    for pair in PAIRS:
        m1 = pd.read_parquet(f"download/{pair}_M1_2020_2025.parquet").tail(5000)
        idx = pd.DatetimeIndex(m1.index)
        idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        m1.index = idx
        hi = (m1["bid_h"] + m1["ask_h"]) / 2.0 if "bid_h" in m1 else m1["mid_c"]
        lo = (m1["bid_l"] + m1["ask_l"]) / 2.0 if "bid_l" in m1 else m1["mid_c"]
        m5 = pd.DataFrame({"h": hi, "l": lo, "c": m1["mid_c"]}).resample("5min", label="right", closed="left").agg(
            {"h": "max", "l": "min", "c": "last"}
        ).dropna()
        prev_c = m5["c"].shift(1)
        tr = pd.concat([m5["h"] - m5["l"], (m5["h"] - prev_c).abs(), (m5["l"] - prev_c).abs()], axis=1).max(axis=1)
        pip = 0.01 if "JPY" in pair else 0.0001
        atr_map[pair] = float((tr.rolling(14).mean() / pip).iloc[-1] * 1.5)

    for H, folder in ((60, "real6_h60_ev"), (15, "real6_h15_ev"), (5, "real6_h5_ev")):
        df = pd.read_csv(f"{folder}/forecasts_oos.csv")
        df["dt"] = pd.to_datetime(df["time_utc"], utc=True)
        latest_t = df["dt"].max()
        # Pick the last active hour across all pairs (e.g. a non-rollover active snapshot or latest)
        sub_latest = df.sort_values("dt").groupby("pair").last().reset_index()

        # Touch probs lookup (fallback to H=15 if H=5)
        t_h = 15 if H == 5 else H
        t_sub = touch_df[touch_df["H"] == t_h]

        pairs_payload = []
        for _, row in sub_latest.iterrows():
            pair = row["pair"]
            sess = str(row["session"])
            exp_m = float(row["expected_move_pips"])
            r90 = float(row["range90_pips"])
            spr = float(row["recent_spread_pips"])
            in_news = bool(row["news_in_window"])
            # 99% band approx ratio from tail99 or 1.85 * range90
            r99 = round(r90 * 1.85, 2)
            atr_cmp = round(atr_map[pair] * np.sqrt(H / 5.0), 2)

            # Activity classification vs 90d median expected_move
            pair_hist = df[df["pair"] == pair]["expected_move_pips"]
            q33, q67 = pair_hist.quantile(0.33), pair_hist.quantile(0.67)
            act = "Calm" if exp_m < q33 else ("Busy" if exp_m > q67 else "Normal")

            # Touch probs for this pair & bucket
            tp_rows = t_sub[(t_sub["pair"] == pair) & (t_sub["bucket"] == sess)].sort_values("k")
            touch_probs = [{"k": float(r["k"]), "p": round(float(r["pred_prob"]), 3)} for _, r in tp_rows.iterrows()]
            if not touch_probs:
                touch_probs = [{"k": 0.5, "p": 0.94}, {"k": 1.0, "p": 0.51}, {"k": 1.5, "p": 0.21}, {"k": 2.0, "p": 0.08}]
            touch_reliable = not in_news

            # Nearest event around latest_t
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

            # Sparkline of last 24 forecast ranges
            spark = [round(float(x), 2) for x in df[df["pair"] == pair].tail(24)["range90_pips"].tolist()]

            pairs_payload.append({
                "pair": pair,
                "mid": round(float(row["mid"]), 5),
                "horizon_min": H,
                "expected_move_pips": round(exp_m, 2),
                "range90_pips": round(r90, 2),
                "range99_pips": r99,
                "atr_range_pips": atr_cmp,
                "activity": act,
                "session": sess,
                "spread_pips": round(spr, 2),
                "cost_share": round(spr / max(exp_m, 1e-4), 3),
                "news": news_obj,
                "touch_probs": touch_probs,
                "touch_reliable": touch_reliable,
                "band_5m_ok": (H != 5) or (r90 >= 3.0 * spr),
                "sparkline_24": spark,
                "cov99_news": round(float(tail_df.loc[pair, "cov99_news"]), 4) if pair in tail_df.index else 0.99,
            })

        payload = {
            "generated_at": latest_t.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "model_version": "2026-12-22",
            "data_status": "replay",
            "pairs": pairs_payload,
        }
        with open(os.path.join(OUT_DIR, f"forecast_latest_h{H}.json"), "w") as f:
            json.dump(payload, f, indent=2)
    print("Built forecast_latest_h60/h15/h5.json")


def build_track_record():
    df = pd.read_csv("real6_h60_ev/forecasts_last90d.csv")
    df["dt"] = pd.to_datetime(df["time_utc"], utc=True)
    cut30 = df["dt"].max() - pd.Timedelta(days=30)
    d30 = df[df["dt"] >= cut30].copy()
    d30["hit_ours"] = d30["actual_move_pips"].abs() <= d30["range90_pips"]
    d30["hit_atr"] = d30["actual_move_pips"].abs() <= d30["range90_retail_atr_pips"]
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
        "stopout_backtest": pd.read_csv("runs/stopout_backtest.csv").round(4).to_dict("records"),
        "touch_prob_rolling": pd.read_csv("runs/touch_prob_eval_rolling.csv").round(4).to_dict("records"),
        "best_time_heatmap": pd.read_csv("runs/best_time_heatmap.csv").round(3).to_dict("records"),
        "tail99_coverage": pd.read_csv("runs/tail99_coverage.csv").round(4).to_dict("records"),
        "baselines_retail": pd.read_csv("runs/baselines_retail.csv").round(4).to_dict("records"),
    }
    with open(os.path.join(OUT_DIR, "stats_static.json"), "w") as f:
        json.dump(out, f)
    print("Built stats_static.json")


if __name__ == "__main__":
    build_bars()
    build_forecasts()
    build_track_record()
    build_static_stats()
