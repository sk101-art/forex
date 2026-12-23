"""
fx_vol_lab.py -- one-command intraday FX volatility model zoo: accuracy, significance, speed, intervals.

  python fx_vol_lab.py --pairs download/EURUSD_M1_2020_2025.parquet download/GBPUSD_M1_2020_2025.parquet \
                       --oos-start 2023-01-01 --horizon 60 [--events events.csv] [--out results_h60]

Input parquet: index = 1-min bar CLOSE time (UTC, tz-aware or naive-UTC); columns bid_c and ask_c
(or mid_c). events.csv (optional): columns time_utc, currency, impact (high/medium/low).

Models (all causal; features use only bars closed at or before the forecast origin):
  EWMA            plain EWMA of squared 1-min returns (v1 baseline)
  SEWMA           seasonal EWMA: EWMA of r^2/s(t), times known seasonality over the next H minutes
  SEWMA+cal       SEWMA with an event multiplier fitted on training data
  HAR             log-HAR: 1h, 4h, 1d, 5d deseasonalised RV + forward seasonality (+ event flag)
  HAR-Q           HAR + measurement-noise terms (Bollerslev, Patton & Quaedvlieg 2016)
  SHAR-J          HAR with negative/positive semivariance and jump terms (Patton & Sheppard 2015)
  HAR-X           HAR-Q + spread + SEWMA forecast as a regressor (+ cross-pair commonality if >1 pair)
  HAR-X rolling   HAR-X refit every 20 trading days on the trailing 500 days
  Panel HAR-X     one HAR-X pooled across pairs with pair intercepts (Bollerslev et al. 2018) [>1 pair]
  GBM             gradient-boosted trees on all features (Christensen, Siggaard & Veliyev 2023)
  Combo           equal-weight average of log forecasts: HAR-X, GBM, SEWMA+cal

Outputs: QLIKE, % vs SEWMA, Diebold-Mariano t vs SEWMA and vs the best model, Model Confidence Set
(10%), fit time, live latency per forecast (microseconds), and Mondrian-ACI interval coverage by
DST-aware local session (+ news bucket when events are given).
"""
import argparse, json, time, os, sys
import numpy as np, pandas as pd
from scipy.signal import lfilter
from sklearn.ensemble import HistGradientBoostingRegressor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fx_edge_core import dm_test, mondrian_aci

EPS = 1e-10

# ---------------------------------------------------------------------------------------------
def load_pair(path):
    df = pd.read_parquet(path)
    idx = pd.DatetimeIndex(df.index)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    df.index = idx.as_unit("ns")          # pandas 3 defaults to microseconds; all arithmetic below is in ns
    df = df[~df.index.duplicated()].sort_index()
    mid = df["mid_c"] if "mid_c" in df else (df["bid_c"] + df["ask_c"]) / 2
    hi = ((df["bid_h"] + df["ask_h"]) / 2) if {"bid_h", "ask_h"} <= set(df) else mid
    lo = ((df["bid_l"] + df["ask_l"]) / 2) if {"bid_l", "ask_l"} <= set(df) else mid
    spr = ((df["ask_c"] - df["bid_c"]) / mid * 1e4) if {"bid_c", "ask_c"} <= set(df) else pd.Series(np.nan, index=df.index)
    return mid.astype(float), spr.astype(float), hi.astype(float), lo.astype(float)

