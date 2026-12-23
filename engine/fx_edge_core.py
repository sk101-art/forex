"""
fx_edge_core.py -- drop-in fixes for FX-Edge Lab (tested in test_fx_edge_core.py).

  true_range_atr        ATR from real highs/lows (the notebook used M1 closes: ~31% too small)
  triple_barrier        time-window (not row-count) barriers on 1-min bid/ask bars; skips gaps
  null_entries          random-direction entries with the same filters, for the null test
  day_gate              day-clustered BH on discovery + confirmation on a hold-out
  deflated_sharpe       Bailey & Lopez de Prado (2014) DSR, a probability (pass at >= 0.95)
  pbo_cscv              probability of backtest overfitting (Bailey et al. 2017)
  LLRCusum              likelihood-ratio CUSUM kill switch with shadow re-entry
  conditional_coverage  coverage by bucket + Winkler interval score
"""
import itertools
import numpy as np
import pandas as pd
from scipy import stats


# ---------------------------------------------------------------------------------------------
def true_range_atr(bars: pd.DataFrame, n: int = 14) -> pd.Series:
    """bars: high, low, close (mid). Wilder-style true range, simple rolling mean."""
    prev = bars["close"].shift(1)
    tr = pd.concat([bars["high"] - bars["low"], (bars["high"] - prev).abs(),
                    (bars["low"] - prev).abs()], axis=1).max(axis=1)
    return pd.Series(tr.rolling(n).mean(), index=bars.index)


# ---------------------------------------------------------------------------------------------
def triple_barrier(m1: pd.DataFrame, events: pd.DataFrame, pt=2.0, sl=1.0,
                   max_minutes=60, slip_R=0.05, max_gap_minutes=5) -> pd.DataFrame:
    """m1 index = bar CLOSE time (UTC); cols bid_o/h/l/c, ask_o/h/l/c.
    events index = signal bar close time; cols side (+1/-1), atr (price units).
    The holding window is defined in MINUTES. Trades whose window contains a data gap longer
    than max_gap_minutes (weekend, outage) are skipped instead of silently spanning it."""
    idx = pd.DatetimeIndex(m1.index)
    cols = {c: m1[c].to_numpy() for c in ["bid_o", "bid_h", "bid_l", "bid_c", "ask_o", "ask_h", "ask_l", "ask_c"]}
    ev_idx = pd.DatetimeIndex(events.index)
    ev_side = events["side"].to_numpy()
    ev_atr = events["atr"].to_numpy()
    out = []
    for row_i, t in enumerate(ev_idx):
        i = int(idx.searchsorted(t, side="right"))
        if i >= len(idx):
            break
        side, atr = int(ev_side[row_i]), float(ev_atr[row_i])
        if not np.isfinite(atr) or atr <= 0:
            continue
        t_open = idx[i] - pd.Timedelta(minutes=1)              # open time of the entry bar
        j = int(idx.searchsorted(t_open + pd.Timedelta(minutes=max_minutes), side="right"))
        win = slice(i, j)
        times = idx[win]
        if len(times) == 0 or (times[0] - t) > pd.Timedelta(minutes=max_gap_minutes):
            continue
        gaps = np.diff(np.r_[t.as_unit("ns").value, times.as_unit("ns").asi8]) / 6e10
        if gaps.max() > max_gap_minutes:
            continue
        if bool(times[-1] < t_open + pd.Timedelta(minutes=max_minutes - max_gap_minutes)):
            continue                                           # window cut short by a gap or end of data
        entry = cols["ask_o"][i] if side == 1 else cols["bid_o"][i]
        tp = entry + side * pt * atr
        stop = entry - side * sl * atr
        lo = cols["bid_l"][win] if side == 1 else cols["ask_l"][win]
        hi = cols["bid_h"][win] if side == 1 else cols["ask_h"][win]
        stop_hit = lo <= stop if side == 1 else hi >= stop
        tp_hit = hi >= tp if side == 1 else lo <= tp
        fs = int(stop_hit.argmax()) if stop_hit.any() else 10**9
        ft = int(tp_hit.argmax()) if tp_hit.any() else 10**9
        if fs <= ft and fs < 10**9:
            exit_px, k, hit = stop, fs, -1                     # pessimistic tie-break
        elif ft < 10**9:
            exit_px, k, hit = tp, ft, 1
        else:
            k, hit = len(times) - 1, 0
            exit_px = cols["bid_c"][i + k] if side == 1 else cols["ask_c"][i + k]
        out.append(dict(t=t, exit=times[k], side=side, hit=hit,
                        ret_R=side * (exit_px - entry) / atr - slip_R))
    return pd.DataFrame(out).set_index("t") if out else pd.DataFrame(columns=["exit", "side", "hit", "ret_R"])


