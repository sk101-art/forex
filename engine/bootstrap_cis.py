"""P4: 95% day-block bootstrap confidence intervals on headline numbers."""
import os
import numpy as np
import pandas as pd


def day_block_ci(df: pd.DataFrame, val_col: str, date_col: str = "date", n_boot: int = 1000, seed: int = 42):
    """Block-bootstrap by calendar day, returning (mean, ci_low, ci_high)."""
    grp = df.groupby(date_col)[val_col].agg(["sum", "count"])
    sums = grp["sum"].to_numpy()
    cnts = grp["count"].to_numpy()
    n_days = len(sums)
    if n_days == 0:
        return (np.nan, np.nan, np.nan)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_days, size=(n_boot, n_days))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    est = float(sums.sum() / max(cnts.sum(), 1))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return est, float(lo), float(hi)


def main():
    rows = []
    for H, folder in ((60, "results/real6_h60_ev"), (15, "results/real6_h15_ev")):
        oos = pd.read_csv(f"{folder}/forecasts_oos.csv")
        oos["date"] = pd.to_datetime(oos["time_utc"], utc=True).dt.strftime("%Y-%m-%d")
        oos["hit_end_model"] = (oos["actual_move_pips"].abs() <= oos["range90_pips"]).astype(float)
        oos["hit_end_atr"] = (oos["actual_move_pips"].abs() <= oos["range90_retail_atr_pips"]).astype(float)
        news = oos[oos["session"] == "news"]
        for metric, col in (("news_end_hit_model", "hit_end_model"), ("news_end_hit_atr", "hit_end_atr")):
            est, lo, hi = day_block_ci(news, col)
            rows.append(dict(H=H, metric=metric, estimate=est, ci95_low=lo, ci95_high=hi, n=len(news)))

    # Stop-out reduction CI across pairs (day-level or pair-level summary from onesided CSV)
    if os.path.exists("results/runs/stopout_backtest_onesided.csv"):
        so = pd.read_csv("results/runs/stopout_backtest_onesided.csv")
        for H in (60, 15):
            for grp in ("all", "news"):
                sub = so[(so["H"] == H) & (so["group"] == grp)]
                vals = sub["reduction_pct"].to_numpy()
                rng = np.random.default_rng(77)
                idx = rng.integers(0, len(vals), size=(2000, len(vals)))
                boot = vals[idx].mean(axis=1)
                rows.append(dict(
                    H=H, metric=f"stopout_reduction_pct_{grp}",
                    estimate=float(vals.mean()),
                    ci95_low=float(np.percentile(boot, 2.5)),
                    ci95_high=float(np.percentile(boot, 97.5)),
                    n=int(sub["n"].sum()),
                ))

    # Touch calibration error CI across pairs/k in news vs non-news
    if os.path.exists("results/runs/touch_prob_eval_onesided.csv"):
        tp = pd.read_csv("results/runs/touch_prob_eval_onesided.csv")
        for H in (60, 15):
            for b_grp, mask in (("non_news", tp["bucket"] != "news"), ("news", tp["bucket"] == "news")):
                sub = tp[(tp["H"] == H) & mask]
                vals = 0.5 * (sub["abs_err_up_pts"].to_numpy() + sub["abs_err_dn_pts"].to_numpy())
                rng = np.random.default_rng(88)
                idx = rng.integers(0, len(vals), size=(2000, len(vals)))
                boot = vals[idx].mean(axis=1)
                rows.append(dict(
                    H=H, metric=f"touch_abs_err_pts_{b_grp}",
                    estimate=float(vals.mean()),
                    ci95_low=float(np.percentile(boot, 2.5)),
                    ci95_high=float(np.percentile(boot, 97.5)),
                    n=len(vals),
                ))

    out = pd.DataFrame(rows)
    os.makedirs("results/runs", exist_ok=True)
    out.to_csv("results/runs/bootstrap_cis.csv", index=False)
    print(out.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
