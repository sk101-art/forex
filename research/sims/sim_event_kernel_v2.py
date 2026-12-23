"""Simulation v2: event-time kernel vs adaptive conformal baselines, with null worlds.

Replaces v1 (sim_event_kernel.py), which had an event-ordering bug: release minutes were randomised
after sorting, so ~1.25% of events were out of order and np.searchsorted could miss them or give them
the wrong position. v1 results are withdrawn.

What changed:
  * Events sorted after every edit, tiers permuted with them, invariants asserted.
  * Realistic calendar: ~95 scheduled releases a year, weekdays only, release minutes at :00/:15/:30/:45,
    ~15% of releases share a timestamp with another release.
  * Six years of weekday 1-minute data: three years to fit and warm up, three years scored.
  * Four worlds, three of them adversarial for the kernel:
      hetero         tiers really differ (spikes x40 / x12 / x3)
      null_uniform   every release has the same spike; tier labels carry no information
      null_shuffled  spikes differ, but tier labels are assigned at random (labels useless)
      misspec        hetero + two-speed decay the kernel can't represent, 10% of calendar times wrong
                     by 5-20 minutes, and ~30 unannounced shocks a year
  * The hybrid is a real method scored on the same origins (not combined from group scores).
  * Baselines are labelled for what they are: SPCI-style is a simplified linear quantile regression on
    lagged scores (not the published random-forest SPCI); PID is quantile tracker + integrator from
    Angelopoulos et al. (2023) without a scorecaster.

Usage: python sim_event_kernel_v2.py WORLD SEED_START N_SEEDS OUT.json
"""
from __future__ import annotations

import json
import sys

import numpy as np
from numba import njit

ALPHA = 0.10
H = 60
MPD = 1440
YEARS = 6
DAYS = 260 * YEARS
EV_PER_YEAR = 95
TIER_P = np.array([0.15, 0.35, 0.50])
TIER_SPIKE = np.array([40.0, 12.0, 3.0])


# ---------------------------------------------------------------- data generation
@njit(cache=True)
def _ar_logvol(e, phi, s):
    out = np.zeros(len(e))
    for i in range(1, len(e)):
        out[i] = phi * out[i - 1] + s * e[i]
    return out


def _sorted_events(times, tiers, spikes, labelled):
    o = np.argsort(times, kind="stable")
    times, tiers, spikes, labelled = times[o], tiers[o], spikes[o], labelled[o]
    assert np.all(np.diff(times) >= 0), "event times must be sorted"
    assert len(times) == len(tiers) == len(spikes) == len(labelled)
    return times, tiers, spikes, labelled


