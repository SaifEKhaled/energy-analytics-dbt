"""Download the OPSD hourly time series and keep Italy's columns, in long form.

Open Power System Data, release 2020-10-06: ENTSO-E transparency data for the
six Italian bidding zones and the national total, 2015 to Sep 2020.
"""

import csv
import hashlib
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RELEASE = "2020-10-06"
URL = (f"https://data.open-power-system-data.org/time_series/{RELEASE}/"
       "time_series_60min_singleindex.csv")
SHA256 = "6a7f2bc571314cbf9c321cc03437691cd4be95c3a6f075e60ff99e8035c704c8"

AREAS = ["IT", "NORD", "CNOR", "CSUD", "SUD", "SICI", "SARD"]
VARIABLES = {
    "load_actual_entsoe_transparency": "load_actual",
    "load_forecast_entsoe_transparency": "load_forecast",
    "price_day_ahead": "price_day_ahead",
    "solar_generation_actual": "solar_generation",
    "wind_onshore_generation_actual": "wind_generation",
}

RAW_DIR = Path(__file__).parent / "raw_data"
FULL_CSV = RAW_DIR / f"opsd_time_series_60min_{RELEASE}.csv"
OUT_CSV = RAW_DIR / "opsd_it_hourly.csv"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download() -> None:
    RAW_DIR.mkdir(exist_ok=True)
    if FULL_CSV.exists() and sha256(FULL_CSV) == SHA256:
        print(f"{FULL_CSV.name} already downloaded")
        return
    tmp = FULL_CSV.with_suffix(".part")
    urllib.request.urlretrieve(URL, tmp)
    if sha256(tmp) != SHA256:
        tmp.unlink()
        raise RuntimeError("checksum mismatch for the OPSD download")
    tmp.rename(FULL_CSV)
    print(f"downloaded {FULL_CSV.name}")


def extract() -> int:
    wanted = {}
    for area in AREAS:
        for col, var in VARIABLES.items():
            wanted[f"IT_{col}" if area == "IT" else f"IT_{area}_{col}"] = (area, var)

    ingested_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = 0
    with open(FULL_CSV, newline="") as src, open(OUT_CSV, "w", newline="") as dst:
        reader = csv.DictReader(src)
        cols = [c for c in reader.fieldnames if c in wanted]
        writer = csv.writer(dst)
        writer.writerow(["utc_timestamp", "area", "variable", "value", "source", "_ingested_at"])
        for rec in reader:
            for c in cols:
                area, var = wanted[c]
                writer.writerow([rec["utc_timestamp"], area, var, rec[c],
                                 f"opsd-{RELEASE}", ingested_at])
                rows += 1
    print(f"{rows} rows ({len(cols)} series) -> {OUT_CSV}")
    return rows


if __name__ == "__main__":
    download()
    extract()
