"""Untouched 2026 holdout: run the frozen model once on data nobody tuned on.

Rules this script enforces (it refuses to run otherwise):
  1. The checked-out commit is the tag `freeze-v2` or a descendant whose engine/ code is identical
     to the tag (so later fixes to the website or docs don't block the run, but model changes do).
  2. The working tree is clean (no uncommitted changes anywhere under engine/ or events*.csv).
  3. `events_2026.csv` is committed at the tag (built from official 2026 release calendars BEFORE
     looking at any 2026 price data).
  4. 2026 bars exist: download/{PAIR}_M1_2026.parquet for all six pairs (same Dukascopy schema).
  5. If events_2026_with_gdp_ppi.csv exists (the same calendar plus US_GDP and US_PPI), a second
     sensitivity run is made with it into results/holdout_2026/with_gdp_ppi/. Both are published.
  6. It has not been run before. results/holdout_2026/RUN.json is written once; a second run
     needs --rerun-reason, which is recorded in that file next to the first result.

Model choices, thresholds, buckets and metrics are whatever fx_vol_lab.py does at the tag.
2020-2025 data is used only as history for fitting; scoring starts at 2026-01-01.

Usage:
  python engine/holdout_2026.py                 # H = 60 and 15
  python engine/holdout_2026.py --horizons 60
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"]
TAG = "freeze-v2"
OUT = ROOT / "results/holdout_2026"
# Everything that can change a holdout number: model and scoring code, calendars, tier definitions,
# cleaning rules, the method-selection rule and the report generator. Any diff from the tag refuses the run.
GUARDED = [
    "engine",
    "events.csv",
    "events_2026.csv",
    "events_2026_with_gdp_ppi.csv",
    "docs/PROTOCOL_V2.md",
    "config",
    "requirements.txt",
]


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def fail(msg: str) -> None:
    print(f"REFUSED: {msg}")
    sys.exit(2)


def check_freeze() -> str:
    try:
        tag_sha = git("rev-list", "-n", "1", TAG)
    except subprocess.CalledProcessError:
        fail(f"tag {TAG} does not exist. Commit events_2026.csv, then `git tag {TAG}` and push the tag.")
    head = git("rev-parse", "HEAD")
    if subprocess.run(["git", "merge-base", "--is-ancestor", tag_sha, head], cwd=ROOT).returncode != 0:
        fail(f"HEAD is not {TAG} or a descendant of it.")
    changed = git("diff", "--name-only", tag_sha, head, "--", *GUARDED)
    if changed:
        fail(f"model code or calendars changed since {TAG}:\n{changed}")
    dirty = git("status", "--porcelain", "--", *GUARDED)
    if dirty:
        fail(f"uncommitted changes under guarded paths:\n{dirty}")
    for need in ("events_2026.csv", "docs/PROTOCOL_V2.md"):
        if not (ROOT / need).exists():
            fail(f"{need} missing: the protocol and the 2026 calendar must be committed before the tag.")
    return tag_sha


def stitch(pair: str) -> Path:
    old = ROOT / f"download/{pair}_M1_2020_2025.parquet"
    new = ROOT / f"download/{pair}_M1_2026.parquet"
    for f in (old, new):
        if not f.exists():
            fail(f"missing {f.relative_to(ROOT)}")
    a, b = pd.read_parquet(old), pd.read_parquet(new)
    if list(a.columns) != list(b.columns):
        fail(f"{pair}: 2026 file columns {list(b.columns)} differ from 2020-2025 {list(a.columns)}")
    df = pd.concat([a, b])
    df = df[~df.index.duplicated(keep="first")].sort_index()
    out = ROOT / f"download/{pair}_M1_holdout.parquet"
    df.to_parquet(out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizons", type=int, nargs="+", default=[60, 15])
    ap.add_argument("--rerun-reason", default=None)
    a = ap.parse_args()

    tag_sha = check_freeze()
    run_file = OUT / "RUN.json"
    history = json.loads(run_file.read_text()) if run_file.exists() else {"runs": []}
    if history["runs"] and not a.rerun_reason:
        fail("holdout already run. Re-running needs --rerun-reason, which is published next to the first result.")

    ev = pd.concat([pd.read_csv(ROOT / "events.csv"), pd.read_csv(ROOT / "events_2026.csv")])
    ev_path = OUT / "events_holdout.csv"
    OUT.mkdir(parents=True, exist_ok=True)
    ev.to_csv(ev_path, index=False)
    paths = [str(stitch(p)) for p in PAIRS]

    variants = [("main", ev_path)]
    alt = ROOT / "events_2026_with_gdp_ppi.csv"
    if alt.exists():
        alt_ev = pd.concat([pd.read_csv(ROOT / "events.csv"), pd.read_csv(alt)])
        alt_path = OUT / "events_holdout_with_gdp_ppi.csv"
        alt_ev.to_csv(alt_path, index=False)
        variants.append(("with_gdp_ppi", alt_path))

    runs = []
    for name, evp in variants:
      for h in a.horizons:
        out = OUT / (f"h{h}" if name == "main" else f"{name}/h{h}")
        cmd = [sys.executable, str(ROOT / "engine/fx_vol_lab.py"), "--pairs", *paths, "--oos-start", "2026-01-01",
               "--horizon", str(h), "--events", str(evp), "--out", str(out)]
        print(">>", " ".join(cmd))
        if subprocess.run(cmd, cwd=ROOT).returncode != 0:
            fail(f"fx_vol_lab failed at H={h} ({name})")
        runs.append({"variant": name, "horizon": h, "out": str(out.relative_to(ROOT))})

    history["runs"].append({
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tag": TAG, "tag_commit": tag_sha, "head_commit": git("rev-parse", "HEAD"),
        "score_period": "2026-01-01 .. end of 2026 data", "horizons": runs,
        "rerun_reason": a.rerun_reason,
    })
    run_file.write_text(json.dumps(history, indent=2) + "\n")
    print(f"done. Commit results/holdout_2026/ as is, whatever it shows. Then: python -m engine.report_from_summaries")


if __name__ == "__main__":
    main()
