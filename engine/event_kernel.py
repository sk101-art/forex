"""Event-time kernel: ex-ante variance scaling from the published release calendar.

Only two inputs are used at a forecast origin: each scheduled event's type and its calendar minute.
Nothing measured after the origin enters the scale.

    var_adj = var_base * (1 + sum_tiers m_tier * w_tier(origin)),
    w_tier  = share of an exponential post-release decay (half-life h) that falls inside [origin, origin + H)

Event types are mapped to tiers by a fixed rule on the *development* calibration window only
(`assign_tiers`), then frozen; the holdouts never re-estimate tiers.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TIER_CUTS = (30.0, 10.0)          # median 5-min response ratio: >= 30 -> tier 0, >= 10 -> tier 1, else tier 2
HALF_LIVES = (2.0, 4.0, 8.0, 16.0, 32.0, 64.0)
N_TIERS = 3


def response_ratios(m1_mid: pd.Series, events: pd.DataFrame, start: str, end: str,
                    post_min: int = 5, base_weeks: int = 20) -> pd.DataFrame:
    """Per event: realised variance in the 5 minutes after release divided by the median of the same
    minute-of-week window over the previous `base_weeks` weeks (a pre-event baseline, no lookahead).

    Returns one row per event with type, ratio and n of baseline weeks found.
    """
    s = m1_mid.dropna()
    idx = pd.DatetimeIndex(s.index)
    r2 = pd.Series(np.log(s).diff().to_numpy() ** 2, index=idx).fillna(0.0)
    cs = pd.Series(np.r_[0.0, np.cumsum(r2.to_numpy())], index=idx.insert(len(idx), idx[-1] + pd.Timedelta(minutes=1)))
    pos = cs.index

    def rv(t0):
        a = pos.searchsorted(t0, side="left")
        b = pos.searchsorted(t0 + pd.Timedelta(minutes=post_min), side="left")
        if b - a < post_min - 1:
            return np.nan
        return cs.iloc[b] - cs.iloc[a]

    ev = events.copy()
    ev["t"] = pd.to_datetime(ev["time_utc"], utc=True)
    ev = ev[(ev["t"] >= pd.Timestamp(start, tz="UTC")) & (ev["t"] < pd.Timestamp(end, tz="UTC"))]
    rows = []
    for _, e in ev.iterrows():
        x = rv(e["t"])
        base = [rv(e["t"] - pd.Timedelta(weeks=k)) for k in range(1, base_weeks + 1)]
        base = [b for b in base if np.isfinite(b) and b > 0]
        if not np.isfinite(x) or len(base) < 5:
            continue
        rows.append({"event": e["event"], "currency": e["currency"], "time_utc": e["t"],
                     "ratio": x / np.median(base), "n_base": len(base)})
    return pd.DataFrame(rows)


def assign_tiers(ratios: pd.DataFrame, cuts=TIER_CUTS, n_boot: int = 2000, seed: int = 0) -> pd.DataFrame:
    """Fixed rule: tier by the median response ratio of each event type. Reports counts and a bootstrap
    95% interval so a reader can see how firmly each type sits in its tier."""
    rng = np.random.default_rng(seed)
    out = []
    for et, g in ratios.groupby("event"):
        x = g["ratio"].to_numpy()
        med = float(np.median(x))
        bs = np.median(rng.choice(x, (n_boot, len(x)), replace=True), axis=1)
        tier = 0 if med >= cuts[0] else (1 if med >= cuts[1] else 2)
        out.append({"event": et, "n": len(x), "median_ratio": med,
                    "ci_lo": float(np.percentile(bs, 2.5)), "ci_hi": float(np.percentile(bs, 97.5)), "tier": tier})
    return pd.DataFrame(out).sort_values("median_ratio", ascending=False).reset_index(drop=True)


def event_positions(origins_ns: np.ndarray, H: int, ev_ns: np.ndarray, ev_tier: np.ndarray) -> np.ndarray:
    """Minutes from origin to the earliest event of each tier inside [origin, origin + H); NaN if none.
    `ev_ns` must be sorted (asserted)."""
    ev_ns = np.asarray(ev_ns, dtype=np.int64)
    ev_tier = np.asarray(ev_tier)
    assert np.all(np.diff(ev_ns) >= 0), "event times must be sorted"
    assert len(ev_ns) == len(ev_tier)
    m = 60_000_000_000
    pos = np.full((len(origins_ns), N_TIERS), np.nan)
    a = np.searchsorted(ev_ns, origins_ns, side="left")
    b = np.searchsorted(ev_ns, origins_ns + H * m, side="left")
    for i in np.where(b > a)[0]:
        for e in range(a[i], b[i]):
            t = int(ev_tier[e])
            p = (ev_ns[e] - origins_ns[i]) / m
            if np.isnan(pos[i, t]) or p < pos[i, t]:
                pos[i, t] = p
    return pos


def window_weights(pos: np.ndarray, H: int, half_life: float) -> np.ndarray:
    dec = np.exp(-np.log(2) * np.arange(max(H, 1) + 1) / half_life)
    tail = np.exp(-np.log(2) * (H + 1) / half_life) / (1 - np.exp(-np.log(2) / half_life))
    cdec = np.r_[0.0, np.cumsum(dec)] / (dec.sum() + tail)
    W = np.zeros_like(pos)
    ok = ~np.isnan(pos)
    W[ok] = cdec[np.clip((H - np.floor(pos[ok])).astype(int), 0, H + 1)]
    return W


def fit_kernel(rv: np.ndarray, base_var: np.ndarray, pos: np.ndarray, H: int, fit_mask: np.ndarray,
               half_lives=HALF_LIVES, min_n: int = 10):
    """Fit per-tier excess variance m and the half-life on `fit_mask` origins only, by QLIKE."""
    best = None
    ratio = rv / base_var
    for hl in half_lives:
        W = window_weights(pos, H, hl)
        m = np.zeros(N_TIERS)
        for t in range(N_TIERS):
            sel = fit_mask & (W[:, t] > 0) & np.isfinite(ratio)
            if sel.sum() >= min_n:
                m[t] = max(float(np.median((ratio[sel] - 1.0) / W[sel, t])), 0.0)
        adj = base_var * (1.0 + W @ m)
        ok = fit_mask & np.isfinite(rv) & (rv > 0) & (adj > 0)
        x = rv[ok] / adj[ok]
        loss = float(np.mean(x - np.log(x) - 1))
        if best is None or loss < best["qlike"]:
            best = {"qlike": loss, "half_life": hl, "m": m, "adj_var": adj}
    return best
