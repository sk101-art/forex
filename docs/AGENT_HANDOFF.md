# Agent handoff: everything that changed, and everything left to do

**For:** the local coding agent on Sujay's machine (Windows, project at `C:\Users\sujay\Downloads\forex`).
**Written:** 23 Dec 2026. **Repo:** `sk101-art/forex`, branch `main`.

Read this whole file before touching anything. Do the tasks **in order**. Several steps are irreversible (the freeze tag, the holdout runs), and doing them out of order ruins the experiment.

---

## 0. Ground rules

1. **Never invent data.** Every event date comes from an official source, with its URL in the row. Every number in docs comes from a file the code wrote.
2. **Never look at holdout prices before the freeze.** Do not download, open, plot or "sanity check" any 2010–2019 or 2026 price data before the `freeze-v2` tag exists and is pushed. Do not check event dates against price spikes in those years either.
3. **Never change a guarded path after the tag:** `engine/`, `events*.csv`, `docs/PROTOCOL_V2.md`, `config/`, `requirements.txt`. If a bug is found after the tag, stop and report it to Sujay. Do not fix it and rerun.
4. **Run each holdout exactly once.** Commit whatever it shows. Never edit result files by hand.
5. **One commit per task**, message starting with the task id (e.g. `T3: tiers from 2020-2022`). Push after each.
6. **Stop and ask Sujay** when a step needs an account, a password, a card, or a choice this file doesn't make.
7. Report at the end in the format in section 9.

---

## 1. Pull and set up

Your local copy has commits from before 23 Dec evening. Someone else (Claude, working in the cloud) pushed about 15 commits since. Get them first.

```powershell
cd C:\Users\sujay\Downloads\forex
git status                       # must be clean; if not, commit or stash your local changes first
git fetch origin
git log --oneline HEAD..origin/main   # see what's new
git pull --rebase origin main
```

If the rebase conflicts, **prefer the remote version** for anything under `engine/`, `tests/`, `results/`, `docs/`, `requirements.txt`, `.github/`, and stop to ask about anything else.

Then update the environment:

```powershell
python -m pip install -r requirements.txt     # adds numba 0.68.1, quantile-forest 1.4.2, httpx
cd web; npm ci; cd ..
```

Check that everything passes:

```powershell
python -m pytest -q                            # expect 37 passed (without download/ it uses synthetic bars)
python -m engine.report_from_summaries --check # expect "HEADLINE.md up to date"
cd web; npx tsc --noEmit; npm test; cd ..
```

If anything fails, stop and report. Do not continue.

---

## 2. What changed since your last session (read, don't redo)

