"""Phase B.5: 99% Mondrian ACI tail band + best-time-to-trade heatmap."""
import os
import numpy as np
import pandas as pd
from fx_edge_core import mondrian_aci

oos = pd.read_csv("results/real6_h60_ev/forecasts_oos.csv")
oos["dt"] = pd.to_datetime(oos["time_utc"], utc=True)
oos["year"] = oos["dt"].dt.year

# 1. 99% Mondrian ACI band (alpha=0.01) on real6_h60_ev (2023 cal -> 2024-2025 eval)
tail_rows = []
for pair, g in oos.groupby("pair"):
    g = g.sort_values("dt").reset_index(drop=True)
    sc = np.abs(g["actual_move_pips"].to_numpy()) / np.maximum(g["expected_move_pips"].to_numpy(), 1e-6)
    bk = g["session"].to_numpy()
    cal = (g["year"] == 2023).to_numpy()
    te = (g["year"] >= 2024).to_numpy()
    q99 = mondrian_aci(sc[cal], bk[cal], sc[te], bk[te], alpha=0.01, gamma=0.002, window=2000)
    cov = sc[te] <= q99
    news = g["news_in_window"].to_numpy()[te]
    tail_rows.append(dict(
        pair=pair,
        n_news=int(news.sum()),
        cov99_news=float(np.mean(cov[news])),
        cov99_other=float(np.mean(cov[~news])),
        cov99_all=float(np.mean(cov)),
    ))
tail_df = pd.DataFrame(tail_rows)
os.makedirs("results/runs", exist_ok=True)
tail_df.to_csv("results/runs/tail99_coverage.csv", index=False)
print("=== 99% MONDRIAN ACI TAIL BAND (real6_h60_ev, 2024-2025 OOS) ===")
print(tail_df.round(4).to_string(index=False))

# 2. Best-time-to-trade heatmap: expected_move_pips / recent_spread_pips by day_of_week x UTC hour
oos["dow"] = oos["dt"].dt.day_name().str[:3]
oos["dow_num"] = oos["dt"].dt.day_of_week
oos["utc_hour"] = oos["dt"].dt.hour
oos["move_to_spread"] = oos["expected_move_pips"] / np.maximum(oos["recent_spread_pips"], 1e-4)

hm = oos.groupby(["pair", "dow_num", "dow", "utc_hour"], as_index=False)[
    ["expected_move_pips", "recent_spread_pips", "move_to_spread"]
].median()
hm.to_csv("results/runs/best_time_heatmap.csv", index=False)
print("\nSaved results/runs/best_time_heatmap.csv:", len(hm), "rows")
agg_hm = oos.groupby(["dow_num", "dow", "utc_hour"], as_index=False)["move_to_spread"].median()
print("\nTop 10 best (day, UTC hour) windows across all 6 pairs (median expected_move / recent_spread):")
print(agg_hm.sort_values("move_to_spread", ascending=False).head(10).round(2).to_string(index=False))
print("\nBottom 5 worst (day, UTC hour) windows:")
print(agg_hm.sort_values("move_to_spread", ascending=True).head(5).round(2).to_string(index=False))
