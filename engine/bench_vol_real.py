import numpy as np
import pandas as pd
from scipy.signal import lfilter
from sklearn.linear_model import LinearRegression
from fx_edge_core import conditional_coverage

PARQUET = "download/EURUSD_M1_2025.parquet"
HV = 12  # 1-hour horizon (12 five-minute bars)
B = 288  # 5-minute bars per day

m1 = pd.read_parquet(PARQUET)

# 1. Resample to strictly closed 5-minute bars
m5_raw = m1.resample("5min", label="right", closed="left").agg(
    mid_c=("mid_c", "last"),
    spread=("spread", "mean"),
    n_m1=("mid_c", "count"),
).dropna()

# Keep complete 5-min bars and compute log returns in bps
m5 = pd.DataFrame(m5_raw.loc[m5_raw["n_m1"] >= 3])
m5["r"] = pd.Series(np.log(m5["mid_c"].to_numpy()), index=m5.index).diff() * 1e4
m5 = m5.dropna()
m5["r2"] = m5["r"] ** 2
dt_idx = pd.DatetimeIndex(m5.index)
m5["tod"] = dt_idx.hour * 12 + dt_idx.minute // 5
m5["hour"] = dt_idx.hour

# Forward 1-hour return and realised variance (target)
def fwd_sum(a, n):
    c = np.cumsum(np.r_[0.0, a])
    out = np.full(len(a), np.nan)
    out[:len(a) - n] = c[n + 1:] - c[1:len(a) - n + 1]
    return out

def roll_sum_past(a, n):
    c = np.cumsum(np.r_[0.0, a])
    out = c[n:] - c[:-n]
    return np.r_[np.full(n - 1, np.nan), out]

r2 = m5["r2"].to_numpy()
tod = m5["tod"].to_numpy()
N = len(m5)
HALF = N // 2  # first half = train (H1 2025), second half = test (H2 2025)

RV = fwd_sum(r2, HV)
R_fwd = fwd_sum(m5["r"].to_numpy(), HV)

# Intraday seasonality estimated strictly on train half
season_tr = np.array([
    np.mean(r2[:HALF][tod[:HALF] == k]) if np.any(tod[:HALF] == k) else np.mean(r2[:HALF])
    for k in range(B)
])
season_tr = season_tr / np.mean(season_tr)
s2 = season_tr[tod]

# --- Volatility Models ---
lam = 0.97
# V0: Plain EWMA
F_ewma = lfilter([1 - lam], [1, -lam], r2) * HV

# V0s: Seasonal EWMA
ew_ds = lfilter([1 - lam], [1, -lam], r2 / (s2 + 1e-12))
F_sewma = ew_ds * fwd_sum(s2, HV)

# V1: HAR-RV + intraday seasonality (fit strictly on train half)
rvd = roll_sum_past(r2, B) / B * HV
rvh = roll_sum_past(r2, 12)
rv3 = roll_sum_past(r2, 3) * 4
seas_fwd = fwd_sum(s2, HV) / (roll_sum_past(s2, B) / B * HV + 1e-12)
s12 = roll_sum_past(s2, 12) / 12.0
s3 = roll_sum_past(s2, 3) / 3.0

X = np.c_[
    np.log(rvd + 1e-12),
    np.log(rvh / (s12 + 1e-12) + 1e-12),
    np.log(rv3 / (s3 + 1e-12) + 1e-12),
    np.log(seas_fwd + 1e-12),
]
y = np.log(RV + 1e-12)
ok = np.isfinite(X).all(1) & np.isfinite(y)
tr = ok & (np.arange(N) < HALF)
lr = LinearRegression().fit(X[tr], y[tr])
res_var = np.var(y[tr] - lr.predict(X[tr]))
F_har = np.full(N, np.nan)
F_har[ok] = np.exp(lr.predict(X[ok]) + 0.5 * res_var)

# --- E4: Out-of-sample QLIKE (lower is better) ---
test_mask = np.arange(N) >= HALF
def qlike(F, target, mask):
    m = mask & np.isfinite(F) & np.isfinite(target) & (F > 0) & (target > 0)
    return float(np.mean(target[m] / F[m] - np.log(target[m] / F[m]) - 1.0))

print("=== E4 REAL EUR/USD 2025 H2: VOLATILITY QLIKE (Lower is better) ===")
for name, F in [("V0 EWMA", F_ewma), ("V0s Seasonal EWMA", F_sewma), ("V1 HAR + Seasonality", F_har)]:
    print(f"  {name:22s}: {qlike(F, RV, test_mask):.4f}")

# --- E5: Adaptive Conformal Intervals & Conditional Coverage ---
def run_aci(F, alpha=0.10, gamma=0.01):
    idx_all = np.arange(0, N - HV, HV)  # non-overlapping 1-hour windows
    sc = np.abs(R_fwd) / np.sqrt(F)
    cal = idx_all[(idx_all < HALF) & (idx_all >= HALF - 2000 * HV)]
    test = idx_all[idx_all >= HALF]
    cal = cal[np.isfinite(sc[cal])]
    test = test[np.isfinite(sc[test])]

    hist = list(sc[cal])
    a = alpha
    q = np.empty(len(test))
    for k, t in enumerate(test):
        win = np.asarray(hist[-2000:])
        q[k] = np.inf if a <= 0 else (0.0 if a >= 1 else np.quantile(win, 1 - a))
        a = a + gamma * (alpha - float(sc[t] > q[k]))
        hist.append(sc[t])
    half = q * np.sqrt(F[test])
    return test, R_fwd[test], -half, half

print("\n=== E5 REAL EUR/USD 2025 H2: CONDITIONAL COVERAGE (Target = 0.90) ===")
for name, F in [("ACI on CONSTANT (useless)", np.full(N, np.nanmean(RV[:HALF]))),
                ("ACI on Seasonal EWMA", F_sewma),
                ("ACI on HAR + Seasonality", F_har)]:
    t_idx, y_te, lo, hi = run_aci(F)
    hrs = m5["hour"].to_numpy()[t_idx]
    buckets = {
        "asia_00_06": (hrs >= 0) & (hrs < 7),
        "london_07_11": (hrs >= 7) & (hrs < 12),
        "ny_12_19": (hrs >= 12) & (hrs < 20),
        "rollover_20_23": hrs >= 20,
    }
    print(f"\n--- {name} ---")
    print(conditional_coverage(y_te, lo, hi, buckets).round(3).to_string(index=False))