| Area | Change | Files |
| --- | --- | --- |
| Tests | Tests that needed `download/` now use deterministic synthetic bars when it's missing, so CI tests the same code paths | `tests/conftest.py` |
| Live model | `forecaster.py` calls `fit_and_forecast_from_series` from `fx_vol_lab.py` (your L1 fix), plus a parity test | `engine/api/forecaster.py`, `tests/test_api.py` |
| Results | Stale 663-event tables removed from `RESULTS.md`; `results/runs/HEADLINE.md` is generated from committed `summary.json` and CI-checked; old runs moved to `results/archive/` | `engine/report_from_summaries.py` |
| Fair ablation | Same forecasts, plain ACI vs session/news ACI: news coverage 78–86% vs 90–91%, Winkler better in 12/12 pair-horizons | `HEADLINE.md` |
| Provenance | `results/MANIFEST.json` (code SHA, versions, calendar hash, output hashes) | `engine/make_manifest.py` |
| API honesty | 99% bands calibrated directly (no 1.85× or 2.2× cap); `cov99_news` replaced by `cov99_news_backtest` + n; `touch_reliable` measured (≤ 3 pts error, n ≥ 100); conditions label is descriptive | `engine/api/forecaster.py`, `schemas.py`, `service.py` |
| Website | Replay banner on every page; badge shows data end date; "noise-level stop"; "Lower / Moderate est. cost / Event or high cost"; stop-outs labelled simulation | `web/src/...` |
| Disclosure | README states GDP/PPI were dropped after seeing 2020–2025 price reactions; green CI = software tests only | `README.md`, `RESULTS.md`, methodology page |
| CI | Python 3.11 (3.11.9 isn't on the runner); results check step | `.github/workflows/ci.yml` |
| **v2 method** | Event-time kernel; calibration methods: global ACI, Mondrian-news ACI, conformal PID, SPCI (quantile random forest), conditional conformal (online approx.), kernel per-tier ACI, hybrid | `engine/event_kernel.py`, `engine/conformal_methods.py` |
| **v2 runner** | One benchmark for `dev` (2020–2025), `backward` (2010–2019) and `forward` (2026) periods | `engine/benchmark_v2.py` |
| **Pre-registration** | Method, tier rule, selection rule, primary test and success criteria fixed in writing | `docs/PROTOCOL_V2.md` |
| **Holdout locks** | `engine/holdout_backward.py` and `engine/holdout_2026.py` refuse to run without tag `freeze-v2`, if guarded files changed, if the tree is dirty, if holdout price files are older than the tag, or if already run | |
| Calendars | Source-only validator (never reads prices) | `engine/validate_calendar.py` |
| Data | Generic bid/ask merger for any period | `engine/merge_pairs.py` |
| **Report + tests (frozen with the protocol)** | Selection rule (§6) and primary test (§7) with release-day block bootstrap; writes `REPORT.md` and `PRIMARY_TEST.json` | `engine/report_v2.py` |
| Forward lock | Forward holdout uses tag `freeze-v2.1`, which must descend from `freeze-v2` and differ in guarded files **only** by `events_2026.csv` | `engine/holdout_2026.py` |
| Plans | v2 research plan, live-data plan | `docs/PLAN_V2_EVENT_TIME_CONFORMAL.md`, `docs/LIVE_DATA_PLAN.md` |
| Simulations | v1 withdrawn (ordering bug); v2 with 4 worlds × 20 seeds | `research/sims/` |

Read `docs/PROTOCOL_V2.md` in full now. It is the contract for everything in sections 3–6.

---

## 3. Before the freeze (all of these happen before tag `freeze-v2`)

### T1. Add `local_time`, `tz`, `source_url` columns to `events.csv`

The validator requires them; the current file has only `time_utc, currency, impact, event`.

- Edit `engine/build_events.py` so `add_dates(...)` also writes `local_time`, `tz` and a `source_url` per event type (one official URL per type and year is fine, e.g. the BLS schedule page for that year).
- Rebuild `events.csv`. The 567 existing rows must keep exactly the same `time_utc` values. Check with a diff on `time_utc`.
- `python -m engine.validate_calendar events.csv` must print `OK`.

### T2. Add US_GDP and US_PPI back, 2020–2025

- Dates from the official sources only: BEA release schedule (GDP advance, second and third estimates; use **all** GDP releases at 08:30 New York) and BLS PPI schedule (08:30 New York).
- Add them to `build_events.py` as new lists, rebuild `events.csv`, validate (`OK`).
- Expected: about 12 PPI and about 12 GDP rows per year. The validator warns if a year is off by more than 2.
- Do **not** use price data to check them.

### T3. Build `events_2010_2019.csv` (backward holdout calendar)

- All 12 types: US_NFP, US_CPI, US_GDP, US_PPI, FOMC, ECB, BoE, UK_CPI, BoJ, RBA, AU_EMP, SNB.
- Sources (archives): BLS (NFP, CPI, PPI), BEA (GDP), federalreserve.gov FOMC historical calendars (statement time 14:00 NY; use the actual statement time if different, e.g. 2011–2012 press-conference days at 12:30), ECB monetary policy decisions archive (13:45 CET until mid-2022), Bank of England MPC dates (12:00 London), ONS (UK CPI 09:30 London before 2018, 07:00 from 2018 onward; check), BoJ monetary policy meeting results (time varies: record the actual announcement time if published, otherwise use the meeting end date with `local_time` = 12:00 and add `time_uncertain=1`), RBA (14:30 Sydney), ABS labour force (11:30 Sydney), SNB (09:30 Zurich, quarterly; **include 15 Jan 2015 10:30**, the unscheduled floor removal, flagged `scheduled=0`).
- Historical release times changed over the decade. Put the time that applied **on that date** in `local_time`, with the source.
- Add columns `scheduled` (1/0) and `time_uncertain` (1/0) if needed; the benchmark ignores extra columns.
- Validate: `python -m engine.validate_calendar events_2010_2019.csv`. Fix every error; the per-year count check is advisory for years with known changes. Write the explanation for each warning in `docs/CALENDAR_NOTES.md`.

#### T3 update (24 Dec): working sources for the blocked types

Many official sites return 403/404 to scripts without a browser-like `User-Agent`, or build their archive lists with JavaScript. Try in this order, and record the exact URL you used in `source_url`:

| Type | Source | Notes |
| --- | --- | --- |
| US_NFP, US_CPI, US_PPI, US_GDP | **ALFRED** (St. Louis Fed vintage archive): `https://api.stlouisfed.org/fred/release/dates?release_id=<id>&realtime_start=2010-01-01&realtime_end=2019-12-31&include_release_dates_with_no_data=true&api_key=<key>&file_type=json`. Release ids: Employment Situation **50**, CPI **10**, PPI **46**, GDP **53** (check each id's name with `/fred/release?release_id=`). Free API key: Sujay registers at fred.stlouisfed.org. | Gives dates only; time is 08:30 New York for all four. Cross-check 3 dates per year against the BLS archive pages (`https://www.bls.gov/bls/news-release/empsit.htm`, `cpi.htm`, `ppi.htm`) using a request with a `User-Agent: forex-research (email)` header, or Sujay opens them in a browser. `stlouisfed.org` is accepted by the validator. |
| BoJ | `https://www.boj.or.jp/en/mopo/mpmsche_minu/past.htm` (lists 2010–2025 meetings). Decision statement URL pattern `/en/mopo/mpmdeci/state_YYYY/kYYMMDDa.htm` (2011–2014: no `a`). | Announcement time isn't fixed: use the time on the statement if shown; otherwise `local_time` 12:00 Tokyo and `time_uncertain=1`. |
| ECB | Year pages `https://www.ecb.europa.eu/press/govcdec/mopo/YYYY/html/index.en.html`, or the ECB press release archive filtered to "Monetary policy decisions". | 13:45 CET for 2010–2019. If the page needs JavaScript, Sujay saves it from a browser (File → Save) into `sources/` and you parse the saved HTML. |
| BoE | Bank Rate decisions and MPC minutes archive on bankofengland.co.uk (one page per decision). | 12:00 London. |
| UK_CPI | ONS "Consumer price inflation" bulletin, *previous releases* page. | **Time changed during the decade** (09:30 earlier, 07:00 later); use the time on each bulletin and cite it. |
| SNB | snb.ch monetary policy assessments (quarterly) and press releases. | 09:30 Zurich; add **15 Jan 2015 10:30** with `scheduled=0`. |
| AU_EMP | ABS Labour Force, Australia (cat. 6202.0) past releases. | 11:30 Sydney. |
| FOMC, RBA, US_GDP | Already fetched by you. Keep them. | |

Fallback for anything still blocked: Sujay opens the official page in a browser and saves it into `sources/<type>/`; you parse the saved copy and cite the original URL. **Never** use a third-party calendar (Forex Factory, Investing.com) or price spikes to fill gaps.

### T5 update (24 Dec): run H = 15 too, before the freeze

The selection rule pools both horizons, so the H = 15 development run is required before T7. Start it now and let it run (about 1.5–2 hours):

```powershell
python -m engine.benchmark_v2 --period dev --horizons 15
python -m engine.report_v2 results/v2_dev
```

The selection rule was fixed on 24 Dec (see `docs/PROTOCOL_V2.md`, Changelog): `hybrid` is no longer a candidate because its event-hour score is identical to `kernel_tier`'s by construction. On H = 60 alone the candidate is now `kernel_tier`. The final candidate is whatever the report says after H = 15 is added.

#### T3 final (24 Dec): what's done and what's left

Done by Claude, committed: `sources/calendar_raw/events_2010_2019_RBA_ECB_SNB.csv` (RBA 110, ECB 100, SNB 40 scheduled + 3 unscheduled), validated `OK`. **Do not refetch these.**

Left for you, then merge everything into `events_2010_2019.csv`:
- US_NFP, US_CPI, US_PPI, US_GDP: from your ALFRED pull, 08:30 America/New_York, `scheduled=1`.
- FOMC: from `fomc_historical_year.htm` (statement time 14:00 New York; 2011–2014 press-conference meetings released the statement at 12:30, so use the time given per meeting).
- BoJ: from `past.htm`, `time_uncertain=1` unless the statement shows a time; `local_time` 12:00 Tokyo when uncertain.
- BoE: `Bank-Rate.asp` lists **changes only**, not every meeting. Use the official MPC voting history spreadsheet on bankofengland.co.uk (search the site for "MPC voting history"), which lists every meeting date; 12:00 London (2015-08 onward "Super Thursday" releases were still 12:00).
- **UK_CPI and AU_EMP are excluded from the backward calendar** (see PROTOCOL_V2 changelog). Don't build them.
- Columns: `time_utc,currency,event,local_time,tz,source_url,scheduled,time_uncertain`. Sort by `time_utc`.
- `python -m engine.validate_calendar events_2010_2019.csv` must print `OK` (per-year count warnings for UK_CPI/AU_EMP are expected; note them in `docs/CALENDAR_NOTES.md`).

### T4. Build the event tiers from 2020–2022 only

```powershell
python -m engine.benchmark_v2 --build-tiers --period dev --horizons 60
```

This writes `results/v2_dev/event_tiers.csv` and `event_response_ratios.csv`, then the dev run for H = 60.
- Check that every one of the 12 types has a row and a tier. If a type has fewer than 10 events, report it.
- Replace the old "9× to 135×" figures in `docs/PLAN_V2_EVENT_TIME_CONFORMAL.md` and `README.md` with the new medians and intervals from `event_tiers.csv`.

### T5. Development run, both horizons

```powershell
python -m engine.benchmark_v2 --period dev --horizons 60 15
```

- Outputs: `results/v2_dev/predictions_h60.parquet`, `predictions_h15.parquet`, `summary_h60.json`, `summary_h15.json`.
- Expect a long run (SPCI refits a random forest every 500 origins per pair; H = 15 has 4× the origins). Let it finish.
- Then run the (already written, frozen) report and selection rule:
  ```powershell
  python -m engine.report_v2 results/v2_dev
  ```
  It writes `results/v2_dev/REPORT.md` ending with **"Candidate: X"**. That candidate is fixed for both holdouts. Copy it into `docs/FREEZE_LOG.md` after the tag (T7).
- Check the predictions file size. If over 100 MB, don't commit it: add it to `.gitignore`, attach it to a GitHub Release instead, and record its SHA-256 in the manifest. Before publishing it anywhere public, Sujay must check Dukascopy's terms on derived data.
- Commit the summaries and the report.

### T6. Final pre-freeze checks

```powershell
python -m pytest -q
python -m engine.make_manifest
git status            # must be clean after committing
```

Then **stop and show Sujay**: the tiers table, the dev report and the selected candidate. Wait for his go-ahead before T7.

---

## 4. The freeze (irreversible; needs Sujay's go-ahead)

### T7. Tag and push

```powershell
git tag -a freeze-v2 -m "Pre-registered v2 protocol, methods, tiers and dev results"
git push origin freeze-v2
```

Write the tag's commit SHA and the time into `docs/FREEZE_LOG.md` in a **separate commit after** the tag (`docs/` outside `PROTOCOL_V2.md` isn't guarded).

---

## 5. Backward holdout (after the tag only)

### T8. Download 2010–2019 data (only now)

```powershell
foreach ($p in "eurusd","gbpusd","usdjpy","audusd","usdchf","eurgbp") {
  foreach ($side in "bid","ask") {
    npx dukascopy-node -i $p -from 2010-01-01 -to 2020-01-01 -t m1 -p $side -f csv -dir download --cache
  }
}
python -m engine.merge_pairs --from 2010-01-01 --to 2020-01-01 --label 2010_2019
```

- If a download stops part-way, rerun the same command (cache makes it resume). Don't hand-edit CSVs.
- Record the download start and end times in `docs/FREEZE_LOG.md`.

### T9. Run the backward holdout once

```powershell
python engine/holdout_backward.py
```

- If it prints `REFUSED`, read the reason and fix only the stated cause (e.g. dirty tree). If the cause would need a change to a guarded file, stop and report.
- When it finishes, run the frozen report and primary test with the candidate from the dev report:
  ```powershell
  python -m engine.report_v2 results/holdout_backward --candidate <candidate from results/v2_dev/REPORT.md>
  ```
- Commit everything under `results/holdout_backward/` unchanged (`REPORT.md`, `PRIMARY_TEST.json`, summaries, `RUN.json`; predictions per the size rule in T5).

### T10. Read the primary result

`PRIMARY_TEST.json` → `primary.success` is the pre-registered verdict (event-hour Winkler change vs `mondrian_news`, 95% interval over release-day blocks entirely below 0 **and** overall coverage 89–91%). Report it to Sujay verbatim with the interval, whatever it is. Do not rerun with a different candidate, horizon or period split.

---

## 6. Forward holdout (January 2027)

### T11. 2026 calendar and the forward tag
Build `events_2026.csv` from official 2026 schedules (same 12 types and columns) and validate with `python -m engine.validate_calendar events_2026.csv --year 2026`. Then, **before downloading any 2026 prices**:

```powershell
git checkout freeze-v2 -b forward-calendar
git add events_2026.csv
git commit -m "T11: 2026 calendar (only change on top of freeze-v2)"
git tag -a freeze-v2.1 -m "freeze-v2 + events_2026.csv only"
git push origin forward-calendar freeze-v2.1
git checkout main
git merge --no-ff forward-calendar
git push origin main
```

`engine/holdout_2026.py` checks that `freeze-v2.1` descends from `freeze-v2` and that the only guarded file it changes is `events_2026.csv`. Anything else and it refuses.

### T12. Run the forward holdout (after 2027-01-02)

```powershell
foreach ($p in "eurusd","gbpusd","usdjpy","audusd","usdchf","eurgbp") {
  foreach ($side in "bid","ask") {
    npx dukascopy-node -i $p -from 2026-01-01 -to 2027-01-01 -t m1 -p $side -f csv -dir download --cache
  }
}
python -m engine.merge_pairs --from 2026-01-01 --to 2027-01-01 --label 2026
python engine/holdout_2026.py
python -m engine.report_v2 results/holdout_2026 --candidate <same candidate>
```

Commit `results/holdout_2026/` unchanged and report `PRIMARY_TEST.json` verbatim.

---

## 7. Live paper-forecast record (can start now, in parallel; not guarded)

Follow `docs/LIVE_DATA_PLAN.md`. Needs Sujay for accounts; ask before signing up anywhere.

| Id | Task |
| --- | --- |
| L-a | Sujay registers TrueFX and checks OANDA practice eligibility. Record results in `config/feeds.yml` **after** the freeze tag (`config/` is guarded), or in `docs/FEEDS.md` before it. |
| L-b | `live/collector_truefx.py`: poll every 5 s, 1-minute bid/ask bars, gaps marked. Put live code under `live/`, not `engine/`, so it doesn't touch guarded paths. |
| L-c | `live/ledger.py` + `live/verify_log.py`: hash-chained JSONL, `missed` records, tamper test. |
| L-d | `live/settler_dukascopy.py`: settle forecasts against Dukascopy 1-minute data after horizon + 90 min. |
| L-e | Daily publish: commit the log, attach to a GitHub Release, OpenTimestamps proof. |
| L-f | Deploy on an always-on machine (Oracle Cloud Always Free; Sujay creates the account). |
| L-g | Website panels: live since, settled, missed, coverage by session and tier with n and intervals, same-time ATR and plain-ACI baselines, feed health. |

---

## 8. Website follow-ups (not guarded; any time)

1. Track record page: add the plain-ACI ablation table from `HEADLINE.md` as the main comparison, above the ATR comparison.
2. When `results/v2_dev/REPORT.md` exists, add a "v2 development results (not a holdout)" section.
3. After each holdout, add its `PRIMARY_TEST.md` result verbatim, success or failure.
4. Event replay page (Plan v2.1, Phase 5): seeded random sample from all eligible events, publish the seed and the full list, add a "show me a failure" button.
5. Lighthouse on the deployed site (Vercel, needs Sujay's account): report scores; target ≥ 90.

---

## 9. Report back to Sujay in this format

```
Done: T1 ... T6 (commits: abc123, ...)
Blocked: <task> — <reason> — <what Sujay must do>
Numbers: tiers table (12 rows), dev candidate, dev event-hour Winkler vs mondrian_news
Warnings: anything odd (e.g. a type with < 10 events, a calendar year off by > 2)
Next: the exact next step and whether it needs Sujay's go-ahead
```

Never write "done" for a task without its commit hash and the command output that shows it worked.
