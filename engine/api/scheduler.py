"""L3: Scheduler specification, execution runner, and rollback guard."""
from datetime import datetime
import pandas as pd

from engine.api.forecaster import run_live_step
from engine.api.service import LiveHistoryStore


def due_jobs(now_utc: datetime) -> list[str]:
    """Return scheduled job names due at `now_utc` (bar close + 10s, nightly HAR, weekly GBM)."""
    jobs: list[str] = []
    if 10 <= now_utc.second < 25:
        if now_utc.minute % 5 == 0:
            jobs.append("forecast_h5")
        if now_utc.minute % 15 == 0:
            jobs.append("forecast_h15")
            jobs.append("forecast_h60")
    if now_utc.hour == 22 and now_utc.minute == 30 and now_utc.second < 15:
        jobs.append("refit_har_nightly")
        if now_utc.weekday() == 6:
            jobs.append("refit_gbm_weekly")
    return jobs


def should_rollback(prev_qlike_30d: float, new_qlike_30d: float, max_worsen_pct: float = 5.0) -> bool:
    """L3: Roll back refit if 30-day QLIKE worsens by more than 5%."""
    if prev_qlike_30d <= 0:
        return False
    worsen_pct = 100.0 * (new_qlike_30d / prev_qlike_30d - 1.0)
    return worsen_pct > max_worsen_pct


def execute_due_jobs(
    now_utc: datetime,
    bars_by_pair: dict[str, pd.DataFrame],
    store: LiveHistoryStore,
    events_df: pd.DataFrame | None = None,
) -> dict[str, list[dict]]:
    """Execute all due forecast jobs at `now_utc`, writing forecasts and settling matured outcomes."""
    jobs = due_jobs(now_utc)
    out: dict[str, list[dict]] = {}
    for job in jobs:
        if job == "forecast_h5":
            out[job] = run_live_step(bars_by_pair, 5, store, events_df=events_df)
        elif job == "forecast_h15":
            out[job] = run_live_step(bars_by_pair, 15, store, events_df=events_df)
        elif job == "forecast_h60":
            out[job] = run_live_step(bars_by_pair, 60, store, events_df=events_df)
    return out
