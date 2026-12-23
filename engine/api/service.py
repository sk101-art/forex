"""L2/L4/L5/L6 service layer: status honesty, verdict rules, live history store, and data loading."""
import json
import os
from datetime import datetime, timezone
import numpy as np
import pandas as pd

from engine.api.schemas import DataStatus, DriftAlert, VerdictLevel

PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"]


def is_fx_weekend(now_utc: datetime) -> bool:
    """FX market is closed Friday 22:00 UTC -> Sunday 22:00 UTC."""
    wd = now_utc.weekday()  # Mon=0 .. Sun=6
    hr = now_utc.hour
    if wd == 4 and hr >= 22:
        return True
    if wd == 5:
        return True
    if wd == 6 and hr < 22:
        return True
    return False


def compute_data_status(
    last_bar_utc: datetime | None,
    now_utc: datetime | None = None,
    is_replay: bool = False,
) -> DataStatus:
    """L5: Honest status classification."""
    if is_replay:
        return "replay"
    now = now_utc or datetime.now(timezone.utc)
    if is_fx_weekend(now):
        return "closed"
    if last_bar_utc is None:
        return "stale"
    age_sec = (now - last_bar_utc).total_seconds()
    if age_sec < 120:
        return "live"
    if age_sec <= 900:
        return "delayed"
    return "stale"


def compute_verdict(activity: str, cost_share: float, in_news: bool) -> tuple[VerdictLevel, str]:
    """U6: Descriptive conditions label from three inputs. A fixed rule, not backtested, not a trade signal.

    Rules: scheduled event inside the horizon -> "Wait"; spread >= 25% of the expected move -> "Wait";
    spread >= 15% of the expected move or Calm activity -> "OK"; otherwise "Good". The level names are kept
    for API compatibility; the UI shows the descriptive reason, never the bare word.
    """
    pct = f"{100 * cost_share:.0f}%"
    if in_news:
        return "Wait", f"Scheduled event inside this horizon. Spread is {pct} of the expected move."
    if cost_share >= 0.25:
        return "Wait", f"High estimated cost: spread is {pct} of the expected move (rule: 25% or more)."
    if cost_share >= 0.15 or activity == "Calm":
        return "OK", f"Moderate estimated cost: spread is {pct} of the expected move, activity {activity.lower()}."
    return "Good", f"Lower estimated cost: spread is {pct} of the expected move, no scheduled event."


class LiveHistoryStore:
    """L4 & L6: Append-only live forecast log (live/history.parquet) and 30d bucket drift monitor."""

    def __init__(self, path: str = "live/history.parquet"):
        self.path = path

    def load(self) -> pd.DataFrame:
        if not os.path.exists(self.path):
            return pd.DataFrame(
                columns=[
                    "time_utc", "pair", "horizon_min", "session", "mid",
                    "range90_pips", "range90_path_up_pips", "range90_path_dn_pips",
                    "actual_move_pips", "actual_up_pips", "actual_dn_pips",
                ]
            )
        return pd.read_parquet(self.path)

    def append(self, rows: list[dict]) -> None:
        if not rows:
            return
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        new_df = pd.DataFrame(rows)
        cur = self.load()
        combined = pd.concat([cur, new_df], ignore_index=True) if len(cur) else new_df
        combined = combined.drop_duplicates(subset=["time_utc", "pair", "horizon_min"], keep="last")
        combined.to_parquet(self.path, index=False)

    def check_drift(self, days: int = 30) -> list[DriftAlert]:
        """L6: Flag any bucket whose live 30-day hit rate leaves [0.87, 0.93]."""
        df = self.load()
        if len(df) == 0:
            return []
        df = df.dropna(subset=["actual_move_pips", "range90_pips"]).copy()
        if len(df) == 0:
            return []
        df["dt"] = pd.to_datetime(df["time_utc"], utc=True)
        cutoff = df["dt"].max() - pd.Timedelta(days=days)
        recent = df[df["dt"] >= cutoff].copy()
        if len(recent) == 0:
            return []
        recent["hit"] = recent["actual_move_pips"].abs() <= recent["range90_pips"]
        alerts: list[DriftAlert] = []
        for bucket, g in recent.groupby("session"):
            n = int(len(g))
            if n < 20:
                continue
            rate = float(g["hit"].mean())
            if rate < 0.87 or rate > 0.93:
                alerts.append(
                    DriftAlert(
                        bucket=str(bucket),
                        hit_rate=round(rate, 4),
                        n=n,
                        message=f"Live 30d hit rate in '{bucket}' is {rate*100:.1f}% (n={n}), outside 87%–93% target.",
                    )
                )
        return alerts


def load_json_cached(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