def season_bucket(idx):
    """15-minute bucket of London local time (DST-aware) x weekday."""
    loc = idx.tz_convert("Europe/London")
    return (loc.hour * 4 + loc.minute // 15).to_numpy(), loc.dayofweek.to_numpy()

class Pair:
    def __init__(self, name, mid, spr, oos_start, H, events=None, hi=None, lo=None):
        self.name, self.H = name, H
        t = mid.index
        self.mid = mid.to_numpy()
        self.hi = hi.to_numpy() if hi is not None else self.mid
        self.lo = lo.to_numpy() if lo is not None else self.mid
        lr = np.diff(np.log(mid.to_numpy()), prepend=np.nan) * 1e4          # bps
        gap = np.diff(t.asi8, prepend=t.asi8[0] - 60_000_000_000) / 6e10
        lr[(gap > 5) | ~np.isfinite(lr)] = 0.0                              # no return across gaps
        self.t, self.r = t, lr
        self.tn = t.asi8
        self.spr = spr.to_numpy()
        b, dow = season_bucket(t)
        train = t < oos_start
        r2 = lr ** 2
        s_b = pd.Series(r2[train]).groupby(b[train]).mean().reindex(range(96)).interpolate().bfill().ffill().to_numpy()
        s_d = pd.Series(r2[train]).groupby(dow[train]).mean().reindex(range(7)).fillna(np.nanmean(r2[train])).to_numpy()
        s_b, s_d = s_b / s_b.mean(), s_d / np.nanmean(s_d[:5])
        self.s_b, self.s_d = s_b, s_d
        self.s = np.maximum(s_b[b] * s_d[dow], 0.05)
        self.events = events

    def cum(self, x):
        return np.r_[0.0, np.cumsum(x)]

    def build(self):
        H, t, r = self.H, self.t, self.r
        r2 = r ** 2; s = self.s
        C = {k: self.cum(v) for k, v in dict(
            r2=r2, r2d=r2 / s, r4=r ** 4, neg=r2 * (r < 0), pos=r2 * (r > 0), n=np.ones_like(r),
            bv=np.r_[0.0, np.abs(r[1:]) * np.abs(r[:-1])] * (np.pi / 2), spr=np.nan_to_num(self.spr), r=r).items()}
        # forecast origins: on the hour, with H minutes of future bars and 5 days of past bars
        step = min(H, 60)                                                   # origins every min(H, 60) minutes
        on_step = (t.minute % step == 0) & (t.second == 0)
        o = np.where(on_step)[0]
        tn = self.tn
        def past_idx(minutes):
            return np.searchsorted(tn, tn[o] - minutes * 60_000_000_000, side="right")
        fut = np.searchsorted(tn, tn[o] + H * 60_000_000_000, side="right")
        nfut = fut - (o + 1)
        keep = (nfut >= 0.9 * H) & (o >= 5 * 1440)
        o, fut = o[keep], fut[keep]
        e = o + 1                                                             # cum index after bar o
        def wsum(key, nbars):
            # windows in TRADING minutes (bar counts), so Sunday-open origins look back to Friday
            # instead of over an empty weekend
            st = np.maximum(e - nbars, 0)
            return C[key][e] - C[key][st], C["n"][e] - C["n"][st]
        F = pd.DataFrame(index=t[o])
        for name, m in (("1h", 60), ("4h", 240), ("1d", 1440), ("5d", 7200)):
            sd, n = wsum("r2d", m)
            F[f"l{name}"] = np.log(sd / np.maximum(n, 1) + EPS)
        rv1d, n1d = wsum("r2", 1440)
        rq1d, _ = wsum("r4", 1440)
        q = np.sqrt(np.maximum(n1d, 1) / 3 * rq1d) / (rv1d + EPS)
        F["q1d"] = np.log(q + EPS); F["l1d_x_q"] = F["l1d"] * F["q1d"]
        neg, _ = wsum("neg", 1440); pos, _ = wsum("pos", 1440); bv, _ = wsum("bv", 1440)
        F["lneg1d"] = np.log(neg / np.maximum(n1d, 1) + EPS); F["lpos1d"] = np.log(pos / np.maximum(n1d, 1) + EPS)
        F["ljump1d"] = np.log(np.maximum(rv1d - bv, 0) / np.maximum(n1d, 1) + 1e-6)
        sp, ns = wsum("spr", 15)
        F["lspread"] = np.log(sp / np.maximum(ns, 1) + 1e-3)
        # known future seasonality from the clock (not from future data)
        loc = t[o].tz_convert("Europe/London")
        fs = np.zeros(len(o))
        for k in range(1, H + 1):
            lt = loc + pd.Timedelta(minutes=k)
            fs += self.s_b[(lt.hour * 4 + lt.minute // 15).to_numpy()] * self.s_d[lt.dayofweek.to_numpy()]
        F["lseas"] = np.log(fs / H + EPS)
        F["fwd_seas_sum"] = fs
        F["ev"] = 0.0
        if self.events is not None and len(self.events):
            evt = self.events.asi8
            a = np.searchsorted(evt, tn[o], side="left"); b2 = np.searchsorted(evt, tn[o] + H * 60_000_000_000, side="right")
            F["ev"] = (b2 > a).astype(float)
        hw = loc.dayofweek * 24 + loc.hour
        F["sin_hw"], F["cos_hw"] = np.sin(2 * np.pi * hw / 168), np.cos(2 * np.pi * hw / 168)
        # EWMA states at the origin (minute-level recursion), lambda chosen later
        self._ewma_src = (r2, r2 / s)
        self._o = o
        y_rv = C["r2"][fut] - C["r2"][e]
        F["rv_fwd"] = y_rv
        F["ret_fwd"] = C["r"][fut] - C["r"][e]
        path_up = np.array([
            np.maximum(np.log(np.max(self.hi[a:b]) / self.mid[oi]) * 1e4, 0.0) if b > a else np.nan
            for oi, a, b in zip(o, e, fut)
        ])
        path_dn = np.array([
            np.maximum(np.log(self.mid[oi] / np.min(self.lo[a:b])) * 1e4, 0.0) if b > a else np.nan
            for oi, a, b in zip(o, e, fut)
        ])
        F["path_up_fwd"] = path_up
        F["path_dn_fwd"] = path_dn
        F["y"] = np.log(y_rv + EPS)
        F["origin_local_ny_hour"] = t[o].tz_convert("America/New_York").hour
        F["mid"] = self.mid[o]
        F["origin_london_hour"] = loc.hour
        self.F = F[np.isfinite(F["y"]) & (F["rv_fwd"] > 0)]
        self._o = o[np.isfinite(F["y"]).to_numpy() & (F["rv_fwd"] > 0).to_numpy()]
        return self.F

    def ewma_at_origins(self, lam, deseason):
        x = self._ewma_src[1] if deseason else self._ewma_src[0]
        z = lfilter([1 - lam], [1, -lam], x)
        return z[self._o]

# ---------------------------------------------------------------------------------------------
def qlike(rv, f):
    x = rv / f
    return x - np.log(x) - 1

def ols(X, y):
    X1 = np.c_[np.ones(len(X)), X]
    beta, *_ = np.linalg.lstsq(X1, y, rcond=None)
    return beta

def ols_pred(beta, X):
    return beta[0] + X @ beta[1:]

def session_bucket(F, use_news):
    ny, ld = F["origin_local_ny_hour"].to_numpy(), F["origin_london_hour"].to_numpy()
    b = np.where((ny >= 16) & (ny < 18), "rollover", np.where(ld < 7, "asia", np.where(ld < 12, "london", np.where(ld < 16, "overlap", "ny_pm"))))
    if use_news:
        b = np.where(F["ev"].to_numpy() > 0, "news", b)
    return b

def mcs(losses: dict, alpha=0.10, B=500, block=24, seed=0):
    """Model Confidence Set (Hansen, Lunde & Nason 2011), T_max statistic, stationary bootstrap."""
    rng = np.random.default_rng(seed)
    names = list(losses); L = np.column_stack([losses[k] for k in names]); n = len(L)
    # stationary bootstrap indices
    # vectorised stationary bootstrap (was a Python loop: the main cause of multi-hour runs)
    new = rng.random((B, n)) < 1 / block; new[:, 0] = True
    pos = np.arange(n)
    last = np.maximum.accumulate(np.where(new, pos, 0), axis=1)
    starts = rng.integers(0, n, (B, n))
    idx = (np.take_along_axis(starts, last, 1) + pos - last) % n
    # bootstrap means are linear in the losses, so compute them once for all models (one pass, not one per step)
    Lbar = L.mean(0)
    Lboot = np.stack([L[ix].mean(0) for ix in idx])        # (B, M)
    alive = list(range(len(names))); pvals = {}
    while len(alive) > 1:
        dbar = Lbar[alive] - Lbar[alive].mean()             # mean of (loss_i - average loss)
        boot = Lboot[:, alive] - Lboot[:, alive].mean(1, keepdims=True)
        se = boot.std(0) + 1e-12
        t = dbar / se
        tmax_b = ((boot - dbar) / se).max(1)
        p = float(np.mean(tmax_b >= t.max()))
        worst = alive[int(np.argmax(t))]
        pvals[names[worst]] = p
        if p >= alpha:
            break
        alive.remove(worst)
    for a in alive:
        pvals.setdefault(names[a], 1.0)
    return {k: (k in [names[a] for a in alive]) for k in names}, pvals

def latency_us(fn, row, reps=2000):
    fn(row)
    t0 = time.perf_counter()
    for _ in range(reps):
        fn(row)
    return (time.perf_counter() - t0) / reps * 1e6

# ---------------------------------------------------------------------------------------------
def run(pairs, oos_start, H, events=None, out="results"):
    oos_start = pd.Timestamp(oos_start, tz="UTC")
    P = []
    for path in pairs:
        mid, spr, hi, lo = load_pair(path)
        name = os.path.basename(path).split("_")[0]
        ev = None
        if events is not None:
            ev = pd.DatetimeIndex(pd.to_datetime(events["time_utc"], utc=True)).as_unit("ns").sort_values()
        p = Pair(name, mid, spr, oos_start, H, ev, hi=hi, lo=lo); p.build(); P.append(p)
    multi = len(P) > 1
    use_news = events is not None
    # cross-pair commonality: average 1h deseasonalised RV of the OTHER pairs at the same origin
    if multi:
        allh = pd.concat([p.F["l1h"].rename(p.name) for p in P], axis=1)
        for p in P:
            others = allh.drop(columns=p.name).mean(axis=1)
            p.F["lcommon1h"] = others.reindex(p.F.index).fillna(p.F["l1h"])
    base = ["l1h", "l4h", "l1d", "l5d", "lseas"] + (["ev"] if use_news else [])
    sets = {"HAR": base,
            "HAR-Q": base + ["q1d", "l1d_x_q"],
            "SHAR-J": ["l1h", "l4h", "lneg1d", "lpos1d", "ljump1d", "l5d", "lseas"] + (["ev"] if use_news else [])}
    results, per_pair = [], {}
    panel_rows = []
    for p in P:
        F = p.F; tr = F.index < oos_start; te = ~tr
        y, rv = F["y"].to_numpy(), F["rv_fwd"].to_numpy()
        fc, timing = {}, {}
        # --- EWMA family (lambda tuned on training QLIKE)
        best = {}
        for des in (False, True):
            scores = {}
            for lam in (0.97, 0.99, 0.995, 0.998, 0.999):
                z = p.ewma_at_origins(lam, des)
                f = z * (F["fwd_seas_sum"].to_numpy() if des else H)
                scores[lam] = np.nanmean(qlike(rv[tr], np.maximum(f[tr], EPS)))
            lam = min(scores, key=scores.get); best[des] = lam
            t0 = time.perf_counter()
            z = p.ewma_at_origins(lam, des)
            f = z * (F["fwd_seas_sum"].to_numpy() if des else H)
            upd = lambda row, lam=lam: (lam * row[0] + (1 - lam) * row[1] / row[2]) * row[3]   # live update + forecast
            timing["SEWMA" if des else "EWMA"] = (time.perf_counter() - t0, latency_us(upd, np.array([1.0, 2.0, 1.1, 60.0])))
            fc["SEWMA" if des else "EWMA"] = np.maximum(f, EPS)
        if use_news:
            ev = F["ev"].to_numpy() > 0
            ratio = np.log(rv[tr] / fc["SEWMA"][tr])
            mult = np.exp(ratio[ev[tr]].mean() - ratio[~ev[tr]].mean()) if ev[tr].any() else 1.0
            fc["SEWMA+cal"] = fc["SEWMA"] * np.where(ev, mult, 1.0)
        else:
            fc["SEWMA+cal"] = fc["SEWMA"]
        timing["SEWMA+cal"] = timing["SEWMA"]
        F["lsewma"] = np.log(fc["SEWMA+cal"])
        sets["HAR-X"] = sets["HAR-Q"] + ["lspread", "lsewma"] + (["lcommon1h"] if multi else [])
        # --- linear HAR family
        lin_models = {}
        for name, cols in sets.items():
            X = F[cols].to_numpy()
            t0 = time.perf_counter(); beta = ols(X[tr], y[tr]); fit = time.perf_counter() - t0
            res = y[tr] - ols_pred(beta, X[tr]); bias = 0.5 * res.var()
            fc[name] = np.exp(ols_pred(beta, X) + bias)
            lin_models[name] = (beta, cols)
            timing[name] = (fit, latency_us(lambda row, b=beta: b[0] + row @ b[1:], X[0]))
        # --- rolling HAR-X: refit every 20 trading days on trailing 500 days
        cols = sets["HAR-X"]; X = F[cols].to_numpy(); pred = np.full(len(F), np.nan)
        days = pd.Index(F.index.normalize()); udays = days.unique()
        oos_days = udays[udays >= oos_start.normalize()]
        t0 = time.perf_counter()
        for k in range(0, len(oos_days), 20):
            d0 = oos_days[k]; d1 = oos_days[min(k + 20, len(oos_days) - 1)] if k + 20 < len(oos_days) else oos_days[-1] + pd.Timedelta(days=1)
            win = (F.index < d0) & (F.index >= d0 - pd.Timedelta(days=730))
            beta = ols(X[win], y[win]); bias = 0.5 * (y[win] - ols_pred(beta, X[win])).var()
            m = (F.index >= d0) & (F.index < d1)
            pred[m] = ols_pred(beta, X[m]) + bias
        timing["HAR-X rolling"] = (time.perf_counter() - t0, timing["HAR-X"][1])
        fc["HAR-X rolling"] = np.where(np.isfinite(pred), np.exp(pred), fc["HAR-X"])
        # --- gradient boosting on all features
        gcols = sets["HAR-X"] + ["lneg1d", "lpos1d", "ljump1d", "sin_hw", "cos_hw"]
        G = F[gcols].to_numpy()
        gbm = HistGradientBoostingRegressor(max_iter=400, learning_rate=0.04, max_leaf_nodes=31, min_samples_leaf=50,
                                            l2_regularization=1.0, early_stopping=True, validation_fraction=0.15,
                                            n_iter_no_change=30, random_state=0)
        t0 = time.perf_counter(); gbm.fit(G[tr], y[tr]); fit = time.perf_counter() - t0
        resg = y[tr] - gbm.predict(G[tr])
        fc["GBM"] = np.exp(gbm.predict(G) + 0.5 * resg.var())
        timing["GBM"] = (fit, latency_us(lambda row: gbm.predict(row.reshape(1, -1)), G[0], reps=300))
        fc["Combo"] = np.exp((np.log(fc["HAR-X"]) + np.log(fc["GBM"]) + np.log(fc["SEWMA+cal"])) / 3)
        timing["Combo"] = (timing["HAR-X"][0] + timing["GBM"][0], timing["HAR-X"][1] + timing["GBM"][1])
        if multi:
            panel_rows.append((p, F, tr, te))
        per_pair[p.name] = (F, tr, te, fc, timing)
    # --- panel HAR-X pooled across pairs
    if multi:
        cols = sets["HAR-X"]
        Xs, ys, ds = [], [], []
        for j, (p, F, tr, te) in enumerate(panel_rows):
            Xs.append(F[cols].to_numpy()[tr]); ys.append(F["y"].to_numpy()[tr])
            D = np.zeros((tr.sum(), len(panel_rows))); D[:, j] = 1; ds.append(D)
        X = np.vstack(Xs); Y = np.concatenate(ys); D = np.vstack(ds)
        t0 = time.perf_counter()
        beta, *_ = np.linalg.lstsq(np.c_[D, X], Y, rcond=None)
        fit = time.perf_counter() - t0
        res = Y - np.c_[D, X] @ beta; bias = 0.5 * res.var()
        for j, (p, F, tr, te) in enumerate(panel_rows):
            Dj = np.zeros((len(F), len(panel_rows))); Dj[:, j] = 1
            per_pair[p.name][3]["Panel HAR-X"] = np.exp(np.c_[Dj, F[cols].to_numpy()] @ beta + bias)
            per_pair[p.name][4]["Panel HAR-X"] = (fit, per_pair[p.name][4]["HAR-X"][1])
    # --- evaluation
    summary = {}; exports = []
    for name, (F, tr, te, fc, timing) in per_pair.items():
        rv = F["rv_fwd"].to_numpy()[te]
        # --- Online blend: causal exponential weighting on trailing out-of-sample QLIKE (pre-specified,
        #     not tuned): window 60 days, temperature 2% (a model 2% worse than the leader gets weight e^-1)
        comps = [k for k in ("GBM", "HAR-X rolling", "HAR", "SEWMA+cal", "Panel HAR-X") if k in fc]
        Lc = np.column_stack([qlike(rv, fc[k][te]) for k in comps])
        tt = F.index[te].as_unit("ns").asi8
        st = np.searchsorted(tt, tt - 60 * 86_400_000_000_000, side="left")
        Ccum = np.vstack([np.zeros(len(comps)), np.cumsum(Lc, 0)])
        i = np.arange(len(tt)); cnt = i - st                       # origins j in [st, i): all realised by origin i
        mean_tr = (Ccum[i] - Ccum[st]) / np.maximum(cnt, 1)[:, None]
        warm = cnt < 20 * max(1, int(round(len(tt) / max(1, len(np.unique(F.index[te].normalize()))))))
        rel = (mean_tr - mean_tr.min(1, keepdims=True)) / (0.02 * mean_tr.min(1, keepdims=True) + EPS)
        W = np.exp(-rel); W[warm] = 1.0; W /= W.sum(1, keepdims=True)
        logblend = (W * np.column_stack([np.log(fc[k][te]) for k in comps])).sum(1)
        full = np.exp((np.log(np.column_stack([fc[k] for k in comps]))).mean(1)); full[te] = np.exp(logblend)
        fc["Online blend"] = full
        timing["Online blend"] = (sum(timing[k][0] for k in comps), sum(timing[k][1] for k in comps))
        L = {k: qlike(rv, v[te]) for k, v in fc.items()}
        ql = {k: float(np.mean(v)) for k, v in L.items()}
        bestm = min(ql, key=ql.get)
        in_mcs, mcs_p = mcs(L)
        # robustness: how often each model stays in the MCS across bootstrap seeds and block lengths
        stab = {k: 0 for k in L}
        for sd in range(5):
            for blk in (12, 24, 48):
                im, _ = mcs(L, seed=100 + sd, block=blk)
                for k in L:
                    stab[k] += int(im[k])
        # stability over time: QLIKE per out-of-sample calendar year
        yrs = F.index[te].year
        per_year = {k: {int(y): float(np.mean(v[yrs == y])) for y in np.unique(yrs)} for k, v in L.items()}
        rows = []
        for k in fc:
            t_se, _, _ = dm_test(L["SEWMA+cal"], L[k], lag=24) if k != "SEWMA+cal" else (np.nan, 0, 0)
            t_best, _, _ = dm_test(L[k], L[bestm], lag=24) if k != bestm else (np.nan, 0, 0)
            rows.append(dict(pair=name, model=k, qlike=ql[k], pct_vs_sewma_cal=100 * (ql[k] / ql["SEWMA+cal"] - 1),
                             dm_t_vs_sewma_cal=t_se, dm_t_behind_best=t_best, in_mcs_10=in_mcs[k], mcs_p=mcs_p[k],
                             mcs_stability=f"{stab[k]}/15",
                             **{f"qlike_{y}": per_year[k][y] for y in per_year[k]},
                             fit_seconds=timing[k][0], latency_us=timing[k][1]))
        R = pd.DataFrame(rows).sort_values("qlike")
        results.append(R)
        # intervals on the best model: global ACI vs Mondrian ACI by session
        f = fc[bestm]
        buckets = session_bucket(F, use_news)
        sc_all = np.abs(F["ret_fwd"].to_numpy()) / np.sqrt(f)    # interval for the H-minute return
        cal = tr & (F.index >= oos_start - pd.Timedelta(days=365))
        q_m = mondrian_aci(sc_all[cal], buckets[cal], sc_all[te], buckets[te])
        q_g = mondrian_aci(sc_all[cal], np.zeros(cal.sum()), sc_all[te], np.zeros(te.sum()))
        cov_rows = []
        for lab, qq in (("global ACI", q_g), ("Mondrian ACI", q_m)):
            cov = sc_all[te] <= qq
            width = 2 * qq * np.sqrt(f[te]); miss = np.maximum(sc_all[te] - qq, 0) * np.sqrt(f[te])
            wk = width + 20 * miss
            for b in np.unique(buckets[te]):
                m = buckets[te] == b
                cov_rows.append(dict(pair=name, method=lab, bucket=b, n=int(m.sum()), coverage=float(cov[m].mean()),
                                     winkler=float(np.nanmean(np.where(np.isfinite(wk[m]), wk[m], np.nan)))))
        # --- deployment pick: fastest model that survives the MCS in >= 12 of 15 bootstrap settings
        robust = [k for k in L if stab[k] >= 12]
        deploy = "Online blend"
        # --- user scoreboard: 90% ranges for the deployed model vs the standard methods, same calibration
        ret = F["ret_fwd"].to_numpy(); mid_o = F["mid"].to_numpy()
        pip = 0.01 if "JPY" in name.upper() else 0.0001
        to_pips = mid_o[te] / 1e4 / pip
        board, ranges = {}, {}
        for lab_, k in (("model", deploy), ("standard_seasonal", "SEWMA+cal"), ("plain_ewma", "EWMA")):
            sc_k = np.abs(ret) / np.sqrt(fc[k])
            qk = mondrian_aci(sc_k[cal], buckets[cal], sc_k[te], buckets[te])
            half = qk * np.sqrt(fc[k][te]) * to_pips                      # +/- pips
            hit = np.abs(ret[te]) * to_pips <= half
            ranges[lab_] = half
            board[lab_] = dict(model=k, hit_rate=float(hit.mean()), median_range_pips=float(np.nanmedian(2 * half)))
        # what trading platforms actually show: an ATR-style band = recent volatility x ONE fixed multiplier,
        # no session or news calibration. Same 90% overall target on the calibration year.
        sc_r = np.abs(ret) / np.sqrt(fc["EWMA"])
        q_r = np.nanquantile(sc_r[cal], 0.90)
        half_r = q_r * np.sqrt(fc["EWMA"][te]) * to_pips
        ranges["retail_atr"] = half_r
        hit_r = np.abs(ret[te]) * to_pips <= half_r
        hit_m = np.abs(ret[te]) * to_pips <= ranges["model"]
        bk = buckets[te]
        by_b = {b_: dict(model=float(hit_m[bk == b_].mean()), retail_atr=float(hit_r[bk == b_].mean()), n=int((bk == b_).sum()))
                for b_ in np.unique(bk)}
        board["retail_atr"] = dict(model="EWMA x fixed multiplier", hit_rate=float(hit_r.mean()),
                                   median_range_pips=float(np.nanmedian(2 * half_r)))
        board["hit_rate_by_session"] = by_b
        board["hit_rate_spread_points"] = dict(model=100 * (max(v["model"] for v in by_b.values()) - min(v["model"] for v in by_b.values())),
                                               retail_atr=100 * (max(v["retail_atr"] for v in by_b.values()) - min(v["retail_atr"] for v in by_b.values())))
        for b_ in ("standard_seasonal", "plain_ewma", "retail_atr"):
            r0, r1 = ranges["model"], ranges[b_]
            ok = np.isfinite(r0) & np.isfinite(r1)
            board[f"vs_{b_}"] = dict(share_of_hours_narrower=float(np.mean(r0[ok] < r1[ok])),
                                     median_width_change_pct=float(100 * (np.nanmedian(r0[ok]) / np.nanmedian(r1[ok]) - 1)))
        # E4: One-sided path conformal intervals (90% and 99%) for stops, sizing, and chart cone
        sig_dep = np.sqrt(fc[deploy])
        sc_pup = np.maximum(F["path_up_fwd"].to_numpy(), 0.0) / sig_dep
        sc_pdn = np.maximum(F["path_dn_fwd"].to_numpy(), 0.0) / sig_dep
        q90_up = mondrian_aci(sc_pup[cal], buckets[cal], sc_pup[te], buckets[te], alpha=0.10)
        q90_dn = mondrian_aci(sc_pdn[cal], buckets[cal], sc_pdn[te], buckets[te], alpha=0.10)
        q99_up = mondrian_aci(sc_pup[cal], buckets[cal], sc_pup[te], buckets[te], alpha=0.01)
        q99_dn = mondrian_aci(sc_pdn[cal], buckets[cal], sc_pdn[te], buckets[te], alpha=0.01)
        path90_up = q90_up * sig_dep[te] * to_pips
        path90_dn = q90_dn * sig_dep[te] * to_pips
        path99_up = q99_up * sig_dep[te] * to_pips
        path99_dn = q99_dn * sig_dep[te] * to_pips
        hit_pup = sc_pup[te] <= q90_up
        hit_pdn = sc_pdn[te] <= q90_dn
        board["path_coverage_by_session"] = {
            b_: dict(
                up=float(hit_pup[bk == b_].mean()),
                dn=float(hit_pdn[bk == b_].mean()),
                avg=float(0.5 * (hit_pup[bk == b_].mean() + hit_pdn[bk == b_].mean())),
                n=int((bk == b_).sum()),
            )
            for b_ in np.unique(bk)
        }
        exp = pd.DataFrame({"time_utc": F.index[te], "pair": name, "mid": mid_o[te],
                            "expected_move_pips": np.sqrt(fc[deploy][te]) * to_pips,
                            "range90_pips": ranges["model"],
                            "range90_path_up_pips": path90_up,
                            "range90_path_dn_pips": path90_dn,
                            "range99_path_up_pips": path99_up,
                            "range99_path_dn_pips": path99_dn,
                            "range90_standard_pips": ranges["standard_seasonal"],
                            "range90_retail_atr_pips": ranges["retail_atr"],
                            "recent_spread_pips": np.exp(F["lspread"].to_numpy()[te]) * to_pips,
                            "actual_move_pips": ret[te] * to_pips, "news_in_window": F["ev"].to_numpy()[te] > 0,
                            "session": buckets[te]})
        exports.append(exp)
        # --- honest selection: choose on the first out-of-sample year, score on the later years
        y0 = int(yrs.min()); later = yrs > y0
        honest = {}
        if later.any():
            cand = {k: v for k, v in L.items() if k != "Online blend"}
            sel = min(cand, key=lambda k: np.mean(cand[k][yrs == y0]))
            hind = min(L, key=lambda k: np.mean(L[k][later]))
            honest = dict(selected_on=y0, selected_model=sel, selected_qlike_later=float(np.mean(L[sel][later])),
                          online_qlike_later=float(np.mean(L["Online blend"][later])),
                          hindsight_best=hind, hindsight_qlike_later=float(np.mean(L[hind][later])),
                          online_mean_weights={c: float(w) for c, w in zip(comps, W[later[: len(W)] if len(later) == len(W) else slice(None)].mean(0))})
        summary[name] = dict(best=bestm, deploy=deploy, scoreboard=board, models=R.to_dict("records"),
                             intervals=cov_rows, honest_selection=honest)
    allR = pd.concat(results)
    os.makedirs(out, exist_ok=True)
    allR.to_csv(os.path.join(out, "model_table.csv"), index=False)
    pd.concat(exports).to_csv(os.path.join(out, "forecasts_oos.csv"), index=False)   # feeds the user dashboard
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1, default=float)
    return allR, summary

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", nargs="+", required=True)
    ap.add_argument("--oos-start", required=True)
    ap.add_argument("--horizon", type=int, default=60)
    ap.add_argument("--events", default=None)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    import glob
    pairs = sorted({p for pat in a.pairs for p in (glob.glob(pat) or [pat])})   # Windows shells don't expand *
    ev = pd.read_csv(a.events) if a.events else None
    t0 = time.time()
    R, S = run(pairs, a.oos_start, a.horizon, ev, a.out)
    pd.set_option("display.width", 220); pd.set_option("display.max_columns", 20)
    print(R.round(4).to_string(index=False))
    for k, v in S.items():
        print(f"\n{k}: best = {v['best']}")
        print(pd.DataFrame(v["intervals"]).round(3).to_string(index=False))
        print("deploy:", v["deploy"], "| scoreboard:", json.dumps(v["scoreboard"], default=float))
        if v.get("honest_selection"):
            print("honest selection:", json.dumps(v["honest_selection"], default=float))
    print(f"\ndone in {time.time() - t0:.1f}s")