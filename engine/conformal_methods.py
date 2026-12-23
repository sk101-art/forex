"""Online calibration methods compared in the v2 benchmark. All return a per-origin quantile q_t of the
score s_t = |move_t| / sd_t, computed only from scores strictly before t (and, for bucketed methods,
from the same bucket). Interval: +/- q_t * sd_t.

  aci              Gibbs & Candes (2021), one stream or per bucket (Mondrian)
  pid              Angelopoulos, Candes & Tibshirani (2023): quantile tracker + saturated integrator
                   (no scorecaster), following the update rules in their public code
  spci             Xu & Xie (2023): quantile random forest on the last `lags` scores (quantile-forest pkg)
  cond_conformal   Gibbs, Cherian & Candes (2023), online approximation: quantile regression of the score
                   on a fixed function class Phi (intercept, tier indicators, kernel weight) fitted on a
                   trailing window, with an ACI correction on the level
  hybrid           SPCI on non-event origins, per-tier ACI on kernel-scaled scores for event origins
"""
from __future__ import annotations

import numpy as np

try:
    from numba import njit
except ImportError:                                   # pragma: no cover
    def njit(*a, **k):
        return (lambda f: f) if not (len(a) == 1 and callable(a[0])) else a[0]


@njit(cache=True)
def _aci_stream(scores, alpha, gamma, window, warm):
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


def aci(scores, buckets=None, alpha=0.10, gamma=0.005, window=2000, warm=20):
    scores = np.asarray(scores, float)
    if buckets is None:
        return _aci_stream(scores, alpha, gamma, window, warm)
    q = np.full(len(scores), np.nan)
    buckets = np.asarray(buckets)
    for b in np.unique(buckets):
        idx = np.where(buckets == b)[0]
        q[idx] = _aci_stream(scores[idx], alpha, gamma, window, warm)
    return q


@njit(cache=True)
def _pid(scores, alpha, lr, ki, csat, warm):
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


def pid(scores, alpha=0.10, lr=0.05, ki=1.0, csat=2.0, warm=500):
    return _pid(np.asarray(scores, float), alpha, lr, ki, csat, warm)


def _lagged(scores, lags):
    return np.column_stack([np.r_[np.full(l, np.nan), scores[:-l]] for l in range(1, lags + 1)])


def spci(scores, alpha=0.10, lags=10, refit=500, window=2000, warm=500, n_estimators=100, seed=0):
    """SPCI with a quantile random forest on lagged scores (as in Xu & Xie, 2023)."""
    from quantile_forest import RandomForestQuantileRegressor
    scores = np.asarray(scores, float)
    n = len(scores)
    q = np.full(n, np.nan)
    X = _lagged(scores, lags)
    start = max(warm, lags + 50)
    t = start
    while t < n:
        lo = max(lags, t - window)
        model = RandomForestQuantileRegressor(n_estimators=n_estimators, min_samples_leaf=10,
                                              random_state=seed, n_jobs=-1)
        model.fit(X[lo:t], scores[lo:t])
        end = min(t + refit, n)
        preds = model.predict(X[t:end], quantiles=[1 - alpha])
        q[t:end] = np.maximum(np.asarray(preds, float), 0.0)
        t = end
    return q


def cond_conformal(scores, Phi, alpha=0.10, gamma=0.005, refit=250, window=4000, warm=500):
    """Online approximation of conditional conformal (Gibbs, Cherian & Candes): linear quantile regression
    of the score on Phi over a trailing window, with an ACI-style level correction."""
    from sklearn.linear_model import QuantileRegressor
    scores, Phi = np.asarray(scores, float), np.asarray(Phi, float)
    n = len(scores)
    q = np.full(n, np.nan)
    a = alpha
    model, model_a = None, None
    for t in range(warm, n):
        if model is None or (t - warm) % refit == 0 or abs(a - model_a) > 0.02:
            lo = max(0, t - window)
            lvl = float(np.clip(1 - a, 0.5, 0.995))
            model = QuantileRegressor(quantile=lvl, alpha=0.0, solver="highs").fit(Phi[lo:t], scores[lo:t])
            model_a = a
            coef, intercept = model.coef_, float(model.intercept_)
        q[t] = max(float(intercept + Phi[t] @ coef), 0.0)
        a += gamma * (alpha - float(scores[t] > q[t]))
    return q


def hybrid(scores_base, scores_kernel, is_event, tier_buckets, **kw):
    """SPCI on the non-event stream (base scale); per-tier ACI on kernel-scaled scores for event origins.
    Returns (q, use_kernel_scale) so the caller multiplies q by the right sd."""
    is_event = np.asarray(is_event, bool)
    q = np.full(len(scores_base), np.nan)
    calm = ~is_event
    q[calm] = spci(np.asarray(scores_base)[calm], **kw)
    q_ev = aci(scores_kernel, tier_buckets)
    q[is_event] = q_ev[is_event]
    return q, is_event


def interval_scores(move, sd, q, alpha=0.10):
    """Per-origin coverage, width and Winkler score for +/- q * sd."""
    lo, hi = -q * sd, q * sd
    cov = (move >= lo) & (move <= hi)
    width = hi - lo
    wink = width + (2 / alpha) * (np.clip(lo - move, 0, None) + np.clip(move - hi, 0, None))
    return cov, width, wink
