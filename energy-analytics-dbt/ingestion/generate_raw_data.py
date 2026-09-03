"""
generate_raw_data.py

Generates synthetic hourly electricity demand data for Italian regions,
mimicking the structure of Terna's public transparency reports
(https://www.terna.it/en/electric-system/transparency-report).

WHY SYNTHETIC: Terna's real API requires registration and has rate limits. 
This script generates data with realistic patterns (daily/weekly
seasonality, noise, occasional missing readings) so the downstream dbt
project has real messiness to deal with, just like production data.
"""

import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

REGIONS = [
    "Lombardia", "Lazio", "Campania", "Sicilia", "Veneto",
    "Piemonte", "Emilia-Romagna", "Puglia", "Toscana", "Calabria",
]

OUTPUT_DIR = Path(__file__).parent / "raw_data"
OUTPUT_DIR.mkdir(exist_ok=True)


def base_demand_for_region(region: str) -> float:
    """Rough relative population/industrial weighting -> MW baseline."""
    weights = {
        "Lombardia": 6200, "Lazio": 3100, "Campania": 2400,
        "Sicilia": 2200, "Veneto": 2900, "Piemonte": 2600,
        "Emilia-Romagna": 2700, "Puglia": 1800, "Toscana": 2000,
        "Calabria": 900,
    }
    return weights[region]


def hourly_multiplier(hour: int, weekday: int) -> float:
    """Simulates daily demand curve: low at night, peaks morning/evening.
    Weekends have flatter, lower curves (less industrial load)."""
    daily_curve = [
        0.65, 0.60, 0.58, 0.57, 0.60, 0.68,   # 00-05
        0.80, 0.92, 1.00, 1.02, 1.00, 0.98,   # 06-11
        0.95, 0.94, 0.96, 0.98, 1.03, 1.08,   # 12-17
        1.10, 1.05, 0.95, 0.85, 0.75, 0.68,   # 18-23
    ]
    mult = daily_curve[hour]
    if weekday >= 5:  # Sat/Sun
        mult *= 0.85
    return mult


def generate(start_date: datetime, days: int, filename: str, corrupt: bool = True):
    rows = []
    for d in range(days):
        current_day = start_date + timedelta(days=d)
        for hour in range(24):
            ts = current_day.replace(hour=hour, minute=0, second=0, microsecond=0)
            for region in REGIONS:
                base = base_demand_for_region(region)
                mult = hourly_multiplier(hour, ts.weekday())
                noise = random.gauss(1.0, 0.03)
                demand_mw = round(base * mult * noise, 2)
                
                # Intentionally inject messiness -> gives dbt tests something to catch
                if corrupt and random.random() < 0.01:
                    demand_mw = None  # missing reading
                elif corrupt and random.random() < 0.002:
                    demand_mw = -abs(demand_mw)  # bad sensor value

                rows.append({
                    "reading_timestamp": ts.isoformat(),
                    "region_name": region,
                    "demand_mw": demand_mw,
                    "source": "terna_transparency_sim",
                    "_ingested_at": datetime.now(timezone.utc).isoformat(),
                })

    out_path = OUTPUT_DIR / filename
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows to {out_path}")


if __name__ == "__main__":
    random.seed(42)  # deterministic output -- same data every run, for reproducible CI
    generate(
        start_date=datetime(2026, 5, 1),
        days=90,
        filename="energy_demand_raw.csv",
    )
