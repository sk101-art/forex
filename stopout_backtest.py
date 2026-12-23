"""Phase B.4: Noise stop-out backtest & constant-risk position-sizing helper."""
import os
import numpy as np
import pandas as pd

PAIRS = ["AUDUSD", "EURGBP", "EURUSD", "GBPUSD", "USDCHF", "USDJPY"]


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
        hi = ((m1["bid_h"] + m1["ask_h"]) / 2.0).to_numpy() if "bid_h" in m1 else m1["mid_c"].to_numpy()
        lo = ((m1["bid_l"] + m1["ask_l"]) / 2.0).to_numpy() if "bid_l" in m1 else m1["mid_c"].to_numpy()
        mid_c = m1["mid_c"]
        pip = 0.01 if "JPY" in pair else 0.0001

        # 5-min ATR(14) * 1.5
        m5 = pd.DataFrame({"h": pd.Series(hi, index=m1.index), "l": pd.Series(lo, index=m1.index), "c": mid_c}).resample(
            "5min", label="right", closed="left"
        ).agg({"h": "max", "l": "min", "c": "last"}).dropna()
        prev_c = m5["c"].shift(1)
        tr = pd.concat([m5["h"] - m5["l"], (m5["h"] - prev_c).abs(), (m5["l"] - prev_c).abs()], axis=1).max(axis=1)
        atr14_pips = (tr.rolling(14).mean() / pip).to_numpy()
        tn5 = m5.index.as_unit("ns").asi8

        ts_o = sub["ts_ns"].to_numpy()
        pos5 = np.searchsorted(tn5, ts_o, side="right") - 1
        i0 = np.searchsorted(tn, ts_o, side="right")
        i1 = np.searchsorted(tn, ts_o + H * 60_000_000_000, side="right")
        mid_o = sub["mid"].to_numpy()
        max_exc = np.array([
            max(np.max(hi[a:b]) - m, m - np.min(lo[a:b])) / pip if b > a else np.nan
            for a, b, m in zip(i0, i1, mid_o)
        ])

        atr_base = np.where(pos5 >= 0, 1.5 * atr14_pips[np.maximum(pos5, 0)], np.nan)
        mod_stop = sub["range90_pips"].to_numpy()
        yr = sub["year"].to_numpy()
        cal = (yr == 2023) & np.isfinite(atr_base) & np.isfinite(mod_stop) & np.isfinite(max_exc)
        te = (yr >= 2024) & np.isfinite(atr_base) & np.isfinite(mod_stop) & np.isfinite(max_exc)

        # Scale ATR(14)*1.5 so its mean stop distance matches model's mean stop distance on calibration year (2023)
        scale = float(np.mean(mod_stop[cal]) / np.mean(atr_base[cal]))
        atr_stop = atr_base * scale

        # Constant-risk position-size adjustment: size_multiplier = baseline_stop_pips / model_stop_pips
        size_mult = atr_stop / mod_stop
        mod_hit = max_exc >= mod_stop
        atr_hit = max_exc >= atr_stop
        is_news = sub["news_in_window"].to_numpy()

        # Dollar loss per stopped trade (in 1-lot baseline pip-equivalents)
        mod_loss_stopped = mod_stop * size_mult
        atr_loss_stopped = atr_stop

        for grp_name, mask in (("news", te & is_news), ("non_news", te & ~is_news), ("all", te)):
            m_rate = float(np.mean(mod_hit[mask]))
            a_rate = float(np.mean(atr_hit[mask]))
            red_pct = 100.0 * (a_rate - m_rate) / a_rate if a_rate > 0 else np.nan
            m_stop = float(np.mean(mod_stop[mask]))
            a_stop = float(np.mean(atr_stop[mask]))
            rows.append(dict(
                H=H, pair=pair, group=grp_name, n=int(mask.sum()),
                model_mean_stop=m_stop,
                atr_mean_stop=a_stop,
                stop_ratio=m_stop / a_stop if a_stop > 0 else np.nan,
                mean_size_multiplier=float(np.mean(size_mult[mask])),
                model_stopout_rate=m_rate, atr_stopout_rate=a_rate,
                reduction_pct=red_pct,
                model_loss_per_stop=float(np.mean(mod_loss_stopped[mask & mod_hit])) if np.any(mask & mod_hit) else np.nan,
                atr_loss_per_stop=float(np.mean(atr_loss_stopped[mask & atr_hit])) if np.any(mask & atr_hit) else np.nan,
            ))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    os.makedirs("runs", exist_ok=True)
    df = pd.concat([run_stopout(60, "real6_h60_ev"), run_stopout(15, "real6_h15_ev")], ignore_index=True)
    df.to_csv("runs/stopout_backtest.csv", index=False)
    for H in (60, 15):
        print(f"\n=== NOISE STOP-OUT BACKTEST & POSITION SIZING (H={H}m, 2024-2025 OOS) ===")
        sub = df[df["H"] == H]
        cols = [
            "model_mean_stop", "atr_mean_stop", "stop_ratio", "mean_size_multiplier",
            "model_stopout_rate", "atr_stopout_rate", "reduction_pct",
            "model_loss_per_stop", "atr_loss_per_stop",
        ]
        print(sub.groupby("group")[cols].mean().round(3).to_string())
        print("\nNews-hour breakdown by pair:")
        print(sub[sub["group"] == "news"][
            ["pair", "n", "model_mean_stop", "atr_mean_stop", "stop_ratio",
             "mean_size_multiplier", "model_stopout_rate", "atr_stopout_rate", "reduction_pct"]
        ].round(3).to_string(index=False))
