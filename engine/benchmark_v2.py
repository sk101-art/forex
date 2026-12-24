"""v2 benchmark: event-time kernel and calibration methods on identical origins.

Base volatility forecast = the deployed Online blend from fx_vol_lab (unchanged). Only the scale
adjustment and the calibration differ between methods. Writes per-origin predictions and a summary.

Usage:
  python -m engine.benchmark_v2 --period dev       # 2020-2025 parquet files, score 2023-2025
  python -m engine.benchmark_v2 --period backward  # 2010-2019 files, score 2014-2019 (locked holdout)
  python -m engine.benchmark_v2 --period forward   # 2020-2026 files, score 2026 (locked holdout)

Tiers come from results/v2_dev/event_tiers.csv (built on 2020-2022 only by --build-tiers) and are never
re-estimated on a holdout. Kernel multipliers and half-life ARE re-fitted on each period's own fit window
(that is the method, not a tuned number).
"""
from __future__ import annotations

import argparse
import glob
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from engine import conformal_methods as cm
from engine import event_kernel as ek
from engine.fx_vol_lab import fit_and_forecast_from_series, load_pair, session_bucket

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"]
PERIODS = {
    "dev":      {"glob": "download/{p}_M1_2020_2025.parquet", "events": ["events.csv"],
                 "oos": "2023-01-01", "end": "2026-01-01"},
    "backward": {"glob": "download/{p}_M1_2010_2019.parquet", "events": ["events_2010_2019.csv"],
                 "oos": "2014-01-01", "end": "2020-01-01"},
    "forward":  {"glob": "download/{p}_M1_holdout.parquet", "events": ["events.csv", "events_2026.csv"],
                 "oos": "2026-01-01", "end": "2027-01-01"},
}
TIERS_FILE = ROOT / "results/v2_dev/event_tiers.csv"
METHODS = ["global_aci", "mondrian_news", "pid", "spci", "kernel_tier", "cond_conformal", "hybrid"]


def load_events(files, scheduled_only: bool = True):
    """Load calendars. Unscheduled events (scheduled == 0, e.g. the SNB floor removal on 15 Jan 2015) are
    NOT known before they happen, so they are dropped from anything the forecaster sees. They stay in the
    calendar files for diagnostics only."""
    ev = pd.concat([pd.read_csv(ROOT / f) for f in files], ignore_index=True)
    if scheduled_only and "scheduled" in ev.columns:
        ev = ev[ev["scheduled"].fillna(1).astype(int) == 1]
    ev["t"] = pd.to_datetime(ev["time_utc"], utc=True)
    return ev.sort_values("t", kind="stable").reset_index(drop=True)


def build_tiers(events_file="events.csv", start="2020-01-01", end="2023-01-01"):
    """Tier each event type from 2020-2022 responses, pooled over the six pairs. Writes TIERS_FILE."""
    ev = load_events([events_file])
    rows = []
    for p in PAIRS:
        f = ROOT / PERIODS["dev"]["glob"].format(p=p)
        mid, *_ = load_pair(str(f))
        r = ek.response_ratios(mid, ev[ev["currency"].isin([p[:3], p[3:]])], start, end)
        r["pair"] = p
        rows.append(r)
    R = pd.concat(rows, ignore_index=True)
    T = ek.assign_tiers(R)
    TIERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    R.to_csv(TIERS_FILE.with_name("event_response_ratios.csv"), index=False)
    T.to_csv(TIERS_FILE, index=False)
    return T