def simulate(seed: int, world: str):
    rng = np.random.default_rng(seed)
    n = DAYS * MPD
    minute = np.arange(n) % MPD
    hour = minute / 60.0
    season = 0.5 + 1.0 * np.exp(-((hour - 14.0) ** 2) / 6.0) + 0.6 * np.exp(-((hour - 8.5) ** 2) / 3.0)
    lv = np.repeat(_ar_logvol(rng.standard_normal(n // 5 + 1), 0.999, 0.035), 5)[:n]
    var = (season * np.exp(lv)) ** 2

    # scheduled releases on weekday hours 07:00-20:00 UTC
    n_ev = EV_PER_YEAR * YEARS
    day = rng.integers(3, DAYS - 1, n_ev)
    hr = rng.integers(7, 21, n_ev)
    mn = rng.choice([0, 15, 30, 45], n_ev, p=[0.45, 0.1, 0.4, 0.05])
    t = day * MPD + hr * 60 + mn
    # ~15% of releases share a timestamp with another one
    k = rng.random(n_ev) < 0.15
    t[k] = t[rng.integers(0, n_ev, k.sum())]
    tiers = rng.choice(3, n_ev, p=TIER_P)
    if world == "null_uniform":
        spikes = np.full(n_ev, 12.0)
    elif world == "null_shuffled":
        spikes = TIER_SPIKE[rng.choice(3, n_ev, p=TIER_P)]       # independent of the label
    else:
        spikes = TIER_SPIKE[tiers]
    labelled = np.ones(n_ev, bool)
    true_t = t.copy()
    if world == "misspec":
        wrong = rng.random(n_ev) < 0.10                             # calendar time wrong by 5-20 min
        true_t[wrong] += rng.choice([-1, 1], wrong.sum()) * rng.integers(5, 21, wrong.sum())
        n_sh = 30 * YEARS                                            # unannounced shocks
        sh_t = rng.integers(3 * MPD, (DAYS - 1) * MPD, n_sh)
        true_t = np.r_[true_t, sh_t]
        t = np.r_[t, sh_t]
        tiers = np.r_[tiers, np.full(n_sh, 1)]
        spikes = np.r_[spikes, np.full(n_sh, 12.0)]
        labelled = np.r_[labelled, np.zeros(n_sh, bool)]

    kk = np.arange(0, 240)
    if world == "misspec":
        post = 0.7 * np.exp(-np.log(2) * kk / 3.0) + 0.3 * np.exp(-np.log(2) * kk / 45.0)
    else:
        post = np.exp(-np.log(2) * kk / 8.0)
    for tt, s in zip(true_t, spikes):
        a = max(tt - 30, 0)
        var[a:tt] *= 0.6
        b = min(tt + 240, n)
        var[tt:b] *= 1.0 + (s - 1.0) * post[: b - tt]
    ret = np.sqrt(var) * rng.standard_normal(n) * 1e-4

    # the forecaster only sees the published calendar: labelled events at their calendar times
    cal_t, cal_tier, _, _ = _sorted_events(t[labelled], tiers[labelled], spikes[labelled], labelled[labelled])
    return ret, minute, cal_t, cal_tier


# ---------------------------------------------------------------- features
@njit(cache=True)
def _ewma_level(des, init, lam):
    out = np.empty(len(des))
    s = init
    for i in range(len(des)):
        out[i] = s
        x = des[i] if des[i] < 20 * s else 20 * s
        s = lam * s + (1 - lam) * x
    return out


def build(ret, minute, cal_t, cal_tier):
    n = len(ret)
    origins = np.arange(5 * MPD, n - H, 60)
    r2 = ret ** 2
    cs = np.r_[0.0, np.cumsum(r2)]
    rv = cs[origins + H] - cs[origins]
    cp = np.r_[0.0, np.cumsum(ret)]
    move = cp[origins + H] - cp[origins]

    tr_days = 250
    prof = r2[: tr_days * MPD].reshape(tr_days, MPD).mean(0)
    prof = np.convolve(np.r_[prof[-30:], prof, prof[:30]], np.ones(61) / 61, "valid")[:MPD]
    prof /= prof.mean()
    cprof = np.r_[0.0, np.cumsum(np.r_[prof, prof])]
    m0 = minute[origins]
    seas_fwd = cprof[m0 + H] - cprof[m0]
    mb = (m0 - 60) % MPD
    seas_back = cprof[mb + 60] - cprof[mb]
    des = (cs[origins] - cs[origins - 60]) / seas_back
    base = _ewma_level(des, des[:24].mean(), 0.97) * seas_fwd

    # published events inside [origin, origin + H)
    pos = np.full((len(origins), 3), np.nan)
    j0 = np.searchsorted(cal_t, origins, side="left")
    j1 = np.searchsorted(cal_t, origins + H, side="left")
    news = j1 > j0
    top = np.full(len(origins), -1)
    for i in np.where(news)[0]:
        for e in range(j0[i], j1[i]):
            tr_ = cal_tier[e]
            p = cal_t[e] - origins[i]
            assert 0 <= p < H
            if np.isnan(pos[i, tr_]):
                pos[i, tr_] = p
        top[i] = min(cal_tier[j0[i]:j1[i]])          # largest-impact tier present (0 = biggest)
    hr = m0 / 60
    sess = np.where(hr < 7, 0, np.where(hr < 12, 1, np.where(hr < 16, 2, 3)))
    return dict(rv=rv, move=move, base=base, pos=pos, news=news, top=top, sess=sess)


def fit_kernel(D, tr):
    """Per-tier excess variance and a decay half-life, fitted on training origins only (QLIKE)."""
    best = None
    for hl in (2.0, 4.0, 8.0, 16.0, 32.0, 64.0):
        dec = np.exp(-np.log(2) * np.arange(240) / hl)
        cdec = np.r_[0.0, np.cumsum(dec)] / dec.sum()
        W = np.zeros_like(D["pos"])
        ok = ~np.isnan(D["pos"])
        W[ok] = cdec[(H - D["pos"][ok]).astype(int)]
        ratio = D["rv"] / D["base"]
        m = np.zeros(3)
        for t in range(3):
            sel = tr & (W[:, t] > 0)
            if sel.sum() >= 10:
                m[t] = max(np.median((ratio[sel] - 1.0) / W[sel, t]), 0.0)
        adj = D["base"] * (1.0 + W @ m)
        x = D["rv"][tr] / adj[tr]
        loss = np.mean(x - np.log(x) - 1)
        if best is None or loss < best[0]:
            best = (loss, hl, m, adj)
    return best


# ---------------------------------------------------------------- calibration methods
@njit(cache=True)
def _aci_bucket(scores, alpha, gamma, window, warm):
    q = np.full(len(scores), np.nan)
    a = alpha
    for k in range(len(scores)):
        if k >= warm:
            lo = max(0, k - window)
            if a <= 0:
                q[k] = np.inf
            elif a >= 1:
                q[k] = 0.0
            else:
                q[k] = np.quantile(scores[lo:k], 1 - a)
            a += gamma * (alpha - (1.0 if scores[k] > q[k] else 0.0))
    return q


def aci(scores, buckets, alpha=ALPHA, gamma=0.005, window=2000, warm=20):
    q = np.full(len(scores), np.nan)
    for b in np.unique(buckets):
        idx = np.where(buckets == b)[0]
        q[idx] = _aci_bucket(scores[idx], alpha, gamma, window, warm)
    return q


@njit(cache=True)
def pid(scores, alpha=ALPHA, lr=0.05, ki=1.0, csat=2.0, warm=500):
    """Quantile tracker (P) + saturated integrator (I), Angelopoulos, Candes & Tibshirani (2023), no scorecaster."""
    q = np.full(len(scores), np.nan)
    B = np.quantile(scores[:warm], 0.99)
    qp = np.quantile(scores[:warm], 1 - alpha)
    s = 0.0
    for t in range(warm, len(scores)):
        x = s * np.log(t + 1) / (csat * (t + 1))
        x = min(max(x, -1.4), 1.4)
        q[t] = qp + ki * B * np.tan(x)
        e = 1.0 if scores[t] > q[t] else 0.0
        qp += lr * B * (e - alpha)
        s += e - alpha
    return q


def spci_style(scores, alpha=ALPHA, lags=5, refit=500, window=2000, warm=500):
    """Simplified SPCI: linear quantile regression of the next score on its last `lags` values."""
    from sklearn.linear_model import QuantileRegressor
    n = len(scores)
    q = np.full(n, np.nan)
    X = np.column_stack([np.r_[np.full(l, np.nan), scores[:-l]] for l in range(1, lags + 1)])
    model = None
    for t in range(warm, n):
        if model is None or (t - warm) % refit == 0:
            lo = max(lags, t - window)
            model = QuantileRegressor(quantile=1 - alpha, alpha=0.0, solver="highs").fit(X[lo:t], scores[lo:t])
        q[t] = max(model.predict(X[t:t + 1])[0], 0.0)
    return q


def score(move, sd, q, mask):
    ok = mask & np.isfinite(q)
    lo, hi = -q[ok] * sd[ok], q[ok] * sd[ok]
    y = move[ok]
    cov = (y >= lo) & (y <= hi)
    w = hi - lo
    wink = w + (2 / ALPHA) * (np.clip(lo - y, 0, None) + np.clip(y - hi, 0, None))
    return dict(n=int(ok.sum()), cov=float(cov.mean()), width=float(w.mean()), winkler=float(wink.mean()))


def run(seed, world):
    ret, minute, cal_t, cal_tier = simulate(seed, world)
    D = build(ret, minute, cal_t, cal_tier)
    n = len(D["rv"])
    tr = np.arange(n) < n // 2
    te = ~tr
    _, hl, m, adj = fit_kernel(D, tr)
    sd_b, sd_k = np.sqrt(D["base"]), np.sqrt(adj)
    sc_b, sc_k = np.abs(D["move"]) / sd_b, np.abs(D["move"]) / sd_k
    zero = np.zeros(n, int)
    news_b = np.where(D["news"], 9, D["sess"])
    tier_b = np.where(D["news"], 10 + D["top"], D["sess"])

    q_kernel = aci(sc_k, tier_b)
    # hybrid: SPCI-style on the non-news stream (base scale), kernel + per-tier ACI on news origins
    q_h = np.full(n, np.nan)
    sd_h = sd_b.copy()
    calm = ~D["news"]
    q_h[calm] = spci_style(sc_b[calm])
    q_h[D["news"]] = q_kernel[D["news"]]
    sd_h[D["news"]] = sd_k[D["news"]]

    Q = {
        "global_aci": (sd_b, aci(sc_b, zero)),
        "mondrian_news": (sd_b, aci(sc_b, news_b)),
        "pid_qt_i": (sd_b, pid(sc_b)),
        "spci_style": (sd_b, spci_style(sc_b)),
        "kernel_global": (sd_k, aci(sc_k, zero)),
        "kernel_tier": (sd_k, q_kernel),
        "hybrid": (sd_h, q_h),
    }
    groups = {"all": te, "news": te & D["news"], "calm": te & calm}
    for t in range(3):
        groups[f"tier{t}"] = te & D["news"] & (D["top"] == t)
    out = {name: {g: score(D["move"], sd, q, msk) for g, msk in groups.items()} for name, (sd, q) in Q.items()}
    out["_meta"] = {"seed": seed, "world": world, "half_life": hl, "m": m.round(3).tolist(),
                    "n_events": int(len(cal_t)), "n_news_test": int((te & D["news"]).sum()),
                    "n_tier_test": [int((te & D["news"] & (D["top"] == t)).sum()) for t in range(3)]}
    return out


if __name__ == "__main__":
    world, s0, ns, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    res = []
    for s in range(s0, s0 + ns):
        res.append(run(s, world))
        json.dump(res, open(out, "w"))
        print(world, s, flush=True)
