# Initial dataset audit

**Retrieved:** 2026-12-01 from the creator's public `output/` directory on GitHub (the same maintained dataset described on Kaggle). Raw files are local under `data/raw/` and excluded from Git.

## Eligibility check

| Check | Measured result |
|---|---:|
| Race result rows after joining to races, 2000–2025 | 10,558 |
| Columns in `results.csv` joined to race ID, season and date | 20 |
| Seasons covered | 26/26 (2000 through 2025) |
| Rows with a race date | 10,558/10,558 |
| Result rows before/after race join | 27,590 / 27,590 |
| Results without a matching race | 0 |
| Duplicate `(raceId, driverId)` rows in scope | 0 |
| Numeric and categorical fields | Both present (e.g. `grid`, `positionOrder`, `points`; `positionText`) |
| License | CC0 for data, as stated by the creator; repository code is MIT |

The relevant analysis table therefore exceeds the course minimum of 5,000 rows and 8 columns. `races.date` provides the date field and the relational IDs support joins. The temporary merge indicator used for the audit is excluded from the 20-column count.

## Source file inventory

Dimensions and missing-cell counts measured from the 17 downloaded CSVs. `\N` is read as a missing value for this inventory; the raw files remain unchanged.

| CSV | Rows × columns | Missing cells | Exact duplicate rows |
|---|---:|---:|---:|
| circuits.csv | 78 × 9 | 0 | 0 |
| constructor_results.csv | 13,041 × 5 | 13,020 | 0 |
| constructor_standings.csv | 13,807 × 7 | 0 | 0 |
| constructors.csv | 214 × 5 | 0 | 0 |
| driver_standings.csv | 35,718 × 7 | 0 | 0 |
| drivers.csv | 879 × 9 | 1,629 | 0 |
| lap_times.csv | 632,937 × 6 | 0 | 0 |
| pit_stops.csv | 12,783 × 7 | 1 | 0 |
| practice_results.csv | 1,901 × 6 | 0 | 0 |
| qualifying.csv | 11,298 × 9 | 12,358 | 0 |
| races.csv | 1,165 × 18 | 11,451 | 0 |
| results.csv | 27,590 × 18 | 124,270 | 0 |
| seasons.csv | 77 × 2 | 0 | 0 |
| sprint_results.csv | 590 × 16 | 145 | 0 |
| status.csv | 141 × 2 | 0 | 0 |
| tire_stints.csv | 2,208 × 7 | 5 | 0 |
| weather.csv | 39 × 11 | 0 | 0 |

## Relevant columns and issues to investigate

`results.csv` has 18 columns: numeric IDs (`resultId`, `raceId`, `driverId`, `constructorId`, `statusId`), race fields (`grid`, `position`, `positionOrder`, `positionText`, `laps`), and points/timing fields. `races.csv` has `raceId`, numeric `year` and `round`, categorical event/location references and text fields, plus `date` and session dates/times. The tables join on `raceId`; driver, constructor and status lookups join on their matching IDs.

In 2000–2025, `position` is missing for 2,196/10,558 result rows while `positionOrder` and `grid` are present. The schema defines `position` as the final classified position and `positionOrder` as a sorting order that also includes unclassified entries, so the latter cannot replace the former for places gained. The explicit pre-race statuses found are 2 “107% Rule”, 6 “Did not qualify”, 3 “Did not start” and 31 “Withdrew”; these 42 rows remain in the data but are excluded from Q3's starters denominator. Across the full historical table, 91 repeated `(raceId, driverId)` pairs occur, but all are before 2000; the `resultId` key is unique. This is consistent with historical shared-car entries and is not a reason to delete rows.

Race dates in scope run from 2000-03-12 to 2025-12-07. The number of races per season varies from 16 to 24. Sprint results are present in a separate `sprint_results.csv`; the primary analysis will use only `results.csv`.

## License and provenance

The creator's dataset README says the data is **CC0: Public Domain** and separately says the repository code is MIT licensed. The Kaggle page is the distribution page, but its license panel was not machine-readable during this audit; the creator's dataset README is the accessible license statement used here. Upstream describes historical data as based on Ergast and 2025–2026 additions from Jolpica-F1, with weather/tire/practice additions from FastF1. No source CSV has been edited.

## Machine-readable details

Run `python scripts/audit_dataset.py` after downloading the files to regenerate `audit_report.json` locally. That report records every source column and inferred dtype, per-column missing counts, duplicate checks, and scope join counts. The JSON report is intentionally ignored by Git because it is a generated audit artifact.
