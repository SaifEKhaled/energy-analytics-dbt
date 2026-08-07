
import csv
import os
from pathlib import Path

import psycopg2

RAW_CSV = Path(__file__).parent / "raw_data" / "energy_demand_raw.csv"

DB_CONFIG = {
    "host": os.getenv("PGHOST", "localhost"),
    "port": os.getenv("PGPORT", "5432"),
    "dbname": os.getenv("PGDATABASE", "energy_dw"),
    "user": os.getenv("PGUSER", "dbt_user"),
    "password": os.getenv("PGPASSWORD", "dbt_pass"),
}

CREATE_SCHEMA_SQL = "CREATE SCHEMA IF NOT EXISTS raw;"

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS raw.energy_demand (
    reading_timestamp  TEXT,
    region_name        TEXT,
    demand_mw          TEXT,   -- intentionally TEXT: raw layer stays untyped
    source             TEXT,
    _ingested_at       TEXT
);
"""

TRUNCATE_SQL = "TRUNCATE TABLE raw.energy_demand;"

INSERT_SQL = """
INSERT INTO raw.energy_demand (reading_timestamp, region_name, demand_mw, source, _ingested_at)
VALUES (%s, %s, %s, %s, %s);
"""


def main():
    if not RAW_CSV.exists():
        raise FileNotFoundError(
            f"{RAW_CSV} not found. Run generate_raw_data.py first."
        )

    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    cur = conn.cursor()

    try:
        cur.execute(CREATE_SCHEMA_SQL)
        cur.execute(CREATE_TABLE_SQL)
        cur.execute(TRUNCATE_SQL)  # idempotent re-runs for local dev/CI

        with open(RAW_CSV, newline="") as f:
            reader = csv.DictReader(f)
            batch = []
            for row in reader:
                batch.append((
                    row["reading_timestamp"],
                    row["region_name"],
                    row["demand_mw"],
                    row["source"],
                    row["_ingested_at"],
                ))
                if len(batch) >= 1000:
                    cur.executemany(INSERT_SQL, batch)
                    batch = []
            if batch:
                cur.executemany(INSERT_SQL, batch)

        conn.commit()
        cur.execute("SELECT COUNT(*) FROM raw.energy_demand;")
        count = cur.fetchone()[0]
        print(f"Loaded {count} rows into raw.energy_demand")

    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
