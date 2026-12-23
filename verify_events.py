"""Phase 1 verification for events.csv (all 5 checks)."""
import numpy as np
import pandas as pd

df = pd.read_csv("events.csv")

# Check 4: Formatting & monotonicity
assert not df.isna().any().any(), "Found NaNs in events.csv!"
ts = pd.to_datetime(df["time_utc"], format="%Y-%m-%dT%H:%M:%SZ", utc=True)
assert ts.is_monotonic_increasing, "events.csv is not sorted ascending by time_utc!"
dups = df.duplicated(subset=["time_utc", "currency", "event"]).sum()
assert dups == 0, f"Found {dups} duplicate (time_utc, currency, event) rows!"

print("=== CHECK 1: TOTAL COUNT & PER-YEAR BREAKDOWN ===")
print(f"Total events: {len(df)} ({df['time_utc'].min()} -> {df['time_utc'].max()})")
print(df.groupby(ts.dt.year).size().rename("count").to_string())

print("\n=== CHECK 2: CURRENCY COVERAGE ===")
print(df.groupby("currency").size().rename("count").to_string())
print("\nBy event:")
print(df.groupby(["currency", "event"]).size().rename("count").to_string())

print("\n=== CHECK 3: SPOT CHECK (HOME LOCAL TIME vs UTC) ===")
spot_specs = [
    ("USD", "US_NFP", "2024-01-05", "America/New_York"),
    ("USD", "US_NFP", "2024-07-05", "America/New_York"),
    ("USD", "US_CPI", "2024-02-13", "America/New_York"),
    ("USD", "US_CPI", "2024-07-11", "America/New_York"),
    ("USD", "FOMC", "2024-01-31", "America/New_York"),
    ("USD", "FOMC", "2024-09-18", "America/New_York"),
    ("EUR", "ECB", "2021-06-10", "Europe/Berlin"),
    ("EUR", "ECB", "2024-06-06", "Europe/Berlin"),
    ("EUR", "ECB", "2024-12-12", "Europe/Berlin"),
    ("GBP", "BoE", "2024-02-01", "Europe/London"),
    ("GBP", "BoE", "2024-08-01", "Europe/London"),
    ("GBP", "UK_CPI", "2024-07-17", "Europe/London"),
    ("AUD", "RBA", "2024-02-06", "Australia/Sydney"),
    ("AUD", "RBA", "2024-08-06", "Australia/Sydney"),
    ("AUD", "AU_EMP", "2024-08-15", "Australia/Sydney"),
    ("CHF", "SNB", "2024-06-20", "Europe/Zurich"),
    ("JPY", "BoJ", "2024-03-19", "Asia/Tokyo"),
]
for ccy, ev, dt_str, tz in spot_specs:
    sub = df[(df["currency"] == ccy) & (df["event"] == ev) & (df["time_utc"].str.startswith(dt_str))]
    if len(sub) == 0:
        print(f"  MISSING: {ccy} {ev} {dt_str}")
        continue
    u = pd.Timestamp(sub["time_utc"].iloc[0])
    loc = u.tz_convert(tz)
    print(f"  {ccy} {ev:6s} | local={loc.strftime('%Y-%m-%d %H:%M %Z')} | utc={u.strftime('%Y-%m-%dT%H:%M:%SZ')}")

print("\n=== CHECK 4: FORMATTING & MONOTONICITY ===")
print(f"  NaNs: 0 | Valid ISO-8601 UTC: True | Sorted: True | Duplicates: {dups}")

print("\n=== CHECK 5: PRICE-JUMP SANITY CHECK (5-MIN POST-EVENT RV vs SAME-MINUTE NON-EVENT WEEKDAY RV) ===")
PAIR_MAP = {
    "USD": "download/EURUSD_M1_2020_2025.parquet",
    "EUR": "download/EURUSD_M1_2020_2025.parquet",
    "GBP": "download/GBPUSD_M1_2020_2025.parquet",
    "JPY": "download/USDJPY_M1_2020_2025.parquet",
    "CHF": "download/USDCHF_M1_2020_2025.parquet",
    "AUD": "download/AUDUSD_M1_2020_2025.parquet",
}
cache = {}
for ccy, path in PAIR_MAP.items():
    m1 = pd.read_parquet(path)
    idx = pd.DatetimeIndex(m1.index).tz_convert("UTC").as_unit("ns")
    lr = np.diff(np.log(m1["mid_c"].to_numpy()), prepend=np.nan) * 1e4
    gap = np.diff(idx.asi8, prepend=idx.asi8[0] - 60_000_000_000) / 6e10
    r2 = np.where((gap <= 5) & np.isfinite(lr), lr ** 2, np.nan)
    mod = idx.hour * 60 + idx.minute
    dow = idx.day_of_week
    cache[ccy] = (idx.asi8, r2, mod, dow)

for (ccy, ev), grp in df.groupby(["currency", "event"]):
    tn, r2, mod, dow = cache[ccy]
    ev_ns = pd.DatetimeIndex(pd.to_datetime(grp["time_utc"], utc=True)).as_unit("ns").asi8
    # 5-minute window [t, t+5m): bars closing at t+1m .. t+5m (or t .. t+5m)
    post_vals = []
    ev_mods = set()
    ev_days = set()
    for e in ev_ns:
        i0 = int(np.searchsorted(tn, e, side="right"))
        i1 = int(np.searchsorted(tn, e + 5 * 60_000_000_000, side="right"))
        if i1 > i0:
            v = r2[i0:i1]
            v = v[np.isfinite(v)]
            if len(v):
                post_vals.append(float(np.mean(v)))
                ev_mods.update(mod[i0:i1].tolist())
        ev_days.add(int(e // 86_400_000_000_000))
    # baseline: non-event weekdays at the same UTC minutes-of-day
    base_mask = np.isin(mod, list(ev_mods)) & (dow < 5) & np.isfinite(r2)
    # exclude event days
    day_id = tn // 86_400_000_000_000
    base_mask &= ~np.isin(day_id, list(ev_days))
    ev_rv = float(np.mean(post_vals)) if post_vals else np.nan
    base_rv = float(np.mean(r2[base_mask])) if base_mask.any() else np.nan
    ratio = ev_rv / base_rv if base_rv > 0 else np.nan
    print(f"  {ccy} {ev:6s} (n={len(post_vals):2d}): event_rv={ev_rv:7.3f} vs baseline_rv={base_rv:6.3f} | ratio={ratio:5.2f}x")
