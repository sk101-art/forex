import numpy as np
import pandas as pd
from fx_edge_core import true_range_atr, triple_barrier, null_entries, day_gate

PARQUET = "download/EURUSD_M1_2025.parquet"
m1 = pd.read_parquet(PARQUET)

# Convert index to London local time so DST (BST/GMT) is handled accurately
m1_lon = m1.copy()
m1_lon.index = m1_lon.index.tz_convert("Europe/London")

# Resample to closed 5-min bars (UTC) for true-range ATR
m5 = m1.resample("5min", label="right", closed="left").agg(
    high=("bid_h", "max"),
    low=("bid_l", "min"),
    close=("mid_c", "last"),
).dropna()
m5["atr"] = true_range_atr(m5, n=14)

# Pre-fix: 15:00 London (short EUR/USD = long USD into 16:00 fix)
# Post-fix: 16:00 London (long EUR/USD = short USD after 16:00 fix)
is_1500 = (m1_lon.index.hour == 15) & (m1_lon.index.minute == 0)
is_1600 = (m1_lon.index.hour == 16) & (m1_lon.index.minute == 0)

def build_fix_events(mask, side):
    ts = m1.index[mask]
    ev = pd.DataFrame({"side": side}, index=ts)
    ev = pd.merge_asof(
        ev.sort_index(),
        m5[["atr"]].sort_index(),
        left_index=True,
        right_index=True,
        direction="backward",
    )
    return ev.dropna()

ev_pre = build_fix_events(is_1500, side=-1)   # Short EUR/USD into fix
ev_post = build_fix_events(is_1600, side=1)   # Long EUR/USD after fix

rng = np.random.default_rng(42)

print("=== EUR/USD 2025 REAL BID/ASK: LONDON 4 PM FIX (60-min horizon) ===")
for name, ev in [("Pre-fix 15:00-16:00 (Short EUR)", ev_pre),
                 ("Post-fix 16:00-17:00 (Long EUR)", ev_post)]:
    real = triple_barrier(m1, ev, pt=2.0, sl=2.0, max_minutes=60, slip_R=0.05)
    null = triple_barrier(m1, null_entries(ev, rng), pt=2.0, sl=2.0, max_minutes=60, slip_R=0.05)
    if real.empty:
        print(f"{name}: 0 trades")
        continue
    real["day"] = real.index.date
    real["net"] = real["ret_R"]
    real["cell"] = name
    lift = real["ret_R"].mean() - null["ret_R"].mean()
    print(f"\n{name}: n={len(real)} | win={(real['ret_R']>0).mean():.1%} | "
          f"avgR={real['ret_R'].mean():+.3f} | nullR={null['ret_R'].mean():+.3f} | lift={lift:+.3f}R")
    print(day_gate(real, cell_col="cell", min_trades=100).to_string(index=False))
