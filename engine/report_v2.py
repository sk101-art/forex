"""v2 report, selection rule and primary test. Frozen with the protocol (docs/PROTOCOL_V2.md §6-7).

  python -m engine.report_v2 results/v2_dev            # report + selection rule (writes REPORT.md)
  python -m engine.report_v2 results/holdout_backward --candidate kernel_tier   # report + primary test

The candidate for the holdouts is whatever `select_candidate` returns on the dev summaries. Pass it
explicitly for holdout runs, copied from results/v2_dev/REPORT.md.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

# hybrid is NOT a candidate: in event hours it uses exactly kernel_tier's quantile and scale, so its
# event-hour score is identical by construction (see PROTOCOL_V2 changelog, 24 Dec 2026).
CANDIDATES = ("kernel_tier", "cond_conformal")
COVERAGE_GATE = (0.89, 0.91)
REFERENCE = "mondrian_news"
SECONDARY = ("spci", "pid", "global_aci", "cond_conformal", "kernel_tier", "hybrid")
GROUPS = ("all", "event", "calm", "tier0", "tier1", "tier2")


def load_summaries(d: Path) -> dict:
    return {int(f.stem.split("_h")[1]): json.loads(f.read_text()) for f in sorted(d.glob("summary_h*.json"))}


def pooled(S: dict, method: str, group: str = "event") -> float:
    """n-weighted mean Winkler over pairs and horizons."""
    num = den = 0.0
    for summ in S.values():
        for p, d in summ.items():
            g = d.get(method, {}).get(group)
            if g:
                num += g["winkler"] * g["n"]
                den += g["n"]
    return num / den if den else float("nan")


def pooled_coverage(S: dict, method: str) -> float:
    num = den = 0.0
    for summ in S.values():
        for p, d in summ.items():
            g = d.get(method, {}).get("all")
            if g and "cov" in g:
                num += g["cov"] * g["n"]
                den += g["n"]
    return num / den if den else float("nan")


def select_candidate(S: dict, candidates=CANDIDATES) -> tuple[str, dict]:
    """Among candidates whose pooled overall dev coverage is inside the gate, the lowest pooled event-hour
    Winkler wins; an exact tie is broken by lower pooled all-hours Winkler. If none pass the gate, the
    one closest to 90% coverage is selected and flagged."""
    scores = {m: {"event_winkler": pooled(S, m, "event"), "all_winkler": pooled(S, m, "all"),
                  "coverage": pooled_coverage(S, m)} for m in candidates}
    ok = [m for m in candidates if COVERAGE_GATE[0] <= scores[m]["coverage"] <= COVERAGE_GATE[1]]
    if ok:
        best = min(ok, key=lambda m: (scores[m]["event_winkler"], scores[m]["all_winkler"]))
    else:
        best = min(candidates, key=lambda m: abs(scores[m]["coverage"] - 0.90))
        scores["_flag"] = "no candidate inside the coverage gate"
    return best, scores


def load_predictions(d: Path) -> pd.DataFrame:
    parts = []
    for f in sorted(d.glob("predictions_h*.parquet")):
        df = pd.read_parquet(f)
        df["H"] = int(f.stem.split("_h")[1])
        parts.append(df)
    return pd.concat(parts, ignore_index=True)


def primary_test(P: pd.DataFrame, candidate: str, reference: str = REFERENCE, B: int = 10_000, seed: int = 0) -> dict:
    """Event-hour Winkler difference (% of reference), block bootstrap over calendar days of event origins."""
    T = P[P["test"] & P["event"]].copy()
    T = T[np.isfinite(T[f"{candidate}_winkler"]) & np.isfinite(T[f"{reference}_winkler"])]
    T["day"] = pd.to_datetime(T["time_utc"], utc=True).dt.floor("D")
    g = T.groupby("day")[[f"{candidate}_winkler", f"{reference}_winkler"]].sum()
    c, r = g.iloc[:, 0].to_numpy(), g.iloc[:, 1].to_numpy()
    est = 100 * (c.sum() / r.sum() - 1)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (B, len(g)))
    boot = 100 * (c[idx].sum(1) / r[idx].sum(1) - 1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    A = P[P["test"]]
    cov_all = float(A[f"{candidate}_hit"].mean())
    return {"candidate": candidate, "reference": reference, "event_days": int(len(g)), "event_origins": int(len(T)),
            "winkler_change_pct": float(est), "ci95": [float(lo), float(hi)], "overall_coverage": cov_all,
            "success": bool(hi < 0 and 0.89 <= cov_all <= 0.91)}


def report(d: Path, candidate: str | None = None) -> str:
    S = load_summaries(d)
    out = [f"# v2 report: {d.name}", ""]
    best, scores = select_candidate(S)
    out += ["## Selection rule (PROTOCOL_V2 §6)", "",
            *[f"- {m}: event-hour Winkler {v['event_winkler']:.6g}, all-hours Winkler {v['all_winkler']:.6g}, "
              f"coverage {100*v['coverage']:.2f}%" for m, v in scores.items() if not m.startswith("_")],
            *([f"- FLAG: {scores['_flag']}"] if "_flag" in scores else []),
            "", f"**Candidate: {best}**", ""]
    for H, summ in S.items():
        out += [f"## H = {H} min", "", "| Pair | Method | Group | n | Coverage | Width | Winkler |",
                "| :--- | :--- | :--- | ---: | ---: | ---: | ---: |"]
        for p, dd in summ.items():
            for m, groups in dd.items():
                if m == "kernel":
                    continue
                for gname in GROUPS:
                    g = groups.get(gname)
                    if g:
                        cov = f"{100*g['cov']:.1f}%" if "cov" in g else "—"
                        wid = f"{g['width']:.4g}" if "width" in g else "—"
                        out.append(f"| {p} | {m} | {gname} | {g['n']} | {cov} | {wid} | {g['winkler']:.4g} |")
        out.append("")
    if candidate:
        P = load_predictions(d)
        res = primary_test(P, candidate)
        out += ["## Primary test (PROTOCOL_V2 §7)", "", "```", json.dumps(res, indent=2), "```", ""]
        sec = {m: primary_test(P, m, B=2000) for m in SECONDARY if m != candidate and f"{m}_winkler" in P}
        out += ["## Secondary (descriptive)", "", "| Method vs mondrian_news | Event-hour Winkler change | 95% CI |",
                "| :--- | ---: | :---: |"]
        out += [f"| {m} | {v['winkler_change_pct']:+.1f}% | [{v['ci95'][0]:+.1f}, {v['ci95'][1]:+.1f}] |" for m, v in sec.items()]
        (d / "PRIMARY_TEST.json").write_text(json.dumps({"primary": res, "secondary": sec}, indent=2))
    text = "\n".join(out) + "\n"
    (d / "REPORT.md").write_text(text)
    return text


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--candidate", default=None)
    a = ap.parse_args()
    print(report(Path(a.dir), a.candidate)[:3000])
