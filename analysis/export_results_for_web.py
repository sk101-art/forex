"""Copy frozen-test numbers into web/public/results/*.json for the Results page.
Reads only committed result files; computes nothing new except per-pair % changes."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web/public/results"
OUT.mkdir(parents=True, exist_ok=True)
METHODS = ["mondrian_news", "kernel_tier", "cond_conformal", "spci", "pid", "global_aci"]


def period(name: str) -> dict:
    d = ROOT / "results" / name
    prim = json.loads((d / "PRIMARY_TEST.json").read_text()) if (d / "PRIMARY_TEST.json").exists() else None
    per = []
    for H in (60, 15):
        f = d / f"summary_h{H}.json"
        if not f.exists():
            continue
        S = json.loads(f.read_text())
        for pair, m in S.items():
            ref = m["mondrian_news"]["event"]["winkler"]
            row = {"pair": pair, "H": H, "event_n": m["kernel_tier"]["event"]["n"],
                   "change_pct": round(100 * (m["kernel_tier"]["event"]["winkler"] / ref - 1), 1),
                   "cov_event_kernel": round(m["kernel_tier"]["event"]["cov"], 4),
                   "cov_event_current": round(m["mondrian_news"]["event"]["cov"], 4)}
            t0k, t0c = m["kernel_tier"].get("tier0"), m["mondrian_news"].get("tier0")
            if t0k and t0c:
                row.update(tier0_n=t0k["n"], cov_tier0_kernel=round(t0k["cov"], 4), cov_tier0_current=round(t0c["cov"], 4))
            per.append(row)
    return {"primary": prim["primary"] if prim else None, "secondary": prim["secondary"] if prim else None, "per_pair": per}


data = {
    "frozen_tag": "freeze-v2",
    "frozen_commit": "b4a76d7",
    "protocol": "docs/PROTOCOL_V2.md",
    "backward": {"label": "Backward holdout (locked)", "fit": "2010–2013", "scored": "2014–2019", **period("holdout_backward")},
    "forward": {"label": "Forward holdout (locked)", "scored": "2026", "status": "pending: runs once in January 2027"},
    "repo": "https://github.com/sk101-art/forex",
}
(OUT / "frozen_tests.json").write_text(json.dumps(data, indent=1))
print("wrote", OUT / "frozen_tests.json", len(data["backward"]["per_pair"]), "rows")
