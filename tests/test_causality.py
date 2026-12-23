"""E6: Strict causality tests — shuffling future outcomes (> origin) must not alter predictions."""
import numpy as np
import pandas as pd
from fx_edge_core import mondrian_aci
from touch_prob_eval import rolling_bucket_rates


def test_e6_touch_calibration_causality():
    """Shuffling outcomes at or after origin t (or whose window ends after t) must not change prediction at t."""
    rng = np.random.default_rng(101)
    n = 600
    t0 = pd.Timestamp("2024-01-01T00:00:00Z")
    ts_o = pd.date_range(t0, periods=n, freq="1h").as_unit("ns").asi8
    sess = np.array(["london"] * n)
    valid = np.ones(n, dtype=bool)
    y = rng.integers(0, 2, size=n).astype(float)

    t_eval = 400
    te = np.zeros(n, dtype=bool)
    te[t_eval] = True
    h_ns = 60 * 60_000_000_000
    win_ns = 30 * 86_400_000_000_000

    res_orig = rolling_bucket_rates(ts_o, sess, valid, te, y, h_ns, win_ns, min_obs=20)

    y_corrupt = y.copy()
    # Corrupt outcome at t_eval and all future origins
    y_corrupt[t_eval:] = rng.permutation(y_corrupt[t_eval:])
    res_shuf = rolling_bucket_rates(ts_o, sess, valid, te, y_corrupt, h_ns, win_ns, min_obs=20)

    assert np.isclose(res_orig["london"][1], res_shuf["london"][1], atol=0.0, rtol=0.0)


def test_e6_mondrian_aci_causality():
    """Shuffling test scores at or after index k must not change q[0..k] from mondrian_aci."""
    rng = np.random.default_rng(202)
    cal_s = rng.uniform(0.2, 2.5, size=300)
    cal_b = rng.integers(0, 3, size=300)
    te_s = rng.uniform(0.2, 2.5, size=200)
    te_b = rng.integers(0, 3, size=200)

    q_orig = mondrian_aci(cal_s, cal_b, te_s, te_b, alpha=0.10, gamma=0.05)

    k = 100
    te_s_corrupt = te_s.copy()
    te_s_corrupt[k:] = rng.permutation(te_s_corrupt[k:])
    q_shuf = mondrian_aci(cal_s, cal_b, te_s_corrupt, te_b, alpha=0.10, gamma=0.05)

    np.testing.assert_array_equal(q_orig[: k + 1], q_shuf[: k + 1])


def test_e6_online_blend_weights_causality():
    """Shuffling future component losses at or after index k must not change blend weights W[0..k]."""
    rng = np.random.default_rng(303)
    n, m = 400, 4
    tt = pd.date_range("2024-01-01T00:00:00Z", periods=n, freq="1h").as_unit("ns").asi8
    Lc = rng.uniform(0.15, 0.40, size=(n, m))

    def compute_weights(losses):
        st = np.searchsorted(tt, tt - 60 * 86_400_000_000_000, side="left")
        Ccum = np.vstack([np.zeros(m), np.cumsum(losses, axis=0)])
        i = np.arange(len(tt))
        cnt = i - st
        mean_tr = (Ccum[i] - Ccum[st]) / np.maximum(cnt, 1)[:, None]
        warm = cnt < 48
        rel = (mean_tr - mean_tr.min(1, keepdims=True)) / (0.02 * mean_tr.min(1, keepdims=True) + 1e-10)
        W = np.exp(-rel)
        W[warm] = 1.0
        W /= W.sum(1, keepdims=True)
        return W

    k = 200
    W_orig = compute_weights(Lc)
    Lc_corrupt = Lc.copy()
    Lc_corrupt[k:] = rng.permutation(Lc_corrupt[k:])
    W_shuf = compute_weights(Lc_corrupt)

    np.testing.assert_array_equal(W_orig[: k + 1], W_shuf[: k + 1])