def run(period: str, H: int, out_dir: Path, methods=METHODS):
    cfg = PERIODS[period]
    tiers = pd.read_csv(TIERS_FILE).set_index("event")["tier"].to_dict()
    ev = load_events(cfg["events"])
    ev = ev[ev["event"].isin(tiers)]                       # unknown types are reported, not silently tiered
    pair_series = {}
    for p in PAIRS:
        f = ROOT / cfg["glob"].format(p=p)
        pair_series[p] = load_pair(str(f))
    per_pair, use_news, _ = fit_and_forecast_from_series(pair_series, cfg["oos"], H, events=ev[["time_utc", "currency", "event"]])

    preds, summ = [], {}
    end = pd.Timestamp(cfg["end"], tz="UTC")
    for p, (F, tr, te, fc, _) in per_pair.items():
        keep = F.index < end
        F, tr, te = F[keep], tr[keep], te[keep]
        base = np.asarray(fc["Online blend"])[keep]
        move = F["ret_fwd"].to_numpy()
        rv = F["rv_fwd"].to_numpy()
        pev = ev[ev["currency"].isin([p[:3], p[3:]])]
        ev_ns = pd.DatetimeIndex(pev["t"]).as_unit("ns").asi8
        pos = ek.event_positions(F.index.as_unit("ns").asi8, H, ev_ns, pev["event"].map(tiers).to_numpy())
        kfit = ek.fit_kernel(rv, base, pos, H, fit_mask=tr)
        sd_b, sd_k = np.sqrt(base), np.sqrt(kfit["adj_var"])
        sc_b, sc_k = np.abs(move) / sd_b, np.abs(move) / sd_k
        is_ev = ~np.all(np.isnan(pos), axis=1)
        top = np.where(is_ev, np.nanargmin(np.where(np.isnan(pos), np.inf, np.arange(3)[None, :] + 0.0), axis=1), -1)
        sess = session_bucket(F, False)
        news_b = np.where(is_ev, "news", sess)
        tier_b = np.where(is_ev, np.char.add("tier", top.astype(str)), sess)
        W = ek.window_weights(pos, H, kfit["half_life"])
        Phi = np.column_stack([np.ones(len(F)), *(np.isfinite(pos[:, t]).astype(float) for t in range(3)), W @ kfit["m"]])

        Q = {}
        import time as _t
        def _timed(lbl, fn):
            _t0 = _t.perf_counter()
            res = fn()
            print(f"  [H={H} {p}] {lbl:16s}: {_t.perf_counter()-_t0:5.1f}s", flush=True)
            return res
        if "global_aci" in methods:
            Q["global_aci"] = (sd_b, _timed("global_aci", lambda: cm.aci(sc_b)))
        if "mondrian_news" in methods:
            Q["mondrian_news"] = (sd_b, _timed("mondrian_news", lambda: cm.aci(sc_b, news_b)))
        if "pid" in methods:
            Q["pid"] = (sd_b, _timed("pid", lambda: cm.pid(sc_b)))
        if "spci" in methods:
            Q["spci"] = (sd_b, _timed("spci", lambda: cm.spci(sc_b)))
        if "kernel_tier" in methods:
            Q["kernel_tier"] = (sd_k, _timed("kernel_tier", lambda: cm.aci(sc_k, tier_b)))
        if "cond_conformal" in methods:
            Q["cond_conformal"] = (sd_b, _timed("cond_conformal", lambda: cm.cond_conformal(sc_b, Phi)))
        if "hybrid" in methods:
            qh, use_k = _timed("hybrid", lambda: cm.hybrid(sc_b, sc_k, is_ev, tier_b))
            Q["hybrid"] = (np.where(use_k, sd_k, sd_b), qh)

        df = pd.DataFrame({"time_utc": F.index, "pair": p, "test": te, "event": is_ev, "tier": top,
                           "session": sess, "move": move})
        s_pair = {"kernel": {"half_life": kfit["half_life"], "m": kfit["m"].round(4).tolist()}}
        for name, (sd, q) in Q.items():
            cov, width, wink = cm.interval_scores(move, sd, q)
            df[f"{name}_lo"], df[f"{name}_hi"] = -q * sd, q * sd
            df[f"{name}_hit"], df[f"{name}_winkler"] = cov, wink
            ok = te & np.isfinite(q)
            s_pair[name] = {g: {"n": int((ok & m).sum()), "cov": float(cov[ok & m].mean()),
                                "width": float(width[ok & m].mean()), "winkler": float(wink[ok & m].mean())}
                            for g, m in {"all": np.ones(len(F), bool), "event": is_ev, "calm": ~is_ev,
                                         "tier0": top == 0, "tier1": top == 1, "tier2": top == 2}.items()
                            if (ok & m).any()}
        summ[p] = s_pair
        preds.append(df)
    out_dir.mkdir(parents=True, exist_ok=True)
    pd.concat(preds).to_parquet(out_dir / f"predictions_h{H}.parquet", index=False)
    (out_dir / f"summary_h{H}.json").write_text(json.dumps(summ, indent=1, default=float))
    return summ


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", choices=list(PERIODS), default="dev")
    ap.add_argument("--horizons", type=int, nargs="+", default=[60, 15])
    ap.add_argument("--build-tiers", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.build_tiers:
        print(build_tiers().to_string(index=False))
    out = Path(a.out) if a.out else ROOT / f"results/v2_{a.period}"
    for h in a.horizons:
        run(a.period, h, out)
        print(f"done {a.period} H={h} -> {out}")
