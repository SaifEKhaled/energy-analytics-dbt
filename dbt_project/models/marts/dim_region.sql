-- Dimension: one row per Italian region, with a surrogate key for joining
-- to the fact table. Small static-ish dimension, but modeled properly so
-- the pattern is there when real attributes (population, grid zone, etc.)
-- get added later.

with regions as (

    select distinct region_name
    from {{ ref('stg_energy_demand') }}

)

select
    {{ dbt_utils.generate_surrogate_key(['region_name']) }}  as region_key,
    region_name

from regions
