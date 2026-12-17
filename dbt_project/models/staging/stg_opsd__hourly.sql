-- One row per hour and area: cast the text columns and pivot the variables.
-- Missing values stay as nulls with a flag; nothing is dropped here.

with source as (

    select * from {{ source('raw', 'opsd_it_hourly') }}

),

typed as (

    select
        utc_timestamp::timestamptz          as ts_utc,
        trim(area)                          as area,
        variable,
        nullif(value, '')::numeric          as value,
        _ingested_at::timestamptz           as ingested_at
    from source

),

pivoted as (

    select
        ts_utc,
        area,
        max(value) filter (where variable = 'load_actual')       as load_mw,
        max(value) filter (where variable = 'load_forecast')     as load_forecast_mw,
        max(value) filter (where variable = 'price_day_ahead')   as price_eur_mwh,
        max(value) filter (where variable = 'solar_generation')  as solar_mw,
        max(value) filter (where variable = 'wind_generation')   as wind_mw,
        max(ingested_at)                                         as ingested_at
    from typed
    group by 1, 2

)

select
    *,
    load_mw is null                         as is_missing_load,
    coalesce(load_mw < 0, false)            as is_negative_load
from pivoted
