# Analytics Engineering with dbt

![Python](https://img.shields.io/badge/Python-3.11-blue)
![dbt](https://img.shields.io/badge/dbt-Core-orange)
![Postgres](https://img.shields.io/badge/PostgreSQL-16-blue)
![GitHub Actions](https://img.shields.io/badge/CI-GitHub%20Actions-success)
![License](https://img.shields.io/badge/License-MIT-green)

Live dbt docs: https://saifekhaled.github.io/energy-analytics-dbt/

---

## Table of Contents

- [Overview](#overview)
- [Motivation](#motivation)
- [Architecture](#architecture)
- [Data Model / Schema](#data-model--schema)
- [Pipeline Walkthrough](#pipeline-walkthrough)
  - [1. Ingestion](#1-ingestion)
  - [2. Staging](#2-staging)
  - [3. Intermediate](#3-intermediate)
  - [4. Marts](#4-marts)
- [Data Quality Testing](#data-quality-testing)
- [CI/CD](#cicd)
- [Documentation](#documentation)
- [BI Dashboard](#bi-dashboard)
- [Tech Stack](#tech-stack)
- [Repository Structure](#repository-structure)
- [Running Locally](#running-locally)
- [Design Decisions and Trade-offs](#design-decisions-and-trade-offs)
- [Project Status](#project-status)
- [Future Improvements](#future-improvements)
- [License](#license)

---

## Overview

This is an end-to-end analytics engineering project that simulates a real-world ELT pipeline for electricity demand data. Synthetic hourly readings for ten Italian regions are generated, landed into a raw PostgreSQL warehouse, transformed through a layered dbt project (staging, intermediate, marts), validated with automated data quality tests, documented, continuously verified through CI, and finally surfaced through a BI dashboard.

The goal was not just to produce working SQL, but to reproduce the shape of a production analytics engineering workflow: dirty source data, layered transformations with a single source of truth for business logic, tests that catch real problems, a documented and reproducible build, and a dashboard consuming the final mart layer.

## Motivation

Most portfolio SQL projects show a single query or a flat script. This project is structured to demonstrate the practices that separate ad hoc SQL from analytics engineering:

- Layered data modeling (raw to staging to intermediate to marts), with business logic defined exactly once
- Dimensional modeling using a star schema
- Data quality testing, including a custom test expressing a business rule that generic tests cannot
- A CI pipeline that rebuilds the entire warehouse from scratch on every push
- Hosted, auto-generated documentation with full lineage
- A BI layer reading directly from the mart, the way an analyst actually would

The domain is inspired by Terna's public transparency reports on the Italian electricity grid. A synthetic generator is used in place of Terna's live API, since the real API requires registered credentials and enforces rate limits, which is not compatible with a pipeline that rebuilds on every CI run. Because everything downstream of ingestion only depends on the shape of `raw.energy_demand`, swapping the generator for a real API client would require no changes to any dbt model.

## Architecture

```mermaid
flowchart LR

    A["Synthetic Data Generator\n(Python)"]

    subgraph PG["PostgreSQL"]
        B["raw.energy_demand\nLanding Zone"]
    end

    subgraph DBT["dbt"]
        C["stg_energy_demand\nTyping and Flagging"]
        D["int_daily_regional_demand\nDaily Aggregation"]

        subgraph STAR["Analytics Mart (Star Schema)"]
            E["dim_region"]
            F["fct_daily_regional_demand"]
        end
    end

    G["Metabase\nBI Dashboard"]
    H["GitHub Pages\ndbt Docs"]

    A -->|generate synthetic readings| B
    B -->|dbt staging| C
    C -->|business transformations| D
    D --> F
    E --> F
    F --> G
    DBT -.->|dbt docs generate| H
```

Every arrow in this diagram corresponds to an actual dbt model boundary. Nothing is collapsed for the sake of the diagram; the model layer in the repository matches this picture exactly, which you can verify yourself by looking at the [live lineage graph](https://saifekhaled.github.io/energy-analytics-dbt/).

## Data Model / Schema

The mart layer is a small star schema: one fact table at the grain of (date, region, demand period), joined to a region dimension.

```mermaid
erDiagram
    DIM_REGION {
        text region_key PK
        text region_name
    }

    FCT_DAILY_REGIONAL_DEMAND {
        text region_key FK
        date reading_date
        text demand_period
        numeric avg_demand_mw
        numeric max_demand_mw
        numeric min_demand_mw
        int total_readings
        int missing_readings
        int negative_readings
        numeric pct_missing_readings
    }

    DIM_REGION ||--o{ FCT_DAILY_REGIONAL_DEMAND : "region_key"
```

**dim_region**

| Column | Type | Description |
|---|---|---|
| region_key | text (PK) | Surrogate key, hash of region_name via dbt_utils.generate_surrogate_key |
| region_name | text | Italian region name (Lombardia, Lazio, Campania, Sicilia, Veneto, Piemonte, Emilia-Romagna, Puglia, Toscana, Calabria) |

**fct_daily_regional_demand**

Grain: one row per (reading_date, region_key, demand_period).

| Column | Type | Description |
|---|---|---|
| region_key | text (FK to dim_region) | Links to the region dimension |
| reading_date | date | Calendar day of the reading |
| demand_period | text | `peak` (08:00-19:00) or `off_peak` |
| avg_demand_mw | numeric | Mean demand in megawatts, excluding flagged bad readings |
| max_demand_mw | numeric | Max demand, excluding flagged bad readings |
| min_demand_mw | numeric | Min demand, excluding flagged bad readings |
| total_readings | int | Count of all hourly readings in this bucket |
| missing_readings | int | Count of readings that were null at source |
| negative_readings | int | Count of readings with an invalid negative value |
| pct_missing_readings | numeric | missing_readings / total_readings, as a percentage |

The raw and staging layers sit upstream of this and are one row per (timestamp, region):

**raw.energy_demand** (untyped landing table)

| Column | Type |
|---|---|
| reading_timestamp | text |
| region_name | text |
| demand_mw | text |
| source | text |
| _ingested_at | text |

**stg_energy_demand**

| Column | Type | Description |
|---|---|---|
| reading_ts | timestamp | Cast from raw text |
| region_name | text | Trimmed |
| demand_mw | numeric | Cast, nullable |
| data_source | text | Renamed from `source` |
| ingested_at | timestamp | Cast from raw text |
| is_missing_reading | boolean | True if demand_mw is null |
| is_negative_reading | boolean | True if demand_mw is negative |

## Pipeline Walkthrough

### 1. Ingestion

`ingestion/generate_raw_data.py` produces synthetic hourly demand for ten regions across a 90-day window (~21,600 rows), using a fixed base demand per region (a rough proxy for population and industrial load), a daily curve (low overnight, peaks in the morning and evening), a weekend dampener, and Gaussian noise. On top of that clean signal, the generator deliberately injects:

- Approximately 1% missing readings (null values), simulating dropped sensor data
- A smaller rate of invalid negative readings, simulating sensor faults

The random seed is fixed (`random.seed(42)`) so that every run, whether local or in CI, produces byte-identical output. This was a deliberate fix partway through the project: without a seed, the data quality test below would pass or fail inconsistently between runs, which made the pipeline non-reproducible.

`ingestion/load_to_postgres.py` loads the generated CSV into `raw.energy_demand` with every column typed as text. No cleaning or casting happens here. This is intentional: the raw layer exists to preserve an unmodified, auditable copy of what ingestion actually received. Type casting and validation are dbt's job, not the loader's.

### 2. Staging

`stg_energy_demand.sql` casts the raw text columns into real types and computes two boolean flags, `is_missing_reading` and `is_negative_reading`. Critically, it does not drop or filter any rows. A staging layer that silently discards bad data hides the very problems that data quality tests exist to surface; flagging preserves every row so downstream models and tests can decide what to do with it.

### 3. Intermediate

`int_daily_regional_demand.sql` aggregates hourly readings up to a (day, region, demand_period) grain. This is where the only piece of real business logic in the project lives: the definition of peak hours as 08:00 to 19:00, matching Terna's own peak/off-peak convention. It is defined exactly once, here, so no other model or dashboard query has to reimplement or risk diverging from it.

The aggregation uses Postgres's `filter (where ...)` clause:

```sql
avg(demand_mw) filter (where not is_missing_reading and not is_negative_reading) as avg_demand_mw
```

This computes the average over only the clean readings, while `count(*) filter (where is_missing_reading)` in the same query still counts the bad readings. This means a single pass over the data produces both a clean metric and a completeness metric, without a self-join or a second query.

### 4. Marts

`dim_region.sql` builds a small dimension table with a surrogate key generated by `dbt_utils.generate_surrogate_key`, even though the only current attribute is the region name. It is modeled as a proper dimension rather than a bare list of strings so that real attributes (population, grid zone, and so on) can be added later without restructuring the fact table.

`fct_daily_regional_demand.sql` joins the intermediate aggregates to `dim_region` and adds `pct_missing_readings`, a derived completeness percentage. This is the table intended for BI tools to query directly.

## Data Quality Testing

The project runs 19 automated dbt tests, covering:

- Not-null constraints on key identifying and flag columns
- Accepted values (region names must be one of the ten known regions; demand_period must be `peak` or `off_peak`)
- Composite uniqueness (one staging row per region per hour; one fact row per date, region, and period)
- Referential integrity between the fact table and `dim_region`
- Numeric range validation (`avg_demand_mw` cannot be negative; `pct_missing_readings` must fall between 0 and 100)

In addition to the 18 generic tests above, there is one custom singular test:

**`assert_no_severely_incomplete_days.sql`**

```sql
select
    reading_date,
    region_key,
    demand_period,
    pct_missing_readings
from {{ ref('fct_daily_regional_demand') }}
where pct_missing_readings > 20
```

A dbt singular test fails if this query returns any rows. Generic tests like `not_null` or `unique` cannot express a threshold like "more than 20% of readings missing in a single day is a problem worth flagging." That is a business judgment, not a structural constraint, so it is encoded directly as SQL. During development this test caught a real (and expected) case: one bucket with 3 missing readings out of 12 hours, a 25% miss rate, arising naturally from the generator's 1% per-hour injection rate applied across ~360 buckets. Rather than loosen the test to make it pass, it was left as-is, since a real production version of this check should behave identically: fail loudly on genuinely incomplete data, rather than silently averaging over it.

## CI/CD

Two separate GitHub Actions workflows run on every push to `main`:

**`.github/workflows/dbt_ci.yml`** provisions a throwaway Postgres service container, runs the ingestion scripts against it, and executes `dbt build` (all models plus all 19 tests). This is the correctness gate: if a model breaks or a test fails unexpectedly, this workflow goes red.

**`.github/workflows/docs.yml`** runs the same ingestion and load steps, then `dbt run` (deliberately not `dbt build`, so documentation publishing is never blocked by a legitimate data quality finding), followed by `dbt docs generate`, and deploys the resulting static site to GitHub Pages.

Keeping these as two workflows rather than one was a deliberate choice: correctness verification and documentation publishing have different failure semantics, and conflating them would mean a real data quality finding could take the public docs site down.

## Documentation

Full auto-generated dbt documentation, including the interactive lineage graph, every model's compiled SQL, column-level descriptions, and the full test suite, is hosted at:

https://saifekhaled.github.io/energy-analytics-dbt/

It is rebuilt and redeployed automatically on every push to `main`.

## BI Dashboard

![Metabase dashboard](docs/images/metabasefinal.png)

A Metabase instance is included in `docker-compose.yml`, running alongside Postgres and pgAdmin, connected directly to the `dbt_dev_marts` schema. It hosts a "Regional Energy Demand Overview" dashboard built from four questions run directly against `fct_daily_regional_demand`:

- Average demand over time, split by peak and off-peak period
- Average demand by region (a bar chart that visibly reflects the population-weighted baseline demand encoded in the generator, with Lombardia the clear outlier)
- Overall average percentage of missing readings, as a single scorecard number
- The ten days with the highest missing-reading percentage, joined against `dim_region` for readable region names, and a direct read on the same signal the custom singular test checks

This closes the loop from raw synthetic data through to a dashboard an analyst could actually use, without ever leaving the local Docker environment.

## Tech Stack

**Data Platform**
- PostgreSQL 16

**Analytics Engineering**
- dbt Core
- dbt-postgres
- dbt_utils

**Data Engineering**
- Python
- Faker-style synthetic generation (standard library, no external dependency)

**BI**
- Metabase

**DevOps**
- Docker Compose
- GitHub Actions
- GitHub Pages

## Repository Structure

```text
energy-analytics-dbt/
├── docker-compose.yml          Postgres, pgAdmin, Metabase
├── .gitignore
├── README.md
│
├── docs/
│   └── images/
│       └── metabasefinal.png   Dashboard screenshot
│
├── ingestion/
│   ├── generate_raw_data.py    Synthetic hourly demand generator (seeded)
│   ├── load_to_postgres.py     Raw, untyped CSV to Postgres loader
│   └── requirements.txt
│
├── dbt_project/
│   ├── dbt_project.yml
│   ├── packages.yml
│   ├── profiles.yml.example
│   ├── models/
│   │   ├── staging/
│   │   │   ├── stg_energy_demand.sql
│   │   │   └── _staging__models.yml
│   │   ├── intermediate/
│   │   │   └── int_daily_regional_demand.sql
│   │   └── marts/
│   │       ├── dim_region.sql
│   │       ├── fct_daily_regional_demand.sql
│   │       └── _marts__models.yml
│   └── tests/
│       └── assert_no_severely_incomplete_days.sql
│
└── .github/
    └── workflows/
        ├── dbt_ci.yml           Correctness: build and test on every push
        └── docs.yml             Docs: generate and deploy to GitHub Pages
```

## Running Locally

```bash
# 1. Start Postgres, pgAdmin, and Metabase
docker compose up -d

# 2. Generate synthetic data (seeded, reproducible)
cd ingestion
pip install -r requirements.txt
python generate_raw_data.py

# 3. Load into Postgres
PGHOST=localhost PGPORT=5432 PGUSER=dbt_user PGPASSWORD=dbt_pass PGDATABASE=energy_dw python load_to_postgres.py

# 4. Configure dbt
mkdir -p ~/.dbt
cp ../dbt_project/profiles.yml.example ~/.dbt/profiles.yml

# 5. Build and test
cd ../dbt_project
dbt deps
dbt build

# 6. Generate and browse documentation locally
dbt docs generate
dbt docs serve

# 7. Open Metabase and connect it to the "postgres" service (host: postgres, port: 5432)
# http://localhost:3000
```

## Design Decisions and Trade-offs

A few choices worth calling out explicitly, since they were deliberate rather than defaults:

- **Raw stays untyped.** Casting happens only in staging, so the raw layer is always a faithful, replayable copy of what ingestion received.
- **Bad data is flagged, never dropped, until the mart layer.** Staging and intermediate both preserve every row; only the fact table's `avg`/`max`/`min` columns exclude flagged readings, and even then the counts of excluded readings are preserved alongside the clean metrics.
- **Business logic is defined exactly once.** The peak-hour boundary lives only in the intermediate layer. No other model, test, or dashboard query redefines it.
- **The custom test was left failing intentionally during development** rather than loosened or the generator's corruption rate lowered, because a test that only ever passes is not verifying anything.
- **Docs and CI are separate workflows** so that a legitimate data quality failure in `dbt build` cannot take down the public documentation site.
- **The random seed was added mid-project**, once it became clear that an unseeded generator made local runs and CI runs incomparable. This is reflected honestly in the commit history rather than silently folded into an earlier commit.

## Project Status

- [DONE] Synthetic data generator, seeded and reproducible
- [DONE] PostgreSQL raw landing layer
- [DONE] dbt staging models
- [DONE] Intermediate business transformations
- [DONE] Star schema analytics mart
- [DONE] 19 automated dbt tests, including one custom singular test
- [DONE] GitHub Actions CI (build and test on every push)
- [DONE] Hosted dbt documentation (GitHub Pages)
- [DONE] BI dashboard (Metabase)

## Future Improvements

- Replace the synthetic generator with a live Terna API client, without changing any downstream dbt model
- Add incremental models as the data volume grows beyond a full-refresh-friendly size
- Introduce dbt snapshots to track slowly changing region attributes once real dimension data is added
- Containerize the full ELT workflow, including dbt itself, into a single Docker Compose stack

## License

This project is released under the MIT License.