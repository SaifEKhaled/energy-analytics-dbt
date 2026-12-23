"""README figures, read straight from the marts."""

import os
from pathlib import Path

import matplotlib
import pandas as pd
import psycopg2

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"
SCHEMA = os.getenv("MARTS_SCHEMA", "dbt_dev_marts")
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, GREY, ORANGE = "#257de0", "#a0a0a0", "#e07b28"

plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.labelcolor": TEXT})


def query(con, sql):
    return pd.read_sql_query(sql.format(s=SCHEMA), con)


def tidy(ax):
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def lockdown(con):
    d = query(con, """select reading_date, sum(load_mwh) / 24 / 1000 as gw
                      from {s}.fct_zone_daily group by 1 order by 1""")
    d["reading_date"] = pd.to_datetime(d.reading_date)
    s = d.set_index("reading_date").gw.rolling(7, center=True).mean()
    y20 = s["2020-01-06":"2020-06-28"]
    # 364 days back so weekdays line up
    y19 = s["2019-01-07":"2019-06-30"]
    y19.index = y19.index + pd.Timedelta(days=364)

    fig, ax = plt.subplots(figsize=(10, 3.6), constrained_layout=True)
    ax.axvspan(pd.Timestamp("2020-03-10"), pd.Timestamp("2020-05-03"), color="#f1f1f1")
    ax.text(pd.Timestamp("2020-03-12"), y20.max() * 1.02, "national lockdown", color=MUTED)
    ax.plot(y19.index, y19, color=GREY, lw=1.6, label="2019 (same weekdays)")
    ax.plot(y20.index, y20, color=BLUE, lw=1.8, label="2020")
    ax.set_ylabel("mean load (GW), 7-day average")
    ax.set_title("Italian electricity load, 2020 against 2019", loc="left", color=TEXT)
    ax.legend(frameon=False, loc="lower left")
    tidy(ax)
    fig.savefig(OUT / "lockdown.png", dpi=130)


def zones(con):
    z = query(con, """
        select d.zone_name,
               sum(f.solar_mwh + f.wind_mwh) / sum(f.load_mwh) * 100 as solar_wind_pct
        from {s}.fct_zone_daily f join {s}.dim_zone d using (zone_code)
        group by 1""")
    m = query(con, """
        select d.zone_name, avg(m.mape_pct) as mape
        from {s}.fct_forecast_accuracy_monthly m join {s}.dim_zone d using (zone_code)
        group by 1""")
    z = z.merge(m, on="zone_name").sort_values("solar_wind_pct")

    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.4), constrained_layout=True, sharey=True)
    a.barh(z.zone_name, z.solar_wind_pct, color=ORANGE)
    a.set_title("Solar + wind generation, % of zone load", loc="left", color=TEXT)
    b.barh(z.zone_name, z.mape, color=BLUE)
    b.set_title("Day-ahead load forecast error (MAPE, %)", loc="left", color=TEXT)
    for ax, col, fmt in ((a, "solar_wind_pct", "{:.0f}%"), (b, "mape", "{:.1f}%")):
        for y, v in zip(z.zone_name, z[col]):
            ax.text(v, y, " " + fmt.format(v), va="center", color=TEXT)
        ax.grid(axis="x", color=GRID)
        ax.set_axisbelow(True)
        ax.set_xticks([])
        for side in ("top", "right", "bottom"):
            ax.spines[side].set_visible(False)
    fig.savefig(OUT / "zones.png", dpi=130)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    con = psycopg2.connect(host=os.getenv("PGHOST", "localhost"), port=os.getenv("PGPORT", "5432"),
                           dbname=os.getenv("PGDATABASE", "energy_dw"),
                           user=os.getenv("PGUSER", "dbt_user"),
                           password=os.getenv("PGPASSWORD", "dbt_pass"))
    lockdown(con)
    zones(con)
    print(f"figures -> {OUT}")
