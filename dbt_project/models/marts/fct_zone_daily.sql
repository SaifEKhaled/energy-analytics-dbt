-- One row per local day, zone and demand period. Hourly MW sums are MWh.

with hourly as (

    select * from {{ ref('fct_zone_hourly') }}

),

aggregated as (

select
    local_date                                                      as reading_date,
    zone_code,
    demand_period,

    sum(load_mw)                                                    as load_mwh,
    avg(load_mw)                                                    as avg_load_mw,
    max(load_mw)                                                    as max_load_mw,
    min(load_mw)                                                    as min_load_mw,

    sum(solar_mw)                                                   as solar_mwh,
    sum(wind_mw)                                                    as wind_mwh,
    (coalesce(sum(solar_mw), 0) + coalesce(sum(wind_mw), 0))
        / nullif(sum(load_mw), 0) * 100                             as solar_wind_vs_load_pct,

    avg(abs(forecast_error_mw) / nullif(load_mw, 0)) * 100          as forecast_mape_pct,

    avg(price_eur_mwh)                                              as avg_price_eur_mwh,
    sum(price_eur_mwh * load_mw) filter (where price_eur_mwh is not null)
        / nullif(sum(load_mw) filter (where price_eur_mwh is not null), 0)
                                                                    as load_weighted_price_eur_mwh,

    count(*)                                                        as total_hours,
    count(*) filter (where is_missing_load)                         as missing_load_hours,
    count(*) filter (where is_missing_load)::numeric / count(*) * 100
                                                                    as pct_missing_load
from hourly
group by 1, 2, 3

)

select
    reading_date,
    zone_code,
    demand_period,
    load_mwh::float8                    as load_mwh,
    avg_load_mw::float8                 as avg_load_mw,
    max_load_mw::float8                 as max_load_mw,
    min_load_mw::float8                 as min_load_mw,
    solar_mwh::float8                   as solar_mwh,
    wind_mwh::float8                    as wind_mwh,
    solar_wind_vs_load_pct::float8      as solar_wind_vs_load_pct,
    forecast_mape_pct::float8           as forecast_mape_pct,
    avg_price_eur_mwh::float8           as avg_price_eur_mwh,
    load_weighted_price_eur_mwh::float8 as load_weighted_price_eur_mwh,
    total_hours,
    missing_load_hours,
    pct_missing_load::float8            as pct_missing_load
from aggregated
