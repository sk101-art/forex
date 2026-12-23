"""WITHDRAWN (23 Dec 2026): event-ordering bug (minutes randomised after sorting; ~1.25% of events out of order).
Use sim_event_kernel_v2.py. Kept only for the record."""
"""Simulation: does an ex-ante event-time variance kernel beat bucketed ACI, global ACI, SPCI-lite and conformal PID?

World: 1-minute FX-like returns with intraday seasonality, slow volatility clustering, and scheduled
events of three tiers (spike multipliers differ by tier) with a pre-release lull and post-release decay.
Forecast origins every 60 minutes, horizon 60 minutes, target 90%.

Base volatility forecast (shared by all methods): seasonal-EWMA that knows nothing about events.

Methods (calibration differs; all use the same base forecast unless stated):
  global_aci    one ACI for all hours
  mondrian      ACI per session + one 'news' bucket (the current FX-Edge method)
  spci_lite     quantile regression of the score on its last 5 values (SPCI-style), refit every 250 origins
  pid           conformal PID (quantile tracker + integrator), global
  kernel        NEW: forecast variance scaled by an event kernel learned on training data only:
                  var_adj = var_base * (1 + sum_e m_tier(e) * w(position of e inside the window))
                then Mondrian ACI per (session, tier)
  kernel_global NEW kernel scaling but one global ACI (isolates kernel vs buckets)

Scenarios:
  hetero   tiers differ (x40 / x12 / x3) and release minute varies: the kernel should help
  homog    single tier, release always at minute 30: falsification test, kernel should add ~nothing
"""
from __future__ import annotations

import sys
import numpy as np

ALPHA = 0.10
H = 60
MIN_PER_DAY = 1440


