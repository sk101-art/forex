"""L3: Scheduler specification & rollback guard (5m/15m/60m forecasts + HAR/GBM refit)."""
from datetime import datetime, timezone


def due_jobs(now_utc: datetime) -> list[str]:
    """Return scheduled job names due at `now_utc` (bar close + 10s, nightly HAR, weekly GBM)."""
    jobs: list[str] = []
    if now_utc.second >= 10 and now_utc.second < 25:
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
