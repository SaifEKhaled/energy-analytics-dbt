-- Zones only, in Italian local time, with the peak/off-peak split.
-- The peak definition lives here and nowhere else.

with stg as (

    select * from {{ ref('stg_opsd__hourly') }}
    where area <> 'IT'

),

local as (

    select
        *,
        ts_utc at time zone 'Europe/Rome'   as ts_local
    from stg

)

select
    ts_utc,
    ts_local,
    ts_local::date                                      as local_date,
    extract(hour from ts_local)::int                    as local_hour,
    area                                                as zone_code,
    case
        when extract(isodow from ts_local) <= 5
         and extract(hour from ts_local)
             between {{ var('peak_first_hour') }} and {{ var('peak_last_hour') }}
        then 'peak'
        else 'off_peak'
    end                                                 as demand_period,
    load_mw,
    load_forecast_mw,
    load_forecast_mw - load_mw                          as forecast_error_mw,
    price_eur_mwh,
    solar_mw,
    wind_mw,
    is_missing_load
from local
where ts_local::date between '{{ var("first_day") }}' and '{{ var("last_day") }}'
