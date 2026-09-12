-- Staging: cast types, standardize naming. One row per (timestamp, region).
-- We do NOT drop bad rows here -- we flag them, so downstream models and
-- tests can decide what to do with missing/negative readings. Silently
-- dropping data in staging hides data quality issues instead of surfacing them.

with source as (

    select * from {{ source('raw', 'energy_demand') }}

),

renamed as (

    select
        (reading_timestamp)::timestamp                as reading_ts,
        trim(region_name)                              as region_name,
        nullif(demand_mw, '')::numeric                 as demand_mw,
        source                                          as data_source,
        (_ingested_at)::timestamp                       as ingested_at,

        -- data quality flags, computed once here so every downstream model
        -- and test references the same logic instead of reimplementing it
        case
            when nullif(demand_mw, '') is null then true
            else false
        end                                              as is_missing_reading,

        case
            when nullif(demand_mw, '')::numeric < 0 then true
            else false
        end                                              as is_negative_reading

    from source

)

select * from renamed
