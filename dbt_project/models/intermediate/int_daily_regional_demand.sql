-- Intermediate: aggregate hourly readings to daily grain per region.
-- Business logic lives here: peak hours are defined as 08:00-19:00 local,
-- matching Terna's own peak/off-peak convention used for pricing.
-- We exclude flagged bad readings from the averages (but keep the counts
-- so marts/tests can report data completeness).

with stg as (

    select * from {{ ref('stg_energy_demand') }}

),

flagged as (

    select
        *,
        date_trunc('day', reading_ts)                          as reading_date,
        extract(hour from reading_ts)                          as reading_hour,
        case
            when extract(hour from reading_ts) between 8 and 19 then 'peak'
            else 'off_peak'
        end                                                     as demand_period
    from stg

),

aggregated as (

    select
        reading_date,
        region_name,
        demand_period,

        avg(demand_mw)             filter (where not is_missing_reading and not is_negative_reading)
                                                                as avg_demand_mw,
        max(demand_mw)             filter (where not is_missing_reading and not is_negative_reading)
                                                                as max_demand_mw,
        min(demand_mw)             filter (where not is_missing_reading and not is_negative_reading)
                                                                as min_demand_mw,

        count(*)                                                as total_readings,
        count(*) filter (where is_missing_reading)              as missing_readings,
        count(*) filter (where is_negative_reading)              as negative_readings

    from flagged
    group by 1, 2, 3

)

select * from aggregated
