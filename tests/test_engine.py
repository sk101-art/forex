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


def test_e4_path_excursion_bounds_end_return():
    """E4: One-sided path excursions in Pair.build bound the horizon end return."""
    from fx_vol_lab import Pair

    n = 8 * 1440
    t = pd.date_range("2024-01-01T00:00:00Z", periods=n, freq="1min")
    rng = np.random.default_rng(123)
    lr = rng.normal(0.0, 0.0002, size=n)
    mid = pd.Series(1.10 * np.exp(np.cumsum(lr)), index=t)
    hi = mid * 1.0001
    lo = mid * 0.9999
    spr = pd.Series(0.5, index=t)
    oos_start = pd.Timestamp("2024-01-06T00:00:00Z")
    p = Pair("EURUSD", mid, spr, oos_start, H=60, hi=hi, lo=lo)
    F = p.build()

    assert "path_up_fwd" in F.columns and "path_dn_fwd" in F.columns
    assert (F["path_up_fwd"] >= 0.0).all()
    assert (F["path_dn_fwd"] >= 0.0).all()
    assert (F["path_up_fwd"] >= F["ret_fwd"] - 1e-6).all()
    assert (F["path_dn_fwd"] >= -F["ret_fwd"] - 1e-6).all()
    # Path excursion strictly exceeds end return on average
    assert float(F["path_up_fwd"].mean()) > float(np.maximum(F["ret_fwd"], 0.0).mean())


def test_e5_atr14_5m_range_pips_exact():
    """E5: atr14_5m_range_pips matches manual ATR(14)*1.5 * sqrt(H/5) on a fixed bar set."""
    from engine_helpers import atr14_5m_range_pips

    # 20 five-minute blocks = 100 one-minute bars with constant 2-pip range and zero gap
    t = pd.date_range("2025-01-02T00:00:00Z", periods=100, freq="1min")
    df = pd.DataFrame(
        {
            "mid_c": np.full(100, 1.1000),
            "bid_h": np.full(100, 1.1001 - 0.00005),
            "ask_h": np.full(100, 1.1001 + 0.00005),
            "bid_l": np.full(100, 1.0999 - 0.00005),
            "ask_l": np.full(100, 1.0999 + 0.00005),
        },
        index=t,
    )
    # True range per 5m bar = 1.1001 - 1.0999 = 0.0002 = 2.0 pips
    # ATR(14)*1.5 * sqrt(60/5) = 2.0 * 1.5 * sqrt(12)
    expected = 2.0 * 1.5 * np.sqrt(12.0)
    res = atr14_5m_range_pips(df, "EURUSD", 60).dropna()
    assert len(res) > 0
    assert np.allclose(res.to_numpy(), expected, rtol=1e-6)


def test_e7_pip_value_usd_per_lot_all_six_pairs():
    """E7: Exact USD pip value per standard lot for all 6 pairs at fixed prices."""
    from engine_helpers import pip_value_usd_per_lot, size_pct_of_normal

    assert pip_value_usd_per_lot("EURUSD", 1.0850) == 10.0
    assert pip_value_usd_per_lot("GBPUSD", 1.2650) == 10.0
    assert pip_value_usd_per_lot("AUDUSD", 0.6520) == 10.0
    assert np.isclose(pip_value_usd_per_lot("USDJPY", 150.00), 1000.0 / 150.0)
    assert np.isclose(pip_value_usd_per_lot("USDCHF", 0.8800), 10.0 / 0.8800)
    assert np.isclose(pip_value_usd_per_lot("EURGBP", 0.8550, gbpusd_mid=1.2650), 12.65)
    assert np.isclose(size_pct_of_normal(12.0, 36.0), 100.0 / 3.0)
