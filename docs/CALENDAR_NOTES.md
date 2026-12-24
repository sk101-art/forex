# Calendar notes: events_2010_2019.csv

Built from official sources only (`source_url` per row); no price data was used. Rows: 1,039 (10 types; UK_CPI and AU_EMP excluded, see PROTOCOL_V2 changelog).

## Cleaning applied to ALFRED pulls (`sources/calendar_raw/clean_2010_2019.py`)

ALFRED release dates include every day FRED updated a release, not only headline releases.
- **US_CPI, US_PPI:** in months with two dates (every February: BLS annual seasonal-factor revision), the later date is the headline release and is kept.
- **US_NFP:** in months with two dates (2012-12, 2013-05), the earlier date is the Employment Situation release and is kept.
- **US_GDP:** per month, the first date on or after day 20 is kept (advance, second and third estimates fall late in the month); the October 2013 shutdown delays are kept explicitly (2013-11-07, 2013-12-05, 2013-12-20). 2019 has 11 rows because the Q4 2018 advance and second estimates were combined after the Jan 2019 shutdown.

## Unscheduled (`scheduled=0`, diagnostics only, never given to the forecaster)
FOMC 2019-10-11 (T-bill purchase statement); BoJ 2010-05-10 and 2010-08-30 (emergency meetings), 2011-11-30 (coordinated central bank action); SNB 2011-09-06 (minimum exchange rate), 2014-12-18 (negative rate), 2015-01-15 (floor removal).

## Expected count differences
- BoJ: 14–16 meetings a year before 2016 (two meetings in April and October), 8 from 2016.
- BoE: 12 a year until 2016, 8 from 2017 (2016 has 11).
- ECB: 12 a year until 2014, 8 from 2015.
- SNB: 4 scheduled assessments a year, plus the unscheduled rows above.
- BoJ has `time_uncertain=1` on rows without a published announcement time (12:00 Tokyo used).
