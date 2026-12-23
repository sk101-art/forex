import numpy as np
import pandas as pd
from fx_edge_core import (true_range_atr, triple_barrier, null_entries, day_gate,
                          deflated_sharpe, pbo_cscv, LLRCusum, conditional_coverage,
                          dm_test, mondrian_aci, fix_window_returns, inject_effect)

rng = np.random.default_rng(0)

def make_m1(n=3000, gap_at=None, half=0.00005):
    t = pd.date_range("2024-01-08 00:01", periods=n, freq="1min", tz="UTC")
    if gap_at is not None:   # a 2-day hole, like a weekend
        t = t.where(np.arange(n) < gap_at, t + pd.Timedelta(days=2))
    mid = 1.10 + np.cumsum(rng.normal(0, 0.0001, n))
    hi = mid + np.abs(rng.normal(0, 0.00005, n))
    lo = mid - np.abs(rng.normal(0, 0.00005, n))
    op = np.r_[mid[0], mid[:-1]]
    return pd.DataFrame(dict(bid_o=op - half, bid_h=hi - half, bid_l=lo - half, bid_c=mid - half,
                             ask_o=op + half, ask_h=hi + half, ask_l=lo + half, ask_c=mid + half), index=pd.DatetimeIndex(t))

def test_atr_true_range_ge_closes():
    m1 = make_m1()
    b = pd.DataFrame(dict(high=m1.bid_h, low=m1.bid_l, close=m1.bid_c))
    assert true_range_atr(b).mean() > 0

def test_barrier_skips_weekend_gap():
    m1 = make_m1(gap_at=1500)
    ev_t = [m1.index[1480], m1.index[200]]
    ev = pd.DataFrame(dict(side=[1, -1], atr=[0.0005, 0.0005]), index=pd.DatetimeIndex(ev_t))
    out = triple_barrier(m1, ev)
    assert m1.index[1480] not in out.index      # window spans the gap -> skipped
    assert m1.index[200] in out.index
    assert (out.exit - out.index).max() <= pd.Timedelta(minutes=61)

def test_null_loses_about_spread():
    m1 = make_m1(20000)
    ev = pd.DataFrame(dict(side=1, atr=0.0005), index=m1.index[100:19000:15])
    r = triple_barrier(m1, null_entries(ev, rng))
    assert -0.6 < r.ret_R.mean() < 0.0

def test_day_gate_null_and_edge():
    days = pd.date_range("2018-01-01", periods=1500).date
    rows = []
    for c, mu in (("null", 0.0), ("edge", 0.15)):
        for d in days:
            k = rng.poisson(3)
            f = rng.normal()
            for _ in range(k):
                rows.append((c, d, mu + np.sqrt(0.3) * f + np.sqrt(0.7) * rng.normal()))
    tr = pd.DataFrame(rows, columns=["cell", "day", "net"])
    g = day_gate(tr).set_index("cell")
    assert g.loc["edge", "passed"] and not g.loc["null", "passed"]

def test_dsr_penalises_many_trials():
    r = rng.normal(0.05, 1, 1000)
    few = deflated_sharpe(r, rng.normal(0, 0.03, 5))
    many = deflated_sharpe(r, rng.normal(0, 0.03, 500))
    assert 0 <= many < few <= 1

def test_pbo_noise_high_signal_low():
    noise = rng.normal(0, 1, (800, 20))
    sig = noise.copy()
    sig[:, 0] += 0.3
    assert pbo_cscv(noise, S=8) > 0.3
    assert pbo_cscv(sig, S=8) < 0.1

def test_cusum_kills_dead_and_reinstates():
    k = LLRCusum(mu0=0.13)
    alive = [k.update(x) for x in rng.normal(-0.10, 1, 2000)]
    assert not alive[-1]
    alive = [k.update(x) for x in rng.normal(0.13, 1, 3000)]
    assert alive[-1]

def test_conditional_coverage():
    y = rng.normal(size=1000)
    ev = np.zeros(1000, bool)
    ev[:100] = True
    y[ev] *= 3
    t = conditional_coverage(y, -1.645 * np.ones(1000), 1.645 * np.ones(1000), {"event": ev})
    assert t.set_index("bucket").loc["event", "coverage"] < 0.6

def test_dm_detects_better_model():
    y = rng.normal(size=4000)
    la = (y - 0.3) ** 2
    lb = y ** 2
    t, p, n = dm_test(la, lb)
    assert t > 3 and p < 0.01
    t0, p0, _ = dm_test(y ** 2, (y + rng.normal(0, 0.01, 4000)) ** 2)
    assert p0 > 0.01

def test_mondrian_fixes_bucket_coverage():
    n = 6000
    b = rng.integers(0, 2, n)
    scale = np.where(b == 1, 2.0, 1.0)
    y = rng.normal(size=n) * scale
    sc = np.abs(y)                       # forecast ignores the bucket scale on purpose
    q = mondrian_aci(sc[:2000], b[:2000], sc[2000:], b[2000:])
    cov = sc[2000:] <= q
    for k in (0, 1):
        assert abs(cov[b[2000:] == k].mean() - 0.9) < 0.02

def _mid_minutes(days=60):
    t = pd.date_range("2025-03-03 00:01", periods=days * 1440, freq="1min", tz="UTC")
    t = t[pd.DatetimeIndex(t).dayofweek < 5]
    return pd.Series(1.10 * np.exp(np.cumsum(rng.normal(0, 1.5e-5, len(t)))), index=t)

def test_fix_window_and_injection_sign():
    mid = _mid_minutes(120)               # spans the late-March DST change
    inj = inject_effect(mid, "15:00", "16:00", bps_total=-3.0)     # EUR/USD falls into the fix
    base = fix_window_returns(mid, side=-1, cost_bps=0.0)
    pl = fix_window_returns(inj, side=-1, cost_bps=0.0)
    lift = (pl - base).dropna()
    assert abs(lift.mean() - 3.0) < 0.05   # short EUR/USD earns the planted 3 bps, both sides of DST

if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for f in fns:
        f()
        print("ok", f.__name__)
