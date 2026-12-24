"""Validate an event calendar using its sources only. Never reads price data.

Checking event dates against price spikes in a holdout period would leak holdout prices into the
calendar before the freeze, so this validator checks only structure and provenance.

Required columns: time_utc, currency, event, local_time, tz, source_url
Usage: python -m engine.validate_calendar events_2026.csv [--year 2026]
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd

TYPES = {
    "US_NFP": ("USD", "08:30", "America/New_York"), "US_CPI": ("USD", "08:30", "America/New_York"),
    "US_GDP": ("USD", "08:30", "America/New_York"), "US_PPI": ("USD", "08:30", "America/New_York"),
    "FOMC": ("USD", "14:00", "America/New_York"), "ECB": ("EUR", "14:15", "Europe/Berlin"),
    "BoE": ("GBP", "12:00", "Europe/London"), "UK_CPI": ("GBP", "07:00", "Europe/London"),
    "BoJ": ("JPY", None, "Asia/Tokyo"), "RBA": ("AUD", "14:30", "Australia/Sydney"),
    "AU_EMP": ("AUD", "11:30", "Australia/Sydney"), "SNB": ("CHF", "09:30", "Europe/Zurich"),
}
# alfred.stlouisfed.org / fred.stlouisfed.org: the Federal Reserve Bank of St. Louis vintage archive, which
# records the publication date of every past US data release.
OFFICIAL_HOSTS = ("bls.gov", "bea.gov", "federalreserve.gov", "stlouisfed.org", "ecb.europa.eu", "bankofengland.co.uk",
                  "ons.gov.uk", "boj.or.jp", "rba.gov.au", "abs.gov.au", "snb.ch")


def validate(path: str, year: int | None = None) -> list[str]:
    errs = []
    df = pd.read_csv(path)
    need = {"time_utc", "currency", "event", "local_time", "tz", "source_url"}
    if missing := need - set(df.columns):
        return [f"missing columns: {sorted(missing)}"]
    t = pd.to_datetime(df["time_utc"], utc=True, errors="coerce")
    errs += [f"row {i}: bad time_utc" for i in df.index[t.isna()]]
    if not t.dropna().is_monotonic_increasing:
        errs.append("rows are not sorted by time_utc")
    dup = df.duplicated(["time_utc", "event"])
    errs += [f"row {i}: duplicate event at same time" for i in df.index[dup]]
    for i, r in df.iterrows():
        if r["event"] not in TYPES:
            errs.append(f"row {i}: unknown event {r['event']}")
            continue
        cur, default_local, tz = TYPES[r["event"]]
        if r["currency"] != cur:
            errs.append(f"row {i}: {r['event']} currency should be {cur}")
        if r["tz"] != tz:
            errs.append(f"row {i}: {r['event']} tz should be {tz}")
        if not any(h in str(r["source_url"]) for h in OFFICIAL_HOSTS):
            errs.append(f"row {i}: source_url is not an official site: {r['source_url']}")
        if pd.notna(t[i]):
            local = pd.Timestamp(f"{t[i].tz_convert(tz).date()} {r['local_time']}", tz=tz).tz_convert("UTC")
            if local != t[i]:
                errs.append(f"row {i}: time_utc {t[i]} != local {r['local_time']} {tz} -> {local} (DST?)")
            if t[i].dayofweek >= 5:
                errs.append(f"row {i}: weekend release")
            if year and t[i].year != year:
                errs.append(f"row {i}: outside {year}")
    if year:
        counts = df["event"].value_counts()
        expect = {"US_NFP": 12, "US_CPI": 12, "US_PPI": 12, "US_GDP": 12, "FOMC": 8, "ECB": 8, "BoE": 8,
                  "UK_CPI": 12, "BoJ": 8, "RBA": 8, "AU_EMP": 12, "SNB": 4}
        for k, v in expect.items():
            n = int(counts.get(k, 0))
            if abs(n - v) > 2:
                errs.append(f"{k}: {n} rows in {year}, expected about {v} (check for a missing or extra month)")
    return errs


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--year", type=int)
    a = ap.parse_args()
    e = validate(a.path, a.year)
    print("\n".join(e) if e else "OK")
    sys.exit(1 if e else 0)
