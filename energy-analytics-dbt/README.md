# Analytics Engineering with dbt

![Python](https://img.shields.io/badge/Python-3.11-blue)
![dbt](https://img.shields.io/badge/dbt-Core-orange)
![Postgres](https://img.shields.io/badge/PostgreSQL-16-blue)
![GitHub Actions](https://img.shields.io/badge/CI-GitHub%20Actions-success)
![License](https://img.shields.io/badge/License-MIT-green)

An end-to-end analytics engineering project demonstrating modern ELT practices with
Python, PostgreSQL, and dbt. Synthetic hourly electricity demand data is ingested
into a raw PostgreSQL landing zone, transformed through a layered dbt architecture
(staging → intermediate → marts), validated by automated data quality tests, and
continuously verified through GitHub Actions.

---

## Project Goals

This project was built to demonstrate analytics engineering best practices, including:

- Layered data modeling with dbt
- Dimensional modeling using a star schema
- Automated data quality testing
- CI/CD for analytics workflows
- Production-style ELT architecture

The domain is based on electricity demand data inspired by Terna's public
transparency reports, making the project representative of real-world utility
analytics workloads.

---

## Architecture

```mermaid
flowchart LR

    A["🐍 Synthetic Data Generator<br/>(Python)"]

    subgraph PostgreSQL
        B["raw.energy_demand<br/><i>Landing Zone</i>"]
    end

    subgraph dbt
        C["stg_energy_demand<br/>Typing & Validation"]
        D["int_daily_regional_demand<br/>Daily Aggregations"]

        subgraph StarSchema["Analytics Mart"]
            E["dim_region"]
            F["fct_daily_regional_demand"]
        end
    end

    G["BI / SQL Analytics"]

    A -->|"Generate synthetic readings"| B
    B -->|"dbt staging"| C
    C -->|"Business transformations"| D
    D --> F
    E --> F
    F --> G
```

## Tech Stack

### Data Platform

- PostgreSQL

### Analytics Engineering

- dbt Core
- dbt-postgres
- dbt_utils

### Data Engineering

- Python
- pandas
- Faker

### DevOps

- Docker Compose
- GitHub Actions

---

## License

This project is released under the MIT License.