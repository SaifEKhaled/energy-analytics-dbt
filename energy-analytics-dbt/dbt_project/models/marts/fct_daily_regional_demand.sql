-- Fact table: grain is one row per (day, region, demand_period).
-- Joins to dim_region via surrogate key. This is the table BI tools
-- (Looker Studio / Metabase / Grafana) query directly.

with int_demand as (

    select * from {{ ref('int_daily_regional_demand') }}

),

dim as (

    select * from {{ ref('dim_region') }}

),

final as (

    select
        dim.region_key,
        int_demand.reading_date,
        int_demand.demand_period,
        int_demand.avg_demand_mw,
        int_demand.max_demand_mw,
        int_demand.min_demand_mw,
        int_demand.total_readings,
        int_demand.missing_readings,
        int_demand.negative_readings,
        round(
            missing_readings::numeric / nullif(total_readings, 0) * 100, 2
        )                                                    as pct_missing_readings

    from int_demand
    left join dim
        on int_demand.region_name = dim.region_name

)

select * from final
