"""P1: One-command reproducible pipeline (make_all.py) + SHA-256 checksum table."""
import argparse
import glob
import hashlib
import os
import subprocess
import sys

PAIRS = ["AUDUSD", "EURGBP", "EURUSD", "GBPUSD", "USDCHF", "USDJPY"]


def run_step(cmd: list[str], label: str):
    print(f"\n>>> [{label}] {' '.join(cmd)}")
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0:
        raise SystemExit(f"Step failed ({label}): exit code {res.returncode}")


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-lab", action="store_true", help="Skip long fx_vol_lab.py runs and reuse existing forecasts_oos.csv")
    args = ap.parse_args()

    missing = [p for p in PAIRS if not os.path.exists(f"download/{p}_M1_2020_2025.parquet")]
    if missing:
        raise SystemExit(f"Missing Dukascopy parquet files in download/: {missing}")

    py = sys.executable
    run_step([py, "engine/build_events.py"], "events")
    run_step([py, "engine/verify_events.py"], "verify_events")

    if not args.skip_lab:
        for h, out in ((60, "results/real6_h60_ev"), (15, "results/real6_h15_ev"), (5, "results/real6_h5_ev")):
            run_step(
                [py, "engine/fx_vol_lab.py", "--pairs", "download/*_M1_2020_2025.parquet",
                 "--oos-start", "2023-01-01", "--horizon", str(h), "--events", "events.csv", "--out", out],
                f"fx_vol_lab_h{h}",
            )

    run_step([py, "engine/touch_prob_eval.py"], "E1_touch_prob")
    run_step([py, "engine/stopout_backtest.py"], "E2_E3_stopout")
    run_step([py, "engine/bootstrap_cis.py"], "P4_bootstrap_cis")
    run_step([py, "engine/tail_and_heatmap.py"], "tail99_heatmap")
    run_step([py, "engine/build_mock_data.py"], "web_mocks")

    print("\n=== OUTPUT CSV CHECKSUMS (SHA-256 prefix) ===")
    csvs = sorted(glob.glob("results/**/*.csv", recursive=True))
    for p in csvs:
        print(f"  {sha256_file(p)}  {os.path.getsize(p):10,d}  {p}")


if __name__ == "__main__":
    main()
