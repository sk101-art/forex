import numpy as np
import pandas as pd
from touch_prob_eval import rolling_bucket_rates


def test_e1_symmetric_random_walk_one_sided_vs_either():
    """E1: On a symmetric random walk, one-sided touch probability is ~half of either-side at k >= 1."""
    rng = np.random.default_rng(42)
    n_paths = 5000
    horizon = 60
    steps = rng.normal(0.0, 1.0, size=(n_paths, horizon))
    paths = np.cumsum(steps, axis=1)
    sigma = np.sqrt(horizon)

    max_up = np.max(paths, axis=1)
    max_dn = np.max(-paths, axis=1)

    for k in (1.0, 1.5, 2.0):
        thr = k * sigma
        up = max_up >= thr
        dn = max_dn >= thr
        either = up | dn

        p_up = float(np.mean(up))
        p_dn = float(np.mean(dn))
        p_either = float(np.mean(either))

        assert abs(p_up - p_dn) <= 0.03, f"k={k}: p_up={p_up:.3f} vs p_dn={p_dn:.3f}"
        assert abs(p_up - 0.5 * p_either) <= 0.03, (
            f"k={k}: p_up={p_up:.3f} vs 0.5*p_either={0.5*p_either:.3f}"
        )
        assert abs(p_dn - 0.5 * p_either) <= 0.03, (
            f"k={k}: p_dn={p_dn:.3f} vs 0.5*p_either={0.5*p_either:.3f}"
        )


def test_e1_rolling_bucket_rates_causality_and_symmetry():
    """E1: rolling_bucket_rates produces calibrated one-sided probabilities (~0.5 * either) on symmetric paths."""
    rng = np.random.default_rng(7)
    n = 1500
    t0 = pd.Timestamp("2024-01-01T00:00:00Z")
    times = pd.date_range(t0, periods=n, freq="1h")
    buckets = np.array(["london" if i % 2 == 0 else "ny_pm" for i in range(n)])
    steps = rng.normal(0.0, 1.0, size=(n, 12))
    paths = np.cumsum(steps, axis=1)
    thr = 1.0 * np.sqrt(12.0)
    up = (np.max(paths, axis=1) >= thr).astype(float)
    dn = (np.max(-paths, axis=1) >= thr).astype(float)
    either = np.maximum(up, dn)

    ts_o = times.as_unit("ns").asi8
    valid = np.ones(n, dtype=bool)
    te = np.arange(n) >= 500
    h_ns = 60 * 60_000_000_000
    win_ns = 30 * 86_400_000_000_000

    res_up = rolling_bucket_rates(ts_o, buckets, valid, te, up, h_ns, win_ns, min_obs=50)
    res_dn = rolling_bucket_rates(ts_o, buckets, valid, te, dn, h_ns, win_ns, min_obs=50)
    res_ei = rolling_bucket_rates(ts_o, buckets, valid, te, either, h_ns, win_ns, min_obs=50)

    for b in ("london", "ny_pm"):
        assert abs(res_up[b][1] - 0.5 * res_ei[b][1]) <= 0.03
        assert abs(res_dn[b][1] - 0.5 * res_ei[b][1]) <= 0.03
        assert abs(res_up[b][1] - res_up[b][2]) <= 0.05