def simulate(seed: int, scenario: str, days: int = 500):
    rng = np.random.default_rng(seed)
    n = days * MIN_PER_DAY
    minute = np.arange(n) % MIN_PER_DAY
    hour = minute / 60.0
    season = 0.5 + 1.0 * np.exp(-((hour - 14.0) ** 2) / 6.0) + 0.6 * np.exp(-((hour - 8.5) ** 2) / 3.0)
    # slow log-vol AR(1) at 5-minute steps, upsampled
    m5 = n // 5
    lv5 = np.zeros(m5)
    e5 = rng.standard_normal(m5)
    phi = 0.999
    for i in range(1, m5):
        lv5[i] = phi * lv5[i - 1] + 0.035 * e5[i]
    lv = np.repeat(lv5, 5)[:n]
    var = (season * np.exp(lv)) ** 2

    # events: ~1.2 per trading day
    n_ev = int(days * 1.2)
    ev_min = np.sort(rng.choice(np.arange(MIN_PER_DAY * 2, n - 200), n_ev, replace=False))
    if scenario == "hetero":
        tiers = rng.choice(3, n_ev, p=[0.2, 0.4, 0.4])
        spike = np.array([40.0, 12.0, 3.0])[tiers]
        ev_min = (ev_min // 60) * 60 + rng.integers(0, 60, n_ev)          # release minute varies inside the hour
    else:
        tiers = np.zeros(n_ev, dtype=int)
        spike = np.full(n_ev, 12.0)
        ev_min = (ev_min // 60) * 60 + 30
    # profile: lull 30 min before (x0.6), spike decaying with half-life 8 minutes after
    k = np.arange(0, 120)
    post = np.exp(-np.log(2) * k / 8.0)
    for t0, s in zip(ev_min, spike):
        a = max(t0 - 30, 0)
        var[a:t0] *= 0.6
        b = min(t0 + 120, n)
        var[t0:b] *= 1.0 + (s - 1.0) * post[: b - t0]
    ret = np.sqrt(var) * rng.standard_normal(n) * 1e-4
    return ret, minute, ev_min, tiers


def build(ret, minute, ev_min, tiers):
    n = len(ret)
    origins = np.arange(MIN_PER_DAY * 5, n - H, 60)
    r2 = ret ** 2
    cs = np.r_[0.0, np.cumsum(r2)]
    rv_fwd = cs[origins + H] - cs[origins]
    ret_fwd = np.r_[0.0, np.cumsum(ret)]
    move = ret_fwd[origins + H] - ret_fwd[origins]

    # seasonal profile from first 60 days (per minute-of-day), smoothed
    tr_days = 60
    prof = r2[: tr_days * MIN_PER_DAY].reshape(tr_days, MIN_PER_DAY).mean(0)
    prof = np.convolve(np.r_[prof[-30:], prof, prof[:30]], np.ones(61) / 61, "valid")[: MIN_PER_DAY]
    prof /= prof.mean()
    # base forecast: daily EWMA of deseasonalised RV times forward seasonal sum
    seas_fwd = np.array([prof[(minute[o] + np.arange(H)) % MIN_PER_DAY].sum() for o in origins])
    hourly_rv = cs[origins] - cs[origins - 60]
    seas_back = np.array([prof[(minute[o] - 60 + np.arange(60)) % MIN_PER_DAY].sum() for o in origins])
    des = hourly_rv / seas_back
    lvl = np.empty(len(origins))
    s = des[:24].mean()
    lam = 0.97
    for i in range(len(origins)):
        lvl[i] = s
        s = lam * s + (1 - lam) * min(des[i], 20 * s)    # winsorised so one spike doesn't dominate
    base_var = lvl * seas_fwd

    # events inside each window: tier and position (minutes after origin)
    pos = np.full((len(origins), 3), np.nan)       # earliest position per tier
    j = np.searchsorted(ev_min, origins, side="left")
    jj = np.searchsorted(ev_min, origins + H, side="left")
    in_news = jj > j
    for i in np.where(in_news)[0]:
        for e in range(j[i], jj[i]):
            t = tiers[e]
            p = ev_min[e] - origins[i]
            if np.isnan(pos[i, t]):
                pos[i, t] = p
    hr = minute[origins] / 60
    sess = np.where(hr < 7, 0, np.where(hr < 12, 1, np.where(hr < 16, 2, 3)))
    top_tier = np.where(in_news, np.nanargmin(np.where(np.isnan(pos), np.inf, np.arange(3)[None, :] + 0 * pos), axis=1), -1)
    return dict(origins=origins, rv=rv_fwd, move=move, base=base_var, pos=pos, news=in_news, sess=sess, tier=top_tier)


def fit_kernel(D, tr):
    """Learn m_tier and the position weight curve from training origins only.

    var_adj = base * (1 + sum_t m_t * w(pos_t)),  w(p) = fraction of the post-event decay that falls inside
    the window (computed with a half-life estimated by grid search). Pure ex-ante inputs: tier and scheduled time.
    """
    best = None
    for hl in (4.0, 8.0, 16.0, 32.0):
        kk = np.arange(0, 240)
        dec = np.exp(-np.log(2) * kk / hl)
        tot = dec.sum()

        def w(p):
            out = np.zeros_like(p)
            ok = ~np.isnan(p)
            out[ok] = np.array([dec[: int(H - q)].sum() / tot for q in p[ok]])
            return out

        W = np.column_stack([w(D["pos"][:, t]) for t in range(3)])
        ratio = D["rv"] / D["base"]
        m = np.zeros(3)
        for t in range(3):
            sel = tr & (W[:, t] > 0)
            if sel.sum() >= 10:
                # median-based robust estimate of the excess variance per unit weight
                m[t] = max(np.median((ratio[sel] - 1.0) / W[sel, t]), 0.0)
        adj = D["base"] * (1.0 + W @ m)
        loss = np.mean(D["rv"][tr] / adj[tr] - np.log(D["rv"][tr] / adj[tr]) - 1)   # QLIKE on training data
        if best is None or loss < best[0]:
            best = (loss, hl, m, adj)
    return best


def aci(scores, buckets, alpha=ALPHA, gamma=0.005, start=500, window=2000):
    q = np.full(len(scores), np.nan)
    for b in np.unique(buckets):
        idx = np.where(buckets == b)[0]
        a = alpha
        hist = []
        for k in idx:
            h = np.asarray(hist[-window:]) if len(hist) >= 20 else None
            if h is None:
                q[k] = np.nan
            else:
                q[k] = np.inf if a <= 0 else (0.0 if a >= 1 else np.quantile(h, 1 - a))
                a += gamma * (alpha - float(scores[k] > q[k]))
            hist.append(scores[k])
    return q


def pid(scores, alpha=ALPHA, lr=0.05, ki=0.5, start=500):
    q = np.full(len(scores), np.nan)
    qt = np.quantile(scores[:start], 1 - alpha)
    err_sum = 0.0
    for t in range(start, len(scores)):
        q[t] = qt + ki * np.tanh(err_sum / 50.0) * np.quantile(scores[:t], 0.5)
        e = float(scores[t] > q[t])
        err_sum += e - alpha
        qt += lr * (e - alpha) * np.quantile(scores[max(0, t - 500):t], 0.5)
    return q


def spci_lite(scores, alpha=ALPHA, lags=5, refit=250, window=2000, start=500):
    from sklearn.linear_model import QuantileRegressor
    q = np.full(len(scores), np.nan)
    X = np.column_stack([np.r_[np.full(l, np.nan), scores[:-l]] for l in range(1, lags + 1)])
    model = None
    for t in range(start, len(scores)):
        if model is None or (t - start) % refit == 0:
            lo = max(lags, t - window)
            model = QuantileRegressor(quantile=1 - alpha, alpha=0.0, solver="highs").fit(X[lo:t], scores[lo:t])
        q[t] = max(model.predict(X[t:t + 1])[0], 0.0)
    return q


def evaluate(move, sd, q, mask):
    lo, hi = -q * sd, q * sd
    cov = (move >= lo) & (move <= hi)
    width = hi - lo
    wink = width + (2 / ALPHA) * ((lo - move) * (move < lo) + (move - hi) * (move > hi))
    return cov[mask].mean(), width[mask].mean(), wink[mask].mean()


def run(seed, scenario):
    ret, minute, ev_min, tiers = simulate(seed, scenario)
    D = build(ret, minute, ev_min, tiers)
    n = len(D["origins"])
    tr = np.arange(n) < n // 2          # first half: fit kernel and warm up; second half: score
    te = ~tr
    loss, hl, m, adj = fit_kernel(D, tr)

    sd_b = np.sqrt(D["base"])
    sd_k = np.sqrt(adj)
    sc_b = np.abs(D["move"]) / sd_b
    sc_k = np.abs(D["move"]) / sd_k
    sess_news = np.where(D["news"], 9, D["sess"])
    sess_tier = np.where(D["news"], 10 + D["tier"], D["sess"])
    Q = {
        "global_aci": (sd_b, aci(sc_b, np.zeros(n, int))),
        "mondrian": (sd_b, aci(sc_b, sess_news)),
        "pid": (sd_b, pid(sc_b)),
        "spci_lite": (sd_b, spci_lite(sc_b)),
        "kernel_global": (sd_k, aci(sc_k, np.zeros(n, int))),
        "kernel": (sd_k, aci(sc_k, sess_tier)),
    }
    groups = {"all": te, "news": te & D["news"], "calm": te & ~D["news"]}
    if scenario == "hetero":
        for t in range(3):
            groups[f"tier{t}"] = te & D["news"] & (D["tier"] == t)
    out = {}
    for name, (sd, q) in Q.items():
        ok = np.isfinite(q)
        out[name] = {g: evaluate(D["move"], sd, np.nan_to_num(q, nan=np.inf), msk & ok) for g, msk in groups.items()}
    out["_kernel"] = {"half_life": hl, "m": m.round(2).tolist()}
    return out


if __name__ == "__main__":
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    import json
    res = {}
    for scen in ("hetero", "homog"):
        res[scen] = [run(1000 + s, scen) for s in range(reps)]
        print(scen, "done", flush=True)
    json.dump(res, open("research/sims/sim_event_kernel.json", "w"))
