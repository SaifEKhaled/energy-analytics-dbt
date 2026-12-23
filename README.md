# energy-analytics-dbt

ELT pipeline on real Italian grid data: hourly load, the grid operator's
day-ahead forecast, zonal prices and solar/wind generation for Italy's six
bidding zones, 2015 to September 2020 (ENTSO-E transparency data via
[Open Power System Data](https://doi.org/10.25832/time_series/2020-10-06)).
Python lands the raw data in PostgreSQL, dbt models it into a star schema,
37 data tests guard it, and GitHub Actions rebuilds everything from the source
download on every push.

Live dbt docs and lineage: https://saifekhaled.github.io/energy-analytics-dbt/

![load 2020 vs 2019](docs/images/lockdown.png)

## What the data shows

- **The spring 2020 lockdown cut national load by 19.6%** against the same
  weeks of 2019 (weekday-aligned). The industrial North and Centre-North
  dropped 23%, Sicily and Sardinia only 7 to 9%. (The 2019 dip in late April
  is Easter plus the 25 April and 1 May holidays.)
- **The South runs on wind and sun.** Solar and wind made up 52% of its load
  over the period, and more than all of it on 155 weekday peak periods, with the
  surplus flowing north. In the North it is 4%. The North alone is 56% of
  Italy's load.
- **The TSO's load forecast is worst where renewables are biggest:** mean
  absolute error 2.8% in the North, 6.1% in the South and Sardinia, and
  slightly too high on average in every zone.

![zones](docs/images/zones.png)

## Pipeline

```mermaid
flowchart LR
    A["OPSD release 2020-10-06<br/>(sha256 checked)"] -->|download_opsd.py| B["raw.opsd_it_hourly<br/>1.7M rows, all text"]
    B --> C["stg_opsd__hourly<br/>typed, pivoted"]
    C --> D["int_zone_hourly<br/>local time, peak split"]
    D --> E["fct_zone_hourly<br/>incremental"]
    S["seed: zones"] --> Z["dim_zone"]
    E --> F["fct_zone_daily"]
    E --> G["fct_forecast_accuracy_monthly"]
    F --> R["rpt_lockdown_2020"]
    Z --> F
    T["dim_date"] --> E
    F --> M["Metabase / figures"]
```

| Layer | Model | Grain |
|---|---|---|
| raw | `raw.opsd_it_hourly` | hour × area × variable, untyped, as downloaded |
| staging | `stg_opsd__hourly` | hour × area (national total + 6 zones) |
| intermediate | `int_zone_hourly` | hour × zone, in Europe/Rome time |
| marts | `dim_zone`, `dim_date` | zone; local day (with 23/25-hour DST days) |
| marts | `fct_zone_hourly` | hour × zone, incremental (302k rows) |
| marts | `fct_zone_daily` | day × zone × peak/off-peak (21.6k rows) |
| marts | `fct_forecast_accuracy_monthly` | month × zone |
| marts | `rpt_lockdown_2020` | zone |

Some decisions:

- **Raw stays text.** `load_to_postgres.py` only does a `COPY`. Casting happens
  in staging, so the raw table is always a faithful copy of the download.
- **Missing values are flagged, not dropped.** Staging keeps every hour.
  Averages skip nulls and the counts of missing hours are kept next to them.
- **Local time, not UTC.** Peak hours (weekdays 08:00 to 20:00, the GME
  definition) and days are Italian local time, so `dim_date` knows that the
  DST days have 23 and 25 hours, and the completeness test uses that.
- **Incremental with a lookback.** `fct_zone_hourly` reprocesses the last 7
  days on every run (`delete+insert`), since TSOs revise recent hours. CI runs
  it incrementally on top of a full build and tests again.
- **Contracts** are enforced on `dim_zone` and `fct_zone_daily`, the tables BI
  reads.

## Data tests and what they found

37 tests: uniqueness at every grain, relationships to the dimensions, accepted
values and ranges, and four singular tests:

| Test | What it checks | On this data |
|---|---|---|
| `assert_zones_sum_to_national` | the six zones add up to the national load within 1% | **43 hours** are off, by up to 2.8%: warns, fails above 100 |
| `assert_every_hour_present` | every zone has 23, 24 or 25 hours on every local day | passes, 11 DST days included |
| `assert_no_severely_incomplete_days` | no zone-day is more than 20% missing | passes |
| `assert_forecast_not_wildly_off` | forecast within 50% of actual load | **403 hours**, mostly Sardinia: warns |

One test was wrong the first time: a 0–100% range on solar and wind share
failed on 258 zone-days in the South and Sardinia. The data was right (those
zones export), so the column became `solar_wind_vs_load_pct` with no upper bound.

## CI

- `dbt_ci.yml`: Postgres service container, the pinned OPSD download (cached),
  extract and load, `dbt build`, then an incremental `dbt build` on top.
- `docs.yml`: the same load, `dbt seed` + `dbt run` + `dbt docs generate`,
  published to GitHub Pages. It does not run the tests, so a data-quality
  failure never takes the docs down.

## Run it

```bash
docker compose up -d                      # Postgres, pgAdmin, Metabase (localhost:3000)
pip install -r requirements.txt

python ingestion/download_opsd.py         # 130 MB once, then extracts Italy
python ingestion/load_to_postgres.py      # 1.7M rows, a few seconds

mkdir -p ~/.dbt && cp dbt_project/profiles.yml.example ~/.dbt/profiles.yml
cd dbt_project && dbt deps && dbt build   # about 10 s
dbt docs generate && dbt docs serve

cd .. && python scripts/figures.py        # README figures from the marts
```

## Layout

```
ingestion/        download_opsd.py, load_to_postgres.py
dbt_project/
  models/         staging, intermediate, marts (+ reports)
  seeds/          zones.csv
  tests/          singular tests
scripts/          figures.py
.github/workflows dbt_ci.yml, docs.yml
```

## Data and license

Data: Open Power System Data, *Data Package Time series*, version 2020-10-06,
from the ENTSO-E Transparency Platform. Code under the MIT License.
