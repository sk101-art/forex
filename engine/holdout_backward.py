"""Locked backward holdout (2010-2019, scored 2014-2019). Same guards as holdout_2026.py:
freeze-v2 tag, unchanged guarded paths, clean tree, price files downloaded after the tag, one run only.

Usage: python engine/holdout_backward.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.holdout_2026 import TAG, check_freeze, check_downloaded_after_tag, fail, git  # noqa: E402

PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"]
OUT = ROOT / "results/holdout_backward"


def main():
    tag_sha = check_freeze(required=("events_2010_2019.csv", "docs/PROTOCOL_V2.md", "results/v2_dev/event_tiers.csv"))
    files = [ROOT / f"download/{p}_M1_2010_2019.parquet" for p in PAIRS]
    for f in files:
        if not f.exists():
            fail(f"missing {f.relative_to(ROOT)}")
    check_downloaded_after_tag(files, tag_sha)
    run_file = OUT / "RUN.json"
    if run_file.exists():
        fail("backward holdout already run; results are final.")
    OUT.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "engine.benchmark_v2", "--period", "backward", "--out", str(OUT)]
    if subprocess.run(cmd, cwd=ROOT).returncode != 0:
        fail("benchmark failed")
    run_file.write_text(json.dumps({"utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                    "tag": TAG, "tag_commit": tag_sha, "head_commit": git("rev-parse", "HEAD")}, indent=2))
    print("done. Commit results/holdout_backward/ unchanged, whatever it shows.")


if __name__ == "__main__":
    main()
