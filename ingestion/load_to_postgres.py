import os
from pathlib import Path

import psycopg2

RAW_CSV = Path(__file__).parent / "raw_data" / "opsd_it_hourly.csv"

DB_CONFIG = {
    "host": os.getenv("PGHOST", "localhost"),
    "port": os.getenv("PGPORT", "5432"),
    "dbname": os.getenv("PGDATABASE", "energy_dw"),
    "user": os.getenv("PGUSER", "dbt_user"),
    "password": os.getenv("PGPASSWORD", "dbt_pass"),
}

# every column is text: the raw layer keeps exactly what the source sent
CREATE_SQL = """
CREATE SCHEMA IF NOT EXISTS raw;
CREATE TABLE IF NOT EXISTS raw.opsd_it_hourly (
    utc_timestamp  TEXT,
    area           TEXT,
    variable       TEXT,
    value          TEXT,
    source         TEXT,
    _ingested_at   TEXT
);
TRUNCATE raw.opsd_it_hourly;
"""


def main():
    if not RAW_CSV.exists():
        raise FileNotFoundError(f"{RAW_CSV} not found. Run download_opsd.py first.")

    conn = psycopg2.connect(**DB_CONFIG)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            with open(RAW_CSV) as f:
                cur.copy_expert("COPY raw.opsd_it_hourly FROM STDIN WITH (FORMAT csv, HEADER true)", f)
            cur.execute("SELECT count(*) FROM raw.opsd_it_hourly")
            print(f"Loaded {cur.fetchone()[0]} rows into raw.opsd_it_hourly")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
