import pandas as pd
from fx_edge_core import fix_window_returns, inject_effect

m1 = pd.read_parquet("download/EURUSD_M1_2025.parquet")
mid = m1["mid_c"]

# 1. Sanity check: plant a known -3.0 bps drift into 15:00-16:00 London
inj = inject_effect(mid, "15:00", "16:00", bps_total=-3.0, tz="Europe/London")
base_pre = fix_window_returns(mid, "15:00", "16:00", side=-1, cost_bps=0.35)
inj_pre = fix_window_returns(inj, "15:00", "16:00", side=-1, cost_bps=0.35)
lift_check = (inj_pre - base_pre).dropna().mean()
print(f"Injection sanity check (expect ~+3.00 bps): {lift_check:+.3f} bps")

# 2. Real fixed-window returns on 2025 EUR/USD (cost = 0.35 bps)
pre = fix_window_returns(mid, "15:00", "16:00", side=-1, cost_bps=0.35)
post = fix_window_returns(mid, "16:00", "17:00", side=1, cost_bps=0.35)

for name, s in [
    ("Pre-fix 15:00-16:00 (Short EUR)", pre),
    ("Post-fix 16:00-17:00 (Long EUR)", post),
]:
    t_stat = s.mean() / (s.std(ddof=1) / (len(s) ** 0.5))
    print(f"{name}: n={len(s)} | mean={s.mean():+.3f} bps | sd={s.std(ddof=1):.2f} bps | t={t_stat:+.2f}")
