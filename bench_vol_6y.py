import numpy as np
import pandas as pd
from scipy.signal import lfilter
from sklearn.linear_model import LinearRegression
from fx_edge_core import conditional_coverage, dm_test, mondrian_aci

PARQUET = "download/EURUSD_M1_2020_2025.parquet"
HV = 12   # 1-hour horizon (12 five-minute bars)
B = 288   # 5-minute bars per day

m1 = pd.read_parquet(PARQUET)

m5_raw = m1.resample("5min", label="right", closed="left").agg(
    mid_c=("mid_c", "last"),
    spread=("spread", "mean"),
    n_m1=("mid_c", "count"),
).dropna()

m5 = pd.DataFrame(m5_raw.loc[m5_raw["n_m1"] >= 3])
m5["r"] = pd.Series(np.log(m5["mid_c"].to_numpy()), index=m5.index).diff() * 1e4
m5 = m5.dropna()
m5["r2"] = m5["r"] ** 2
idx_dt = pd.DatetimeIndex(m5.index)
m5["tod"] = idx_dt.hour * 12 + idx_dt.minute // 5
m5["hour"] = idx_dt.hour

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
# Train on 2020-2022 (first 50%), test on 2023-2025 (second 50%)
HALF = N // 2

RV = fwd_sum(r2, HV)
R_fwd = fwd_sum(m5["r"].to_numpy(), HV)

season_tr = np.array([
    np.mean(r2[:HALF][tod[:HALF] == k]) if np.any(tod[:HALF] == k) else np.mean(r2[:HALF])
    for k in range(B)
])
season_tr = season_tr / np.mean(season_tr)
s2 = season_tr[tod]

lam = 0.97
F_ewma = lfilter([1 - lam], [1, -lam], r2) * HV
F_sewma = lfilter([1 - lam], [1, -lam], r2 / (s2 + 1e-12)) * fwd_sum(s2, HV)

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

# Non-overlapping 1-hour windows on test half
idx_all = np.arange(0, N - HV, HV)
test_idx = idx_all[idx_all >= HALF]

def qlike_vec(F, idx):
    return RV[idx] / F[idx] - np.log(RV[idx] / F[idx]) - 1.0

ql_ewma = qlike_vec(F_ewma, test_idx)
ql_sewma = qlike_vec(F_sewma, test_idx)
ql_har = qlike_vec(F_har, test_idx)

print(f"=== E4 EUR/USD 2020-2025 OOS VOLATILITY QLIKE (n={np.isfinite(ql_har).sum():,} hourly windows) ===")
print(f"  V0 EWMA               : {np.nanmean(ql_ewma):.4f}")
print(f"  V0s Seasonal EWMA     : {np.nanmean(ql_sewma):.4f}")
print(f"  V1 HAR + Seasonality  : {np.nanmean(ql_har):.4f}")

t_s_vs_e, p_s_vs_e, _ = dm_test(ql_ewma, ql_sewma, lag=24)
t_h_vs_s, p_h_vs_s, _ = dm_test(ql_sewma, ql_har, lag=24)
print("\nDiebold-Mariano (Newey-West lag=24, positive t => second model better):")
print(f"  Seasonal EWMA vs EWMA : t={t_s_vs_e:+.2f}, p={p_s_vs_e:.4g}")
print(f"  HAR vs Seasonal EWMA  : t={t_h_vs_s:+.2f}, p={p_h_vs_s:.4g}")

# --- E5: Global ACI vs Mondrian (per-session) ACI ---
hrs = m5["hour"].to_numpy()
sess_id = np.where(hrs < 7, 0, np.where(hrs < 12, 1, np.where(hrs < 20, 2, 3)))
cal_idx = idx_all[(idx_all < HALF) & (idx_all >= HALF - 2000 * HV)]

sc_har = np.abs(R_fwd) / np.sqrt(F_har)
c_ok = cal_idx[np.isfinite(sc_har[cal_idx])]
t_ok = test_idx[np.isfinite(sc_har[test_idx])]

# Global ACI
q_glob = mondrian_aci(sc_har[c_ok], np.zeros(len(c_ok), int), sc_har[t_ok], np.zeros(len(t_ok), int))
# Per-session (Mondrian) ACI
q_mond = mondrian_aci(sc_har[c_ok], sess_id[c_ok], sc_har[t_ok], sess_id[t_ok])

y_te = R_fwd[t_ok]
sig_te = np.sqrt(F_har[t_ok])
buckets = {
    "asia_00_06": sess_id[t_ok] == 0,
    "london_07_11": sess_id[t_ok] == 1,
    "ny_12_19": sess_id[t_ok] == 2,
    "rollover_20_23": sess_id[t_ok] == 3,
}

print("\n=== E5 EUR/USD 2020-2025 OOS: GLOBAL ACI vs MONDRIAN (PER-SESSION) ACI ===")
print("\n--- HAR + Global ACI ---")
print(conditional_coverage(y_te, -q_glob * sig_te, q_glob * sig_te, buckets).round(3).to_string(index=False))
print("\n--- HAR + Mondrian (per-session) ACI ---")
print(conditional_coverage(y_te, -q_mond * sig_te, q_mond * sig_te, buckets).round(3).to_string(index=False))
