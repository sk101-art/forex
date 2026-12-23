"""Write results/MANIFEST.json: which code, data, config and outputs the headline numbers come from.

Usage:  python -m engine.make_manifest

Raw Dukascopy files are not redistributed. If download/ is present their SHA-256 hashes are
recorded; otherwise the manifest says so, and an auditor can still recompute every table in
results/runs/HEADLINE.md from the committed summary.json files.
"""
from __future__ import annotations

import hashlib
import importlib.metadata as md
import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"]
PACKAGES = ["numpy", "pandas", "scikit-learn", "lightgbm", "scipy", "pyarrow", "fastapi"]
OUTPUT_GLOBS = [
    "results/real6_h60_ev/*",
    "results/real6_h15_ev/*",
    "results/real6_h5_ev/*",
    "results/runs/*.csv",
    "results/runs/HEADLINE.md",
    "events.csv",
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args: str) -> str:
    try:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def main() -> None:
    ev = pd.read_csv(ROOT / "events.csv")
    t = pd.to_datetime(ev["time_utc"], utc=True)
    raw = {}
    for p in PAIRS:
        f = ROOT / f"download/{p}_M1_2020_2025.parquet"
        raw[p] = {"file": f.name, "sha256": sha256(f) if f.exists() else None}
    versions = {}
    for pkg in PACKAGES:
        try:
            versions[pkg] = md.version(pkg)
        except md.PackageNotFoundError:
            versions[pkg] = None
    outputs = {}
    for g in OUTPUT_GLOBS:
        for f in sorted(ROOT.glob(g)):
            if f.is_file():
                outputs[str(f.relative_to(ROOT))] = sha256(f)

    manifest = {
        "manifest_version": 1,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "code": {
            "git_commit_at_generation": git("rev-parse", "HEAD"),
            "note": "Outputs below were produced by fx_vol_lab.py runs before this commit; the lab code "
            "path (fit_and_forecast_from_series) is shared with the live API since commit d1ab18d.",
        },
        "environment": {"python": platform.python_version(), "packages": versions},
        "data": {
            "vendor": "Dukascopy, 1-minute bid/ask, downloaded per pair for 2020-01-01..2025-12-31 (UTC)",
            "pairs": PAIRS,
            "raw_files": raw,
            "raw_files_present": all(v["sha256"] for v in raw.values()),
            "event_calendar": {
                "file": "events.csv",
                "sha256": sha256(ROOT / "events.csv"),
                "count": int(len(ev)),
                "first_utc": t.min().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "last_utc": t.max().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "by_event": {f"{c} {e}": int(n) for (c, e), n in ev.groupby(["currency", "event"]).size().items()},
                "removed_before_this_version": ["US_GDP", "US_PPI"],
            },
        },
        "protocol": {
            "train_and_tune": "2020-01-01 .. 2022-12-31 (models fit causally; online-blend weights and ACI update forward in time)",
            "test": "2023-01-01 .. 2025-12-31",
            "test_status": "used during method development, so in-sample for design choices",
            "untouched_holdout": "2026-01-01 .. 2026-12-31, run once by engine/holdout_2026.py after tag freeze-v2",
            "horizons_min": [5, 15, 60],
            "interval_target": 0.90,
            "command": "python engine/fx_vol_lab.py --pairs download/*_M1_2020_2025.parquet --oos-start 2023-01-01 "
            "--horizon {5|15|60} --events events.csv --out results/real6_h{H}_ev",
        },
        "outputs_sha256": outputs,
        "audit": {
            "without_raw_data": "python -m engine.report_from_summaries --check recomputes results/runs/HEADLINE.md "
            "from the committed summary.json files.",
            "with_raw_data": "python make_all.py reruns everything; compare output hashes with outputs_sha256.",
            "missing": "Full per-origin forecasts_oos.csv for 2023-2025 is not committed (size); only the last "
            "90 days are (results/real6_h60_ev/forecasts_last90d.csv).",
        },
    }
    out = ROOT / "results/MANIFEST.json"
    out.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"wrote {out.relative_to(ROOT)} ({len(outputs)} output hashes, raw data present: {manifest['data']['raw_files_present']})")


if __name__ == "__main__":
    main()