def null_entries(events: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Same times, same ATR, random side. Run it through triple_barrier with identical settings;
    report signal lift = mean R(signal) - mean R(null)."""
    ev = events.copy()
    ev["side"] = rng.choice([-1, 1], len(ev))
    return ev


# ---------------------------------------------------------------------------------------------
def _bh(p, q):
    p = np.asarray(p, float)
    n = len(p)
    o = np.argsort(p)
    ok = p[o] <= q * np.arange(1, n + 1) / n
    k = int(np.where(ok)[0].max()) + 1 if ok.any() else 0
    keep = np.zeros(n, bool)
    keep[o[:k]] = True
    return keep


def _day_t_p(trades: pd.DataFrame) -> float:
    d_arr = pd.Series(trades.groupby("day")["net"].sum()).to_numpy(dtype=float)
    if len(d_arr) < 20:
        return 1.0
    sd = float(d_arr.std(ddof=1))
    if sd == 0:
        return 1.0
    t = float(d_arr.mean() / (sd / np.sqrt(len(d_arr))))
    return float(1 - stats.t.cdf(t, len(d_arr) - 1))


def day_gate(trades: pd.DataFrame, cell_col="cell", q=0.05, confirm_frac=1 / 3, min_trades=500):
    """trades: columns day (date), net (return net of costs), cell. Discovery = first 2/3 of days,
    BH across cells on day-clustered one-sided p; confirmation = last 1/3, p < 0.05 per cell."""
    days = np.sort(np.asarray(trades["day"].unique()))
    cut = days[int(len(days) * (1 - confirm_frac))]
    rows = []
    for c, g in trades.groupby(cell_col):
        g_df = pd.DataFrame(g)
        rows.append(dict(cell=c, n=len(g_df), p_dis=_day_t_p(pd.DataFrame(g_df.loc[g_df["day"] < cut])),
                         p_con=_day_t_p(pd.DataFrame(g_df.loc[g_df["day"] >= cut]))))
    r = pd.DataFrame(rows)
    r["bh_pass"] = _bh(r["p_dis"].to_numpy(), q)
    r["passed"] = r["bh_pass"] & (r["p_con"] < 0.05) & (r["n"] >= min_trades)
    return r


# ---------------------------------------------------------------------------------------------
def deflated_sharpe(returns, sr_trials, n_trials=None):
    """returns: the selected strategy's per-period returns. sr_trials: Sharpe ratios (same
    per-period units) of EVERY variant tried, including failures. Returns DSR in [0, 1]."""
    r = np.asarray(returns, float)
    T = len(r)
    sr = r.mean() / r.std(ddof=1)
    sk = stats.skew(r)
    ku = stats.kurtosis(r, fisher=False)
    srs = np.asarray(sr_trials, float)
    N = n_trials or len(srs)
    g = 0.5772156649
    sr0 = np.sqrt(srs.var(ddof=1)) * ((1 - g) * stats.norm.ppf(1 - 1 / N) + g * stats.norm.ppf(1 - 1 / (N * np.e)))
    z = (sr - sr0) * np.sqrt(T - 1) / np.sqrt(1 - sk * sr + (ku - 1) / 4 * sr ** 2)
    return float(stats.norm.cdf(z))


def pbo_cscv(perf: np.ndarray, S: int = 16) -> float:
    """perf: (T periods, M strategy variants) of returns. Combinatorially symmetric CV.
    Returns the probability that the in-sample best variant ranks below median out of sample."""
    T, M = perf.shape
    blocks = np.array_split(np.arange(T), S)

    def _sharpe(X):
        return X.mean(0) / (X.std(0, ddof=1) + 1e-12)

    logits = []
    for combo in itertools.combinations(range(S), S // 2):
        is_idx = np.concatenate([blocks[b] for b in combo])
        oos_idx = np.concatenate([blocks[b] for b in range(S) if b not in combo])
        best = int(np.argmax(_sharpe(perf[is_idx])))
        oos = _sharpe(perf[oos_idx])
        w = (stats.rankdata(oos)[best]) / (M + 1)
        logits.append(np.log(w / (1 - w)))
    return float(np.mean(np.array(logits) <= 0))


# ---------------------------------------------------------------------------------------------
class LLRCusum:
    """Kill switch between H0: per-trade mean = mu0 (backtest) and H1: mean = mu1 (dead edge, net
    of costs), both in trade-SD units. h = 5 gave ~3.5% false kills per 1,000 trades at mu0 = 0.04
    and ~12% at mu0 = 0.13 in simulation v2 (E3). After a kill the cell trades in shadow; it is
    reinstated when a fresh CUSUM in the other direction confirms H0 over `reinstate_after` trades."""
    def __init__(self, mu0, mu1=-0.10, sd=1.0, h=5.0, reinstate_after=200):
        self.mu0, self.mu1, self.sd, self.h, self.k = mu0, mu1, sd, h, reinstate_after
        self.S = 0.0
        self.live = True
        self.shadow = []

    def update(self, x):
        z = x / self.sd
        d = self.mu0 - self.mu1
        if self.live:
            self.S = max(0.0, self.S + d * ((self.mu0 + self.mu1) / 2 - z))
            if self.S > self.h:
                self.live, self.S, self.shadow = False, 0.0, []
        else:
            self.shadow.append(z)
            if len(self.shadow) >= self.k:
                s = np.asarray(self.shadow[-self.k:])
                llr = d * (s - (self.mu0 + self.mu1) / 2).sum()   # evidence for H0 over H1
                if llr > self.h:
                    self.live, self.S = True, 0.0
        return self.live


# ---------------------------------------------------------------------------------------------
def conditional_coverage(y, lo, hi, buckets: dict, alpha=0.10) -> pd.DataFrame:
    """y, lo, hi arrays; buckets: name -> boolean mask. Winkler score = width + (2/alpha)*miss."""
    y, lo, hi = map(np.asarray, (y, lo, hi))
    cov = (y >= lo) & (y <= hi)
    wk = (hi - lo) + (2 / alpha) * (np.maximum(lo - y, 0) + np.maximum(y - hi, 0))
    rows = [dict(bucket="all", n=len(y), coverage=cov.mean(), winkler=wk.mean())]
    for name, m in buckets.items():
        m = np.asarray(m, bool)
        rows.append(dict(bucket=name, n=int(m.sum()), coverage=cov[m].mean(), winkler=wk[m].mean()))
    return pd.DataFrame(rows)


# =============================================================================================
# Added 20 Dec (evening): tools for the real-data phase
# =============================================================================================
def dm_test(loss_a, loss_b, lag=24):
    """Diebold-Mariano with Newey-West variance. d = loss_a - loss_b; positive t => model b better.
    Returns (t, one-sided p for 'b beats a', n). Use non-overlapping windows or set lag >= horizon."""
    d = np.asarray(loss_a, float) - np.asarray(loss_b, float)
    d = d[np.isfinite(d)]
    n = len(d)
    if n < 2:
        return 0.0, 0.5, n
    e = d - d.mean()
    v = float(e @ e / n)
    for k in range(1, min(lag, n - 1) + 1):
        v += 2 * (1 - k / (lag + 1)) * float(e[k:] @ e[:-k]) / n
    if v <= 0:
        return 0.0, 0.5, n
    t = float(d.mean() / np.sqrt(v / n))
    return t, float(1 - stats.norm.cdf(t)), n


def mondrian_aci(scores_cal, buckets_cal, scores_test, buckets_test, alpha=0.10, gamma=0.01, window=2000):
    """Adaptive conformal run separately inside each bucket (session, event-hour, vol decile).
    scores = |y| / sqrt(forecast variance). Returns the quantile multiplier q for each test point;
    the interval is +/- q * sqrt(forecast). In simulation v3 (F3) this cut the worst bucket's
    coverage gap from ~2.7 points (one global ACI on HAR) to ~0.4 points."""
    scores_cal, buckets_cal = np.asarray(scores_cal, float), np.asarray(buckets_cal)
    scores_test, buckets_test = np.asarray(scores_test, float), np.asarray(buckets_test)
    q = np.full(len(scores_test), np.nan)
    for b in np.unique(buckets_test):
        hist = list(scores_cal[buckets_cal == b])
        a = alpha
        for k in np.where(buckets_test == b)[0]:
            h = np.asarray(hist[-window:]) if hist else np.array([np.inf])
            q[k] = np.inf if a <= 0 else (0.0 if a >= 1 else np.quantile(h, 1 - a))
            a += gamma * (alpha - float(scores_test[k] > q[k]))
            hist.append(scores_test[k])
    return q


def fix_window_returns(mid: pd.Series, start_local="15:00", end_local="16:00", tz="Europe/London",
                       side=-1, cost_bps=0.35):
    """Fixed-window test for fix effects. mid: 1-min mid prices indexed by bar CLOSE time (UTC).
    For each local trading day, return in bps from the last close at or before start_local to the last
    close at or before end_local, times side (side=-1: short EUR/USD = long USD), minus cost.
    DST is handled by converting to local time. Returns a Series indexed by local date."""
    s = mid.dropna()
    loc_idx = pd.DatetimeIndex(s.index).tz_convert(tz)
    loc = pd.Series(s.to_numpy(), index=loc_idx)
    out = {}
    for day, g in loc.groupby(loc_idx.date):
        g_s = pd.Series(g)
        g_idx = pd.DatetimeIndex(g_s.index)
        t0 = pd.Timestamp(f"{day} {start_local}", tz=tz)
        t1 = pd.Timestamp(f"{day} {end_local}", tz=tz)
        a_idx = g_idx[g_idx <= t0]
        b_idx = g_idx[g_idx <= t1]
        if len(a_idx) == 0 or len(b_idx) == 0 or bool((t0 - a_idx[-1]) > pd.Timedelta(minutes=5)) \
                or bool((t1 - b_idx[-1]) > pd.Timedelta(minutes=5)):
            continue
        a_val = float(g_s.loc[a_idx[-1]])
        b_val = float(g_s.loc[b_idx[-1]])
        out[day] = side * (np.log(b_val) - np.log(a_val)) * 1e4 - cost_bps
    return pd.Series(out, name="ret_bps")


def inject_effect(mid: pd.Series, start_local, end_local, bps_total, tz="Europe/London"):
    """Return a copy of mid with a known drift of bps_total added, spread evenly across the local
    window each day (and carried forward after it). Run your full test on the injected series: if
    it does not detect the planted effect with the expected sign, the test has a bug."""
    s = mid.copy()
    loc = pd.DatetimeIndex(s.index).tz_convert(tz)
    mins = loc.hour * 60 + loc.minute
    h0, m0 = map(int, start_local.split(":"))
    h1, m1 = map(int, end_local.split(":"))
    a, b = h0 * 60 + m0, h1 * 60 + m1
    inside = (mins > a) & (mins <= b)
    step = np.where(inside, bps_total / (b - a) / 1e4, 0.0)
    day = pd.Index(loc.date)
    cum = pd.Series(step, index=s.index).groupby(day).cumsum().to_numpy()
    return s * np.exp(cum)
