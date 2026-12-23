"""E2 & E3: One-sided noise stop-out backtest (with spread) & expected loss per 100 trades."""
import os
import numpy as np
import pandas as pd

PAIRS = ["AUDUSD", "EURGBP", "EURUSD", "GBPUSD", "USDCHF", "USDJPY"]
RISK_PER_TRADE_USD = 100.0


def run_stopout(H: int, folder: str):
    oos = pd.read_csv(f"{folder}/forecasts_oos.csv")
    oos["ts_ns"] = pd.DatetimeIndex(pd.to_datetime(oos["time_utc"], utc=True)).as_unit("ns").asi8
    oos["year"] = pd.to_datetime(oos["time_utc"], utc=True).dt.year

    rows = []
    for pair in PAIRS:
        sub = oos[oos["pair"] == pair].sort_values("ts_ns").reset_index(drop=True)
        m1 = pd.read_parquet(f"download/{pair}_M1_2020_2025.parquet")
        idx = pd.DatetimeIndex(m1.index)
        idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        m1.index = idx.as_unit("ns")
        m1 = m1[~m1.index.duplicated()].sort_index()
        tn = m1.index.asi8

        bid_c = m1["bid_c"].to_numpy()
        ask_c = m1["ask_c"].to_numpy()
        bid_l = m1["bid_l"].to_numpy() if "bid_l" in m1 else bid_c
        ask_h = m1["ask_h"].to_numpy() if "ask_h" in m1 else ask_c
        hi_mid = ((m1["bid_h"] + m1["ask_h"]) / 2.0).to_numpy() if "bid_h" in m1 else m1["mid_c"].to_numpy()
        lo_mid = ((m1["bid_l"] + m1["ask_l"]) / 2.0).to_numpy() if "bid_l" in m1 else m1["mid_c"].to_numpy()
        mid_c = m1["mid_c"]
        pip = 0.01 if "JPY" in pair else 0.0001

        # 5-min ATR(14) * 1.5
        m5 = pd.DataFrame(
            {"h": pd.Series(hi_mid, index=m1.index), "l": pd.Series(lo_mid, index=m1.index), "c": mid_c}
        ).resample("5min", label="right", closed="left").agg({"h": "max", "l": "min", "c": "last"}).dropna()
        prev_c = m5["c"].shift(1)
        tr = pd.concat([m5["h"] - m5["l"], (m5["h"] - prev_c).abs(), (m5["l"] - prev_c).abs()], axis=1).max(axis=1)
        atr14_pips = (tr.rolling(14).mean() / pip).to_numpy()
        tn5 = m5.index.as_unit("ns").asi8

        ts_o = sub["ts_ns"].to_numpy()
        pos1 = np.maximum(np.searchsorted(tn, ts_o, side="right") - 1, 0)
        pos5 = np.searchsorted(tn5, ts_o, side="right") - 1
        i0 = np.searchsorted(tn, ts_o, side="right")
        i1 = np.searchsorted(tn, ts_o + H * 60_000_000_000, side="right")

        ask_o = ask_c[pos1]
        bid_o = bid_c[pos1]
        # E2: One-sided adverse excursion including spread:
        # Long enters at ask_o, stop triggers on bid_l; Short enters at bid_o, stop triggers on ask_h.
        long_exc = np.array([
            (ao - np.min(bid_l[a:b])) / pip if b > a else np.nan
            for a, b, ao in zip(i0, i1, ask_o)
        ])
        short_exc = np.array([
            (np.max(ask_h[a:b]) - bo) / pip if b > a else np.nan
            for a, b, bo in zip(i0, i1, bid_o)
        ])

        atr_base = np.where(pos5 >= 0, 1.5 * atr14_pips[np.maximum(pos5, 0)], np.nan)
        mod_stop = sub["range90_pips"].to_numpy()
        yr = sub["year"].to_numpy()
        valid = np.isfinite(atr_base) & np.isfinite(mod_stop) & np.isfinite(long_exc) & np.isfinite(short_exc)
        cal = (yr == 2023) & valid
        te = (yr >= 2024) & valid

        # Scale ATR(14)*1.5 so its mean stop distance matches model's mean stop distance on calibration year (2023)
        scale = float(np.mean(mod_stop[cal]) / np.mean(atr_base[cal]))
        atr_stop = atr_base * scale

        size_mult = atr_stop / mod_stop
        mod_hit_long = long_exc >= mod_stop
        mod_hit_short = short_exc >= mod_stop
        atr_hit_long = long_exc >= atr_stop
        atr_hit_short = short_exc >= atr_stop
        is_news = sub["news_in_window"].to_numpy()

        for grp_name, mask in (("news", te & is_news), ("non_news", te & ~is_news), ("all", te)):
            m_long = float(np.mean(mod_hit_long[mask]))
            m_short = float(np.mean(mod_hit_short[mask]))
            m_avg = 0.5 * (m_long + m_short)
            a_long = float(np.mean(atr_hit_long[mask]))
            a_short = float(np.mean(atr_hit_short[mask]))
            a_avg = 0.5 * (a_long + a_short)
            red_pct = 100.0 * (a_avg - m_avg) / a_avg if a_avg > 0 else np.nan
            m_stop = float(np.mean(mod_stop[mask]))
            a_stop = float(np.mean(atr_stop[mask]))
            rows.append(dict(
                H=H, pair=pair, group=grp_name, n=int(mask.sum()),
                model_mean_stop=m_stop,
                atr_mean_stop=a_stop,
                stop_ratio=m_stop / a_stop if a_stop > 0 else np.nan,
                mean_size_multiplier=float(np.mean(size_mult[mask])),
                stopout_rate_long=m_long,
                stopout_rate_short=m_short,
                stopout_rate_avg=m_avg,
                atr_stopout_long=a_long,
                atr_stopout_short=a_short,
                atr_stopout_avg=a_avg,
                reduction_pct=red_pct,
                model_exp_loss_100_usd=100.0 * m_avg * RISK_PER_TRADE_USD,
                atr_exp_loss_100_usd=100.0 * a_avg * RISK_PER_TRADE_USD,
            ))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    os.makedirs("results/runs", exist_ok=True)
    df = pd.concat([run_stopout(60, "results/real6_h60_ev"), run_stopout(15, "results/real6_h15_ev")], ignore_index=True)
    df.to_csv("results/runs/stopout_backtest_onesided.csv", index=False)
    for H in (60, 15):
        print(f"\n=== E2/E3 ONE-SIDED STOP-OUT BACKTEST (H={H}m, 2024-2025 OOS, $100 risk/trade) ===")
        sub = df[df["H"] == H]
        cols = [
            "model_mean_stop", "atr_mean_stop", "stop_ratio", "mean_size_multiplier",
            "stopout_rate_long", "stopout_rate_short", "stopout_rate_avg",
            "atr_stopout_avg", "reduction_pct",
            "model_exp_loss_100_usd", "atr_exp_loss_100_usd",
        ]
        print(sub.groupby("group")[cols].mean().round(3).to_string())
        print("\nNews-hour breakdown by pair:")
        print(
            sub[sub["group"] == "news"][[
                "pair", "n", "model_mean_stop", "atr_mean_stop", "stop_ratio",
                "stopout_rate_avg", "atr_stopout_avg", "reduction_pct",
                "model_exp_loss_100_usd", "atr_exp_loss_100_usd",
            ]].round(3).to_string(index=False)
        )
