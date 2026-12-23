import pandas as pd
import numpy as np
from fx_edge_core import fix_window_returns

m1 = pd.read_parquet("download/EURUSD_M1_2020_2025.parquet")
mid = m1["mid_c"]

pre = fix_window_returns(mid, "15:00", "16:00", side=-1, cost_bps=0.35)   # Short EUR/USD into fix
post = fix_window_returns(mid, "16:00", "17:00", side=1, cost_bps=0.35)   # Long EUR/USD after fix

print("=== EUR/USD 2020-2025 (6 YEARS): LONDON 4 PM FIX (FIXED-WINDOW, NET OF 0.35 BPS COST) ===")
for name, s in [("Pre-fix 15:00-16:00 (Short EUR)", pre),
                ("Post-fix 16:00-17:00 (Long EUR)", post)]:
    t_stat = s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))
    print(f"\n{name}: n={len(s)} | mean={s.mean():+.3f} bps | sd={s.std(ddof=1):.2f} bps | t={t_stat:+.2f}")
    # Year-by-year breakdown
    idx_yr = pd.to_datetime(s.index).year
    for yr, g in s.groupby(idx_yr):
        ty = g.mean() / (g.std(ddof=1) / np.sqrt(len(g)))
        print(f"  {yr}: n={len(g):3d} | mean={g.mean():+.3f} bps | t={ty:+.2f}")
