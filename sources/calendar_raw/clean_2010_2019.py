"""Remove ALFRED vintage-update days that are not headline releases, and mark unscheduled meetings.
Rules (documented in docs/CALENDAR_NOTES.md). Uses calendar dates only, never prices."""
import pandas as pd

e = pd.read_csv("events_2010_2019.csv")
t = pd.to_datetime(e.time_utc, utc=True)
e["_d"], e["_ym"] = t.dt.tz_convert("America/New_York").dt.day, t.dt.strftime("%Y-%m")
drop = set()
for ev, keep in (("US_CPI", "last"), ("US_PPI", "last"), ("US_NFP", "first")):
    g = e[e.event == ev]
    for ym, gg in g.groupby("_ym"):
        if len(gg) > 1:
            k = gg.index[-1] if keep == "last" else gg.index[0]
            drop |= set(gg.index) - {k}
shutdown_gdp = {"2013-11-07", "2013-12-05", "2013-12-20"}          # BEA releases delayed by the Oct 2013 shutdown
g = e[e.event == "US_GDP"]
for ym, gg in g.groupby("_ym"):
    dates = pd.to_datetime(gg.time_utc).dt.strftime("%Y-%m-%d")
    special = gg[dates.isin(shutdown_gdp)]
    late = gg[gg["_d"] >= 20]
    keep = set(special.index) | ({late.index[0]} if len(late) and not len(special) else set())
    drop |= set(gg.index) - keep
unsched = {("FOMC", "2019-10-11"), ("BoJ", "2010-05-10"), ("BoJ", "2010-08-30"), ("BoJ", "2011-11-30")}
d = pd.to_datetime(e.time_utc).dt.strftime("%Y-%m-%d")
for ev, day in unsched:
    e.loc[(e.event == ev) & (d == day), "scheduled"] = 0
out = e.drop(index=sorted(drop)).drop(columns=["_d", "_ym"])
out.to_csv("events_2010_2019.csv", index=False)
print("dropped", len(drop), "rows; now", len(out))
print(out.groupby(["event", pd.to_datetime(out.time_utc).dt.year]).size().unstack().to_string())
