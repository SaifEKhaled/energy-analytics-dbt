-- Incremental: each run reprocesses the last 7 days, since the TSO can revise recent hours.

{{ config(
    materialized='incremental',
    unique_key=['ts_utc', 'zone_code'],
    incremental_strategy='delete+insert',
    on_schema_change='fail'
) }}

select
    ts_utc,
    ts_local,
    local_date,
    local_hour,
    zone_code,
    demand_period,
    load_mw,
    load_forecast_mw,
    forecast_error_mw,
    price_eur_mwh,
    solar_mw,
    wind_mw,
    is_missing_load
from {{ ref('int_zone_hourly') }}

{% if is_incremental() %}
where ts_utc > (select max(ts_utc) - interval '7 days' from {{ this }})
{% endif %}
